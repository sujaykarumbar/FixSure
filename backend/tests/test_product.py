from datetime import datetime, timedelta, timezone
from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image

from app.ai import provider
from app.api import auth, finance
from app.core.settings import cfg
from app.main import app


def api(user, method, path, p=None, code=200, **kw):
    r = user.request(method, "/api" + path, json=p, **kw)
    assert r.status_code == code, (path, r.status_code, r.text[:200])
    if code == 200 and r.headers.get("content-type") != "application/json":
        return r.content
    return r.json()


def account(name, role="customer"):
    c = TestClient(app)
    d = dict(email=name + "@example.com", password="test-password-only")
    session = (
        api(c, "POST", "/auth/login", d)
        if name == "admin"
        else api(
            c, "POST", "/auth/register", dict(**d, name=name, role=role, phone="9999999999"), 201
        )
    )
    c.headers["Authorization"] = "Bearer " + session["access_token"]
    return c


def photo(c, purpose):
    buf = BytesIO()
    Image.new("RGB", (12, 10), "blue").save(buf, format="PNG")
    return api(
        c,
        "POST",
        "/files/" + purpose,
        code=201,
        files={"file": ("x.png", buf.getvalue(), "image/png")},
    )["id"]


def technician(name, admin, cat):
    t = account(name, "technician")
    doc = photo(t, "document")
    application = dict(
        skills="AC service",
        address="Main road",
        pins=["560001"],
        categories=[cat],
        experience=2,
        documents=[doc],
        photo_id=photo(t, "profile"),
    )
    id = api(t, "PUT", "/technicians/application", application)["id"]
    api(admin, "PUT", "/admin/verify/" + id, dict(status="verified", reason="Documents checked"))
    return t, doc


def test_registration_rotation_recovery(monkeypatch):
    links = []
    monkeypatch.setattr(
        auth, "mail", lambda a, b, c: links.append(c.split("#token=")[-1]) or "accepted"
    )
    c = account("Alice")
    api(c, "POST", "/auth/verify", {"token": links[0]})
    assert api(c, "GET", "/me")["verified"]
    api(c, "POST", "/auth/verify", {"token": links[0]}, 400)
    old = c.cookies.get("fs_refresh")
    api(c, "POST", "/auth/refresh")
    replay = TestClient(app)
    replay.cookies.set("fs_refresh", old)
    api(replay, "POST", "/auth/refresh", code=401)
    api(c, "GET", "/admin/users", code=403)
    api(
        c,
        "POST",
        "/auth/register",
        {
            "name": "Attacker",
            "role": "admin",
            "email": "a@example.com",
            "password": "test-password-only",
            "phone": "9999999999",
        },
        422,
    )
    monkeypatch.setattr(cfg, "smtp_host", "mail")
    monkeypatch.setattr(cfg, "smtp_from", "support@example.com")
    api(c, "POST", "/auth/forgot", {"email": "alice@example.com"})
    api(c, "POST", "/auth/reset", {"token": links[-1], "password": "new-test-password"})
    api(c, "GET", "/me", code=401)
    api(
        c,
        "POST",
        "/auth/login",
        {"email": "alice@example.com", "password": "test-password-only"},
        401,
    )
    api(c, "POST", "/auth/login", {"email": "alice@example.com", "password": "new-test-password"})
    api(c, "POST", "/auth/logout")
    api(c, "POST", "/auth/refresh", code=401)


def test_marketplace(monkeypatch):
    admin = account("admin")
    c = account("Alice")
    other = account("Other")
    cat = api(c, "GET", "/categories")[0]["id"]
    t, doc = technician("Amit", admin, cat)
    rival, _ = technician("Siri", admin, cat)
    api(c, "GET", "/files/" + doc, code=403)
    api(c, "POST", "/files/request", files={"file": ("a.jpg", b"bad", "image/jpeg")}, code=415)
    assert len(api(c, "GET", "/technicians")) == 2
    dev = api(c, "POST", "/appliances", dict(category_id=cat, brand="Cool", model="X1"), 201)["id"]
    passport = "/appliances/" + dev + "/passport"
    api(other, "GET", passport, code=403)
    api(t, "GET", passport, code=403)
    issue = photo(c, "request")
    job = dict(
        appliance_id=dev,
        problem="Not cooling",
        appointment=(datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
        pin="560001",
        address="First street",
        media=[issue],
    )
    api(other, "POST", "/requests", job, 403)
    id = api(c, "POST", "/requests", job, 201)["id"]
    url = "/bookings/" + id
    assert api(t, "GET", url)["address"] is None
    assert api(t, "GET", url)["contact"] is None
    for client in [c, t, rival]:
        assert api(client, "GET", "/notifications/live")["latest"]["booking_id"] == id
    assert not api(other, "GET", "/notifications/live")["unread"]
    api(other, "GET", url, code=403)
    api(other, "GET", "/files/" + issue, code=403)
    api(c, "POST", url + "/review", dict(rating=4, body="Great"), 409)
    api(c, "POST", url + "/reschedule", {"appointment": job["appointment"]})
    cost = dict(
        inspection=10000,
        labour=40000,
        additional=0,
        minutes=60,
        items=[dict(name="Switch", quantity=2, price=6000)],
    )
    qs = []
    for tech in [t, rival]:
        api(tech, "POST", url + "/accept")
        q = api(tech, "POST", url + "/quotes", cost, 201)
        assert q["total"] == 62000
        qs.append(url + "/quotes/" + q["id"] + "/approve")
    api(t, "POST", url + "/progress/in_progress", code=403)
    api(other, "POST", qs[0], code=403)
    api(c, "POST", qs[0])
    for client in [c, t]:
        assert api(client, "GET", "/notifications/live")["latest"]["body"] == "Booking confirmed"
        assert api(client, "GET", url)["contact"]["phone"] == "9999999999"
    api(c, "POST", qs[1], code=409)
    api(rival, "GET", url, code=403)
    api(rival, "GET", "/files/" + issue, code=403)
    api(t, "POST", url + "/progress/in_progress", code=409)
    api(t, "POST", url + "/progress/on_the_way")
    api(t, "POST", url + "/progress/in_progress")
    api(t, "POST", url + "/complete", {}, 422)
    item = api(t, "GET", url)["quotes"][0]["items"][0]
    result = dict(
        work="Replaced switches",
        diagnosis="Broken switch",
        parts=[{"item_id": item["id"]}],
        before=photo(t, "repair"),
        after=photo(t, "repair"),
        warranty="90 days",
    )
    api(t, "POST", url + "/complete", result, 201)
    for client in [c, t]:
        assert api(client, "GET", url)["contact"] is None
        assert any("Repair completed" in n["body"] for n in api(client, "GET", "/notifications"))
    api(t, "POST", url + "/complete", result, 409)
    api(c, "POST", url + "/confirm")
    assert api(c, "GET", passport)["repairs"][0]["repair"]["parts"][0]["quantity"] == 2
    for kind in ["report", "invoice"]:
        assert api(c, "GET", url + "/pdf/" + kind).startswith(b"%PDF")
        api(other, "GET", url + "/pdf/" + kind, code=403)
    review = api(c, "POST", url + "/review", dict(rating=4, body="Very helpful"), 201)
    api(c, "POST", url + "/review", dict(rating=4, body="Great"), 409)
    api(t, "POST", url + "/report-review", dict(reason="Check this review"))
    api(
        admin, "POST", "/admin/reviews/" + review["id"] + "/remove", dict(reason="Personal details")
    )
    complaint = api(c, "POST", url + "/complaints", dict(body="Need a follow-up"), 201)
    api(
        admin,
        "POST",
        "/admin/complaints/" + complaint["id"] + "/resolve",
        dict(reason="Visit arranged"),
    )
    assert api(c, "GET", url)["status"] == "completed"
    api(c, "POST", url + "/checkout", code=503)
    api(other, "POST", "/ai/ask", dict(mode="summary", booking_id=id), 403)
    monkeypatch.setattr(cfg, "ai_model", "mock")
    monkeypatch.setattr(
        provider, "call", lambda *a, **kw: {"choices": [{"message": {"content": "Draft only"}}]}
    )
    api(c, "POST", "/ai/ask", dict(mode="summary", booking_id=id))
    assert api(c, "GET", url)["repair"]["work"] == result["work"]
    payment = api(c, "GET", "/payments")[0]

    def gateway(method, path, **kwargs):
        if method == "POST":
            return dict(short_url="https://example.com", id="link")
        if path == "payment_links/link":
            return dict(
                id="link",
                reference_id=payment["id"],
                currency="INR",
                amount=62000,
                payments=[dict(payment_id="txn", amount=62000)],
                status="paid",
            )
        return dict(id="txn", status="captured", currency="INR", amount=62000, amount_refunded=0)

    monkeypatch.setattr(finance, "gateway", gateway)
    api(c, "POST", url + "/checkout")
    api(c, "POST", url + "/sync-payment")
    api(c, "POST", url + "/sync-payment")
    api(admin, "POST", "/admin/payouts/" + payment["id"], dict(reference="test-reference"))
    assert api(t, "GET", "/dashboard")["income"] == 55800
    assert api(admin, "GET", "/dashboard")["income"] == 6200
    assert api(c, "GET", "/dashboard")["total"] == 1
    api(
        admin,
        "PUT",
        "/admin/users/" + api(other, "GET", "/me")["id"],
        dict(active=False, reason="Test suspension"),
    )
    api(other, "GET", "/me", code=401)


def test_catalog_edit_cancel():
    c = account("Priya")
    admin = account("admin")
    cat = api(
        admin, "POST", "/admin/categories", dict(name="Dryer", description="Dryer problems"), 201
    )
    device = dict(category_id=cat["id"], brand="Home", model="D1")
    a = api(c, "POST", "/appliances", device, 201)["id"]
    api(c, "PUT", "/appliances/" + a, dict(**device, serial="ABC"))
    job = dict(
        appliance_id=a,
        problem="Not heating",
        appointment=(datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
        pin="560001",
        address="Second street",
    )
    id = api(c, "POST", "/requests", job, 201)["id"]
    api(c, "PUT", "/requests/" + id, job)
    api(c, "DELETE", "/appliances/" + a, code=409)
    api(c, "POST", "/bookings/" + id + "/cancel", dict(reason="No longer needed"))
    api(c, "DELETE", "/appliances/" + a)
    assert not api(c, "GET", "/appliances")


def test_ai_privacy_and_rate_limit(monkeypatch):
    c = account("Customer")
    admin = account("admin")
    other = account("Neighbour")
    id = api(c, "GET", "/me")["id"]
    image = photo(c, "request")
    prompt = dict(
        mode="classify",
        category="Fridge",
        language="Kannada",
        text="Unusual noise. Contact me at customer@example.com",
        photo_id=image,
    )
    api(c, "POST", "/ai/ask", prompt, 503)
    monkeypatch.setattr(cfg, "ai_model", "test")
    monkeypatch.setattr(cfg, "speech_model", "test")
    calls = []

    def fake(path, **kwargs):
        calls.append(kwargs)
        if path == "audio/transcriptions":
            return {"text": "A noise"}
        return {"choices": [{"message": {"content": "Preliminary"}}]}

    monkeypatch.setattr(provider, "call", fake)
    api(other, "POST", "/ai/ask", prompt, 403)
    assert api(c, "POST", "/ai/ask", prompt)["preliminary"]
    assert "customer@example.com" not in str(calls[0])
    assert "data:image/jpeg;base64" in str(calls[0])
    assert "Kannada" in str(calls[0])
    api(
        c,
        "POST",
        "/ai/transcribe",
        files={"file": ("voice.webm", b"invalid", "audio/webm")},
        code=415,
    )
    api(c, "GET", "/admin/activity/" + id, code=403)
    assert api(admin, "GET", "/admin/activity/" + id)["counts"]["registered"] == 1
    api(admin, "POST", "/ai/activity/" + id)
    assert id not in str(calls[-1])
    for i in range(5):
        api(c, "POST", "/ai/ask", dict(mode="draft", language="Hindi", text="Noise"))
    api(c, "POST", "/ai/ask", prompt, 429)
    assert api(admin, "GET", "/admin/list/flags")[0]["action"] == "flag.velocity"
    assert not api(c, "GET", "/bookings")


def test_unavailable_services_and_origin():
    c = account("Customer")
    api(c, "POST", "/auth/forgot", dict(email="customer@example.com"), 503)
    api(c, "POST", "/auth/refresh", headers={"origin": "https://outside.example.com"}, code=403)
    api(
        c,
        "POST",
        "/files/request",
        files={"file": ("x.jpg", b"x" * 4000001, "image/jpeg")},
        code=413,
    )
    res = api(c, "GET", "/health")
    assert not res["payments"] and not res["email"] and not res["ai"]
    api(c, "GET", "/admin/list/audit", code=403)
    assert not api(c, "GET", "/payments")
    api(
        c,
        "PUT",
        "/me",
        {"name": "Owner", "phone": "9999999999", "address": "One house", "pin": "560001"},
    )
    assert api(c, "GET", "/me")["profile"]["pin"] == "560001"


def test_documents_and_rejection():
    a, c, t = account("admin"), account("Owner"), account("Worker", "technician")
    cat = api(c, "GET", "/categories")[0]["id"]
    uid = api(t, "GET", "/me")["id"]
    api(a, "PUT", "/admin/verify/" + uid, {"status": "verified", "reason": "No documents"}, 409)
    doc = photo(t, "document")
    payload = dict(
        skills="Cleaning",
        pins=["560001"],
        address="Park lane",
        experience=3,
        categories=[cat],
        photo_id=photo(t, "profile"),
        documents=[doc],
    )
    api(t, "PUT", "/technicians/application", payload)
    api(
        a,
        "PUT",
        "/admin/verify/" + uid,
        {"status": "more_documents", "reason": "Submit a clearer image"},
    )
    assert not api(c, "GET", "/technicians")
    assert api(a, "GET", "/files/" + doc)
    assert api(t, "GET", "/notifications")[0]["mobile_state"] == "unconfigured"
    api(t, "POST", "/notifications/read")
    assert api(t, "GET", "/notifications")[0]["seen"]
    api(t, "PUT", "/technicians/application", payload)
    api(a, "PUT", "/admin/verify/" + uid, {"status": "verified", "reason": "Checked"})
    assert api(c, "GET", "/technicians")[0]["name"] == "Worker"
    api(
        a,
        "PUT",
        "/admin/verify/" + uid,
        {"status": "suspended", "reason": "Requires further checks"},
    )
    assert not api(c, "GET", "/technicians")
    api(t, "PUT", "/technicians/application", payload, 403)


def test_multilingual_report():
    from app.services.reports import pdf

    raw = pdf(
        {
            "id": "A",
            "device": {"brand": "Example", "model": "R1"},
            "problem": "ನೀರು ಸೋರಿಕೆ · पानी गिर रहा है",
            "invoice": {"id": "B", "amount": 10000},
            "repair": {
                "finished": datetime.now(timezone.utc),
                "technician_name": "Sahana",
                "diagnosis": "ಸಮಸ್ಯೆ",
                "work": "काम पूरा हुआ",
                "warranty": {"terms": "30 days", "until": None},
                "parts": [],
            },
            "quotes": [
                {
                    "status": "approved",
                    "labour": 10000,
                    "additional": 0,
                    "inspection": 0,
                    "items": [],
                    "explanation": "",
                }
            ],
        },
        "report",
    )
    assert raw.startswith(b"%PDF") and b"NotoSansKannada" in raw and b"NotoSansDevanagari" in raw


def test_storage_s3_contract(monkeypatch):
    """Verify signed S3 requests without any external service or cloud credentials."""
    import boto3
    from botocore.response import StreamingBody
    from botocore.stub import ANY, Stubber

    from app.services import storage

    owner = account("Owner")
    guest = account("Guest")
    client = boto3.client(
        "s3", region_name="ap-south-1", aws_access_key_id="test", aws_secret_access_key="test"
    )
    monkeypatch.setattr(cfg, "s3_bucket", "private-test-bucket")
    monkeypatch.setattr(storage, "client", lambda: client)
    with Stubber(client) as stub:
        stub.add_response(
            "put_object",
            {},
            dict(Bucket=cfg.s3_bucket, Key=ANY, Body=ANY, ContentType="image/jpeg"),
        )
        id = photo(owner, "appliance")
        stub.add_response(
            "get_object",
            {"Body": StreamingBody(BytesIO(b"photo"), 5)},
            dict(Bucket=cfg.s3_bucket, Key=id),
        )
        api(guest, "GET", "/files/" + id, code=403)
        assert api(owner, "GET", "/files/" + id) == b"photo"
        stub.assert_no_pending_responses()


def test_notification_worker(monkeypatch):
    from app.core.db import Factory
    from app.services import notifications

    customer = account("Notify")
    id = api(customer, "GET", "/me")["id"]
    with Factory.begin() as db:
        notifications.notify(db, id, "In-app only")
    assert not notifications.deliver()
    for key in ["smtp_host", "smtp_from", "twilio_sid", "twilio_token", "twilio_from"]:
        monkeypatch.setattr(cfg, key, "local-test")
    with Factory.begin() as db:
        notifications.notify(db, id, "Message in queue")
    monkeypatch.setattr(notifications, "mail", lambda *args: "accepted")
    monkeypatch.setattr(notifications, "mobile", lambda *args: "failed")
    assert notifications.deliver()
    assert not notifications.deliver()
    messages = api(customer, "GET", "/notifications")
    assert messages[0]["email_state"] == "accepted"
    assert messages[0]["mobile_state"] == "failed"
    assert messages[1]["email_state"] == "unconfigured"


def test_reject_quote_and_redispatch():
    admin = account("admin")
    c = account("Owner")
    cat = api(c, "GET", "/categories")[0]["id"]
    t, _ = technician("Abhi", admin, cat)
    dev = api(c, "POST", "/appliances", dict(category_id=cat, brand="Cool", model="XY"), 201)
    appointment = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    job = api(
        c,
        "POST",
        "/requests",
        dict(
            appliance_id=dev["id"],
            problem="Not cooling",
            appointment=appointment,
            pin="560001",
            address="First road",
        ),
        201,
    )
    url = "/bookings/" + job["id"]
    api(t, "POST", url + "/accept")
    quote = api(
        t,
        "POST",
        url + "/quotes",
        dict(inspection=0, labour=40000, additional=0, minutes=40, items=[]),
        201,
    )
    assert (
        api(c, "POST", url + "/quotes/" + quote["id"] + "/reject")["status"] == "request_received"
    )
    api(t, "GET", url, code=403)
    api(c, "POST", url + "/match", code=409)
    new, _ = technician("Sohan", admin, cat)
    assert api(c, "POST", url + "/match")["count"] == 1
    assert api(new, "GET", "/dashboard")["invitations"] == 1
    api(new, "POST", url + "/decline", dict(reason="Outside available hours"))
    assert api(c, "GET", url)["status"] == "request_received"


def test_postgres_uploads_and_render_url(monkeypatch):
    from app.core.db import Factory
    from app.core.settings import Settings
    from app.models import FilePayload

    db_url = "postgresql://unit:example@internal:5432/fixsure"
    config = Settings(database_url=db_url, postgres_files=True)
    assert config.database_url == db_url.replace("postgresql:", "postgresql+psycopg:")
    monkeypatch.setattr(cfg, "postgres_files", True)
    owner = account("Owner")
    guest = account("Guest")
    id = photo(owner, "appliance")
    raw = api(owner, "GET", "/files/" + id)
    assert raw.startswith(b"\xff\xd8")
    api(guest, "GET", "/files/" + id, code=403)
    with Factory.begin() as db:
        assert db.get(FilePayload, id).payload == raw
    monkeypatch.setattr(cfg, "postgres_files", False)
    assert api(owner, "GET", "/files/" + id) == raw
