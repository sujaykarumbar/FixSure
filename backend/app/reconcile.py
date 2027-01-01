"""Recover untouched open requests at deployment. Log counts only."""

from sqlalchemy import func, select

from app.core.db import Factory
from app.models import Tech, User
from app.services.jobs import catch_up, matching_jobs, waiting_jobs


def reconcile(db):
    def count(stmt):
        return db.scalar(select(func.count()).select_from(stmt.subquery()))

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
    print(
        "FixSure matching",
        dict(
            admins=count(select(User).filter_by(role="admin", active=True)),
            approved=count(active.filter(Tech.status == "verified")),
            review=count(pending),
            upcoming_unmatched=before - sent,
            pending_matches=pending_matches,
            invited=sent,
        ),
    )


if __name__ == "__main__":
    with Factory.begin() as db:
        reconcile(db)
