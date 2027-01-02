"""Optional, read-only operator check for booking delivery. No HTTP route or account identifiers in output."""

import os
import re
import time

from sqlalchemy import func, select, text

from app.core.db import Factory
from app.models import (
    Booking,
    Category,
    Document,
    File,
    FilePayload,
    Notice,
    Offer,
    Payment,
    PushDevice,
    Request,
    SessionToken,
    Tech,
    User,
    now,
)
from app.services.jobs import matching_jobs


def report(db, ticket):
    # A short-lived selector is expiry:salt:customer_digest:technician_digest.
    # Each digest is SHA256(salt + lowercase email), in hex. Never log inputs.
    if not re.fullmatch(r"[0-9]{10}:[a-f0-9]{48}:[a-f0-9]{64}:[a-f0-9]{64}", ticket):
        return None
    expiry, salt, customer, technician = ticket.split(":")
    if not 0 < int(expiry) - time.time() <= 900:
        return None

    def lookup(digest):
        return db.execute(
            select(User.id, User.role, User.active).where(
                text("encode(sha256(convert_to(:salt || lower(email), 'UTF8')), 'hex') = :digest")
            ),
            {"salt": salt, "digest": digest},
        ).one_or_none()

    def count(stmt):
        return db.scalar(select(func.count()).select_from(stmt.subquery()))

    def devices(uid):
        return count(
            select(PushDevice.id)
            .join(SessionToken, SessionToken.id == PushDevice.session_id)
            .where(PushDevice.user_id == uid, ~SessionToken.revoked, SessionToken.expires > now())
        )

    c, t = lookup(customer), lookup(technician)
    result = dict(customer=c.role if c else None, technician=t.role if t else None)
    result.update(
        accounts=count(select(User.id)),
        total_bookings=count(select(Booking.id)),
        stored_files=count(select(File.id)),
        payloads=count(select(FilePayload.id)),
        paid=count(select(Payment.id).where(Payment.paid_at.is_not(None))),
        categories=count(select(Category.id)),
        active_sessions=count(
            select(SessionToken.id).where(~SessionToken.revoked, SessionToken.expires > now())
        ),
    )
    if not c or not t or c.role != "customer" or t.role != "technician":
        return result
    bookings = (
        select(Booking.id)
        .join(Request, Request.id == Booking.request_id)
        .where(Request.customer_id == c.id)
    )
    # Correlate the exact pair on each booking. A receipt for a waiting request
    # alone must never count as delivery of an invitation or a dispatch update.
    invited = select(Offer.booking_id).where(
        Offer.technician_id == t.id, Offer.booking_id.in_(bookings)
    )

    def alerts(user_id, *filters):
        return (
            select(Notice.booking_id)
            .where(Notice.user_id == user_id, Notice.booking_id.in_(invited), *filters)
            .distinct()
        )

    tech_alerts = alerts(t.id, Notice.body.startswith("New service request · "))
    customer_dispatch = alerts(
        c.id,
        Notice.body.in_(
            (
                "A verified technician now covers your request. Invitation sent.",
                "Request received. Technicians invited.",
            )
        )
        | Notice.body.like("Sent % additional technician invitation(s)."),
    )
    result.update(
        technician_job_alerts=count(tech_alerts),
        customer_dispatch_alerts=count(customer_dispatch),
        both_inboxes=count(tech_alerts.intersect(customer_dispatch)),
        technician_read=count(tech_alerts.where(Notice.seen)),
        customer_read=count(customer_dispatch.where(Notice.seen)),
        customer_active=c.active,
        technician_active=t.active,
        status=db.scalar(select(Tech.status).filter_by(user_id=t.id)),
        submitted=bool(db.scalar(select(Tech.photo_id).filter_by(user_id=t.id)))
        and bool(db.scalar(select(Document.id).filter_by(user_id=t.id).limit(1))),
        bookings=count(bookings),
        matches=count(matching_jobs(t.id).where(Request.customer_id == c.id)),
        invitations=count(
            select(Offer.id).where(Offer.technician_id == t.id, Offer.booking_id.in_(bookings))
        ),
        customer_alerts=count(
            select(Notice.booking_id)
            .where(Notice.user_id == c.id, Notice.booking_id.in_(bookings))
            .distinct()
        ),
        verification_alerts=count(
            select(Notice.id).filter_by(user_id=t.id, target="/desk/application")
        ),
        customer_devices=devices(c.id),
        technician_devices=devices(t.id),
    )
    return result


def run(ticket):
    if not ticket:
        return
    try:
        with Factory.begin() as db:
            db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            db.execute(text("SET LOCAL statement_timeout = '3s'"))
            result = report(db, ticket)
        if result:
            print("FixSure delivery check", result)
    except Exception:
        # A diagnostic failure must not affect serving traffic or log query parameters.
        print("FixSure delivery check unavailable")


if __name__ == "__main__":
    run(os.environ.get("FIXSURE_DELIVERY_CHECK", ""))
