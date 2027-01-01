from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import delete
from test_product import account, api, photo

from app.core.db import Factory
from app.core.settings import cfg
from app.main import app
from app.models import User
from app.reconcile import reconcile


def test_owner_setup_is_single_use_and_separate(monkeypatch):
    with Factory.begin() as db:
        db.execute(delete(User).where(User.role == "admin"))
    customer = account("existing")
    payload = dict(email="existing@example.com", password="unit-test-password", token="a" * 40)
    monkeypatch.setattr(cfg, "first_admin_token", "")
    api(customer, "POST", "/auth/first-admin", payload, 403)
    monkeypatch.setattr(cfg, "first_admin_token", "b" * 40)
    api(customer, "POST", "/auth/first-admin", payload, 403)
    payload["token"] = cfg.first_admin_token
    api(customer, "POST", "/auth/first-admin", payload, 409)
    assert api(customer, "GET", "/me")["role"] == "customer"
    payload["email"] = "owner@example.com"
    owner = TestClient(app)
    result = api(owner, "POST", "/auth/first-admin", payload, 201)
    assert result["role"] == "admin"
    api(owner, "POST", "/auth/first-admin", {**payload, "email": "second@example.com"}, 409)


def test_one_cookie_jar_two_separate_accounts():
    browser = TestClient(app)
    scopes = {}
    for role in ["customer", "technician"]:
        payload = dict(
            role=role,
            email=role + "@example.com",
            name=role,
            phone="9999999999",
            password="test-password-only",
        )
        result = api(
            browser, "POST", "/auth/register", payload, 201, headers={"X-FixSure-Session": "new"}
        )
        scopes[role] = {"X-FixSure-Session": result["session_scope"]}
    for _ in range(2):
        for role, header in scopes.items():
            assert api(browser, "POST", "/auth/refresh", headers=header)["role"] == role
    api(browser, "POST", "/auth/logout", headers=scopes["customer"])
    api(browser, "POST", "/auth/refresh", code=401, headers=scopes["customer"])
    assert (
        api(browser, "POST", "/auth/refresh", headers=scopes["technician"])["role"] == "technician"
    )


def test_pending_matching_and_approval_after_request():
    admin, c, t = account("admin"), account("Owner"), account("Worker", "technician")
    cat, other = api(c, "GET", "/categories")[:2]

    def job(category, pin):
        dev = api(
            c,
            "POST",
            "/appliances",
            dict(category_id=category["id"], brand="Cool", model="XY"),
            201,
        )
        j = api(
            c,
            "POST",
            "/requests",
            dict(
                appliance_id=dev["id"],
                problem="No power",
                address="First road",
                pin=pin,
                appointment=(datetime.now(timezone.utc) + timedelta(days=1)).isoformat(),
            ),
            201,
        )
        assert j["status"] == "request_received"
        return "/bookings/" + j["id"]

    match = job(cat, "560001")
    wrong_pin = job(cat, "560002")
    wrong_device = job(other, "560001")
    cancelled = job(cat, "560001")
    api(c, "POST", cancelled + "/cancel", dict(reason="Cancelled visit"))
    uid = api(
        t,
        "PUT",
        "/technicians/application",
        dict(
            skills="Cooling systems",
            address="First road",
            pins=["560001"],
            experience=2,
            categories=[cat["id"]],
            documents=[photo(t, "document")],
            photo_id=photo(t, "profile"),
        ),
    )["id"]
    with Factory.begin() as db:
        reconcile(db)
    api(t, "GET", match, code=403)
    assert api(t, "GET", "/bookings") == []
    for _ in range(2):
        api(
            admin,
            "PUT",
            "/admin/verify/" + uid,
            dict(status="verified", reason="Checked application"),
        )
    assert api(t, "GET", "/dashboard")["invitations"] == 1
    assert api(t, "GET", match)["address"] is None
    for url in [wrong_device, wrong_pin, cancelled]:
        api(t, "GET", url, code=403)
    assert len(api(c, "GET", match)["offers"]) == 1
    api(t, "POST", match + "/accept")
    assert api(c, "GET", match)["status"] == "accepted"
