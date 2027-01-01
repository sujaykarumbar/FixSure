"""Opt-in Web Push. No contact details, addresses, messages or tokens in push bodies."""

import asyncio
import base64
import json
import logging
import re
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from urllib.parse import urlsplit

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from py_vapid import Vapid
from pywebpush import WebPushException, webpush
from sqlalchemy import select

from app.core.db import Factory
from app.core.settings import cfg
from app.models import Notice, PushDelivery, PushDevice, SessionToken, User, now
from app.services.events import listen
from app.services.notifications import deliver

log = logging.getLogger(__name__)


def public_key():
    if not cfg.vapid_private_key:
        return None
    public = Vapid.from_string(cfg.vapid_private_key).public_key
    raw = public.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def valid_device(p):
    try:
        url = urlsplit(p.endpoint)
        if (
            url.scheme != "https"
            or not re.fullmatch(
                r"fcm\.googleapis\.com|(?:[a-z0-9-]+\.)?push\.services\.mozilla\.com|"
                r"(?:[a-z0-9-]+\.)?push\.apple\.com|(?:[a-z0-9-]+\.)?notify\.windows\.com",
                url.netloc,
            )
            or not url.path.startswith("/")
            or len(url.path) < 8
            or url.fragment
        ):
            return False
        if any(ord(c) < 33 or ord(c) > 126 or c == "\\" for c in p.endpoint):
            return False
        point = base64.urlsafe_b64decode(p.public_key + "==")
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), point)
        return len(point) == 65 and len(base64.urlsafe_b64decode(p.auth_secret + "==")) == 16
    except (ValueError, TypeError):
        return False


class NoRedirects(requests.Session):
    def post(self, url, **kwargs):
        return super().post(url, allow_redirects=False, **kwargs)


def send(device, notice):
    heading = "Booking update" if notice.booking_id else "New notification"
    if notice.body.startswith("New service request"):
        heading = "New repair request"
    elif notice.target == "/desk/application":
        heading = "Verification update"
    elif notice.target in ("/desk/support", "/desk/contact"):
        heading = "Support update"
    payload = json.dumps({"title": heading, "id": notice.id})
    with NoRedirects() as http:
        webpush(
            subscription_info={
                "endpoint": device.endpoint,
                "keys": {"p256dh": device.public_key, "auth": device.auth_secret},
            },
            data=payload,
            vapid_private_key=cfg.vapid_private_key,
            vapid_claims={"sub": cfg.frontend_url},
            ttl=3600,
            timeout=6,
            headers={"Urgency": "high"},
            requests_session=http,
        )


def deliver_push():
    with Factory.begin() as db:
        item = db.scalar(
            select(PushDelivery)
            .where(PushDelivery.due <= now())
            .order_by(PushDelivery.due)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if not item:
            return False
        device = db.get(PushDevice, item.device_id)
        notice = db.get(Notice, item.notice_id)
        session = db.get(SessionToken, device.session_id)
        if (
            not session
            or session.revoked
            or session.expires <= now()
            or session.user_id != notice.user_id
            or not db.get(User, notice.user_id).active
        ):
            db.delete(device)
            return True
        if notice.seen or item.created_at < now() - timedelta(hours=1):
            db.delete(item)
            return True
        try:
            send(device, notice)
        except Exception as exc:
            code = getattr(getattr(exc, "response", None), "status_code", None)
            if isinstance(exc, WebPushException) and code in (404, 410):
                db.delete(device)
                return True
            if item.attempts < 3 and (code is None or code == 429 or code >= 500):
                item.attempts += 1
                item.due = now() + timedelta(seconds=5**item.attempts)
                return True
            log.warning("Push was not accepted (%s)", code or "delivery error")
        db.delete(item)
        return True


async def worker(fn):
    while True:
        with listen("outbox") as signal:
            try:
                if await asyncio.to_thread(fn):
                    continue
            except Exception:
                log.warning("Notification queue unavailable. Retrying.")
            try:
                await asyncio.wait_for(signal.wait(), timeout=6)
            except TimeoutError:
                pass


@asynccontextmanager
async def lifespan(app):
    tasks = []
    if cfg.vapid_private_key:
        tasks.append(asyncio.create_task(worker(deliver_push)))
    if (cfg.smtp_host and cfg.smtp_from) or (
        cfg.twilio_sid and cfg.twilio_token and cfg.twilio_from
    ):
        tasks.append(asyncio.create_task(worker(deliver)))
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
