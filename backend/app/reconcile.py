"""Recover missing inbox entries and unattended requests. Log only aggregate counts."""

from sqlalchemy import func, select, text

from app.core.db import Factory, one
from app.models import Booking, Notice, Offer, Request, Tech, User, now
from app.services.jobs import catch_up, matching_jobs, waiting_jobs
from app.services.notifications import WAITING, notify

EXPIRED = "Your requested time has passed without a confirmed technician. Open the booking and select Reschedule."
PENDING = "Your application is saved and waiting for administrator approval. Open Verification to contact support."


def recover_status(db, pending):
    """Restore missing state for pre-alert accounts, without disclosing a job to a pending applicant."""
    restored_tech = restored_customer = expired = 0
    applications = pending.where(
        ~select(Notice.id)
        .where(
            Notice.user_id == Tech.user_id,
            Notice.target == "/desk/application",
            Notice.created_at >= Tech.updated_at,
        )
        .exists()
    )
    for tech in db.scalars(applications.order_by(Tech.id).with_for_update(of=Tech)):
        notify(db, tech.user_id, PENDING, target="/desk/application")
        restored_tech += 1

    # A manually selected or previously declined invitation must stay untouched.
    unassigned = (
        select(Booking, Request)
        .join(Request, Request.id == Booking.request_id)
        .join(User, User.id == Request.customer_id)
        .where(
            User.active,
            Booking.status == "request_received",
            Booking.technician_id.is_(None),
            ~select(Offer.id).where(Offer.booking_id == Booking.id).exists(),
        )
    )
    customers = set()
    for booking, request in db.execute(unassigned.order_by(Booking.id).with_for_update(of=Booking)):
        customers.add(request.customer_id)
        past = request.appointment <= now()
        expired += int(past)
        body = EXPIRED if past else WAITING
        if not one(db, Notice, user_id=request.customer_id, booking_id=booking.id, body=body):
            notify(db, request.customer_id, body, booking)
            restored_customer += 1
    return dict(
        pending_inbox_added=restored_tech,
        booking_inbox_added=restored_customer,
        unassigned_customers=len(customers),
        requires_reschedule=expired,
    )


def reconcile(db):
    def count(stmt):
        return db.scalar(select(func.count()).select_from(stmt.subquery()))

    db.execute(text("SELECT pg_advisory_xact_lock(4711382)"))
    before = count(waiting_jobs())
    sent = 0
    active = select(Tech).join(User, User.id == Tech.user_id).where(User.active)
    if before:
        for t in db.scalars(active.filter(Tech.status == "verified").order_by(Tech.created_at)):
            sent += catch_up(db, t.user_id)
            if sent == before:
                break
    pending = active.filter(Tech.status == "pending", Tech.photo_id.is_not(None))
    pending_matches = (
        sum(count(matching_jobs(t.user_id)) for t in db.scalars(pending)) if before > sent else 0
    )
    report = dict(
        admins=count(select(User).filter_by(role="admin", active=True)),
        approved=count(active.filter(Tech.status == "verified")),
        review=count(pending),
        upcoming_unmatched=before - sent,
        pending_matches=pending_matches,
        invited=sent,
        **recover_status(db, pending),
    )
    return report


if __name__ == "__main__":
    with Factory.begin() as db:
        report = reconcile(db)
    print("FixSure matching", report)
