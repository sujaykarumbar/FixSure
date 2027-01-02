import base64
import secrets
import time
from concurrent.futures import ThreadPoolExecutor

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid
from requests import Response
from sqlalchemy import select
from test_product import account, api

from app.core.db import Factory
from app.core.settings import cfg
from app.models import PushDevice
from app.services import push
from app.services.events import _waiters
from app.services.notifications import notify


def test_live_alert_on_committed_support_reply():
    t = account("Alex", "technician")
    other = account("Jamie")
    admin = account("admin")
    uid = api(t, "GET", "/me")["id"]
    ticket = api(t, "POST", "/support", dict(body="Please review my profile"), 201)
    assert api(other, "GET", "/support")["messages"] == []
    assert api(admin, "GET", "/notifications")[0]["target"] == "/desk/contact"
    path = "/admin/contact/" + ticket["id"] + "/reply"
    payload = dict(body="Please attach a clearer image")
    api(other, "POST", path, payload, 403)
    state = api(t, "GET", "/notifications/live")
    assert state["unread"] == 1
    with ThreadPoolExecutor() as pool:
        future = pool.submit(api, t, "GET", "/notifications/live?after=" + state["cursor"])
        for _ in range(200):
            if uid in _waiters:
                break
            time.sleep(0.01)
        assert uid in _waiters
        api(admin, "POST", path, payload)
        result = future.result(timeout=4)
    assert result["unread"] == 2 and result["latest"]["target"] == "/desk/support"
    assert api(t, "GET", "/support")["messages"][0]["reply"] == payload["body"]
    api(admin, "POST", path, payload, 409)
    api(t, "POST", "/notifications/read")
    assert api(t, "GET", "/notifications/live")["unread"] == 0
    assert not api(other, "GET", "/notifications/live")["latest"]


def test_device_queue_privacy_and_stale_subscription(monkeypatch):
    def b64(b):
        return base64.urlsafe_b64encode(b).decode().rstrip("=")

    key = Vapid()
    key.generate_keys()
    monkeypatch.setattr(
        cfg,
        "vapid_private_key",
        b64(
            key.private_key.private_bytes(
                serialization.Encoding.DER,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        ),
    )
    monkeypatch.setattr(cfg, "frontend_url", "https://fixsure.example.com")
    browser = Vapid()
    browser.generate_keys()
    device = dict(
        endpoint="https://fcm.googleapis.com/fcm/send/fake-browser-token",
        auth_secret=b64(secrets.token_bytes(16)),
        public_key=b64(
            browser.public_key.public_bytes(
                serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
            )
        ),
    )
    customer = account("Owner")
    uid = api(customer, "GET", "/me")["id"]
    url = "/notifications/device"
    assert len(api(customer, "GET", url)["public_key"]) == 87
    api(customer, "PUT", url, {**device, "endpoint": "https://example.org/not-a-provider"}, 422)
    api(customer, "PUT", url, device)
    assert api(customer, "GET", url)["enabled"]
    status = 201
    received = []

    def fake(self, request, **kwargs):
        received.append(request)
        assert kwargs["allow_redirects"] is False
        response = Response()
        response.status_code = status
        response._content = b""
        return response

    monkeypatch.setattr(push.NoRedirects, "send", fake)
    for status in (201, 410):
        with Factory.begin() as db:
            notify(db, uid, "New service request with private information")
        assert push.deliver_push()
        assert not push.deliver_push()
        assert received[-1].headers["Content-Encoding"] == "aes128gcm"
        assert b"private information" not in received[-1].body
    assert len(received) == 2
    assert not api(customer, "GET", url)["enabled"]
    api(customer, "PUT", url, device)
    api(customer, "POST", "/auth/logout")
    with Factory.begin() as db:
        assert not db.scalar(select(PushDevice))


def test_status_recovery_preserves_approval_and_is_idempotent():
    from datetime import timedelta

    from sqlalchemy import delete
    from test_product import photo

    from app.models import Notice, Request, now
    from app.reconcile import EXPIRED, PENDING, reconcile
    from app.services.notifications import WAITING

    c, t, other = account("Customer"), account("Worker", "technician"), account("Someone")
    cat = api(c, "GET", "/categories")[0]["id"]
    api(
        t,
        "PUT",
        "/technicians/application",
        dict(
            skills="Cooling",
            address="First road",
            pins=["560001"],
            experience=2,
            categories=[cat],
            documents=[photo(t, "document")],
            photo_id=photo(t, "profile"),
        ),
    )
    appliance = api(c, "POST", "/appliances", dict(category_id=cat, brand="Cool", model="XY"), 201)
    job = api(
        c,
        "POST",
        "/requests",
        dict(
            appliance_id=appliance["id"],
            problem="Does not run",
            address="Market Street",
            pin="560001",
            appointment=(now() + timedelta(days=1)).isoformat(),
        ),
        201,
    )
    with Factory.begin() as db:
        db.execute(delete(Notice))
        report = reconcile(db)
        assert report["pending_matches"] == 1
        assert report["booking_inbox_added"] == report["pending_inbox_added"] == 1
    with Factory.begin() as db:
        report = reconcile(db)
        assert report["booking_inbox_added"] == report["pending_inbox_added"] == 0
    assert api(t, "GET", "/notifications/live")["latest"]["body"] == PENDING
    assert api(t, "GET", "/notifications/live")["latest"]["booking_id"] is None
    assert api(c, "GET", "/notifications/live")["latest"]["body"] == WAITING
    api(t, "GET", "/bookings/" + job["id"], code=403)
    assert api(other, "GET", "/notifications") == []
    with Factory.begin() as db:
        db.scalar(select(Request)).appointment = now() - timedelta(hours=2)
        assert reconcile(db)["requires_reschedule"] == 1
    assert api(c, "GET", "/notifications/live")["latest"]["body"] == EXPIRED


def test_read_only_delivery_check(capsys):
    import hashlib
    from datetime import timedelta

    from test_product import technician

    from app.check_delivery import run
    from app.models import now

    customer = account("Customer")
    cat = api(customer, "GET", "/categories")[0]["id"]
    technician("Worker", account("admin"), cat)
    appliance = api(
        customer, "POST", "/appliances", dict(category_id=cat, brand="Cool", model="XY"), 201
    )
    api(
        customer,
        "POST",
        "/requests",
        dict(
            appliance_id=appliance["id"],
            problem="Does not run",
            address="Market Street",
            pin="560001",
            appointment=(now() + timedelta(days=1)).isoformat(),
        ),
        201,
    )

    salt = secrets.token_hex(24)
    pair = ":".join(
        hashlib.sha256((salt + name + "@example.com").encode()).hexdigest()
        for name in ("customer", "worker")
    )
    run(f"{int(time.time()) - 60}:{salt}:{pair}")
    assert "FixSure delivery check" not in capsys.readouterr().out
    run(f"{int(time.time()) + 120}:{salt}:{pair}")
    result = capsys.readouterr().out
    assert "example.com" not in result and salt not in result and pair not in result
    assert "'status': 'verified'" in result and "'invitations': 1" in result
    assert "'customer_alerts': 1" in result and "'submitted': True" in result
    assert "'both_inboxes': 1" in result and "'technician_job_alerts': 1" in result
    assert "'customer_dispatch_alerts': 1" in result and "'customer_read': 0" in result
    api(customer, "POST", "/notifications/read")
    run(f"{int(time.time()) + 120}:{salt}:{pair}")
    assert "'customer_read': 1" in capsys.readouterr().out
