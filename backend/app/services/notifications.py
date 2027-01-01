import smtplib
import ssl
from email.message import EmailMessage

import httpx
from sqlalchemy import or_, select

from app.core.db import Factory, add
from app.core.settings import cfg
from app.models import Notice, PushDelivery, PushDevice, SessionToken, User, now
from app.services.events import changed

WAITING = "Your booking is saved but not confirmed. We’ll notify you when a verified technician is invited."


def mail(address, subject, body):
    if not (cfg.smtp_host and cfg.smtp_from):
        return "unconfigured"
    m = EmailMessage()
    m["To"] = address
    m["From"] = cfg.smtp_from
    m["Subject"] = subject
    m.set_content(body)
    try:
        with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=10) as smtp:
            smtp.starttls(context=ssl.create_default_context())
            if cfg.smtp_user:
                smtp.login(cfg.smtp_user, cfg.smtp_password)
            smtp.send_message(m)
        return "accepted"
    except (OSError, smtplib.SMTPException):
        return "failed"


def mobile(phone, body):
    if not phone:
        return "unavailable"
    sender = cfg.twilio_from
    target = ("whatsapp:" if sender.startswith("whatsapp:") else "") + (
        phone if phone.startswith("+") else "+91" + phone
    )
    try:
        result = httpx.post(
            f"https://api.twilio.com/2010-04-01/Accounts/{cfg.twilio_sid}/Messages.json",
            auth=(cfg.twilio_sid, cfg.twilio_token),
            data={"To": target, "From": sender, "Body": body},
            timeout=10,
        )
        return "accepted" if result.is_success else "failed"
    except httpx.HTTPError:
        return "failed"


def admins(db, body, target):
    for uid in db.scalars(select(User.id).filter_by(role="admin", active=True)):
        notify(db, uid, body, target=target)


def notify(db, user_id, body, booking=None, *, target=None, push=True):
    if user_id:
        notice = add(
            db,
            Notice,
            user_id=user_id,
            body=body,
            target=target,
            booking_id=booking.id if booking else None,
            email_state="queued" if cfg.smtp_host and cfg.smtp_from else "unconfigured",
            mobile_state="queued"
            if cfg.twilio_sid and cfg.twilio_token and cfg.twilio_from
            else "unconfigured",
        )

        changed(db, user_id)
        if cfg.vapid_private_key and push:
            devices = (
                select(PushDevice.id)
                .join(SessionToken, SessionToken.id == PushDevice.session_id)
                .where(
                    PushDevice.user_id == user_id,
                    ~SessionToken.revoked,
                    SessionToken.expires > now(),
                )
            )
            for device in db.scalars(devices):
                add(db, PushDelivery, notice_id=notice.id, device_id=device)


def deliver():
    with Factory.begin() as db:
        n = db.scalar(
            select(Notice)
            .where(or_(Notice.email_state == "queued", Notice.mobile_state == "queued"))
            .order_by(Notice.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if not n:
            return False
        user = db.get(User, n.user_id)
        if not user.active:
            n.email_state = n.mobile_state = "skipped"
            return True
        if n.email_state == "queued":
            n.email_state = mail(
                user.email, "FixSure update", n.body + "\n" + cfg.frontend_url + "/desk"
            )
        if n.mobile_state == "queued":
            n.mobile_state = mobile(user.phone, "FixSure: " + n.body)
        return True


if __name__ == "__main__":
    from time import sleep

    while True:
        if not deliver():
            sleep(3)
