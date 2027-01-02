"""Single approved maintenance run, bound to the inspected account set and deadline."""

import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, or_, select, text

from app.check_delivery import report
from app.core.db import Factory
from app.core.settings import cfg
from app.models import Audit, Base, Booking, Category, Contact, User, now

CUTOFF = datetime(2027, 1, 2, 8, 31, 30, tzinfo=timezone.utc)
APPROVED_OPERATION = "b9a535277c47debe68c697612da3123a97d572da7c3dbb17ca81c95ab7fcf4ca"


def reset(db, ticket, cutoff, accounts):
    if not cfg.postgres_files or cfg.s3_bucket or not 32 <= len(cfg.first_admin_token) <= 256:
        return None
    if not cutoff <= now() < cutoff + timedelta(minutes=15):
        return None
    db.execute(text("SET LOCAL lock_timeout = '6s'"))
    db.execute(text("SET LOCAL statement_timeout = '15s'"))
    db.execute(text("SELECT pg_advisory_xact_lock(4711381)"))
    db.execute(text("SELECT pg_advisory_xact_lock(4711382)"))
    # Only include tables whose records depend on a FixSure user.
    tables = []
    for table in Base.metadata.sorted_tables:
        if table is User.__table__ or any(fk.column.table in tables for fk in table.foreign_keys):
            tables.append(table)
    if set(tables) != set(Base.metadata.tables.values()) - {Category.__table__}:
        return None
    db.execute(
        text("LOCK TABLE " + ", ".join(t.name for t in tables) + " IN SHARE ROW EXCLUSIVE MODE")
    )
    info = report(db, ticket)
    required = dict(
        accounts=accounts,
        total_bookings=2,
        status="verified",
        both_inboxes=2,
        invitations=2,
        paid=0,
        customer_active=True,
        technician_active=True,
    )
    if not info or any(info.get(k) != v for k, v in required.items()):
        return None
    if info["payloads"] != info["stored_files"] or not info["categories"]:
        return None
    if db.scalar(select(User.id).where(User.created_at > cutoff).limit(1)):
        return None
    if db.scalar(select(Booking.id).where(Booking.created_at > cutoff).limit(1)):
        return None
    if db.scalar(select(func.count()).select_from(User).filter_by(role="admin", active=True)) != 1:
        return None

    # Preserve independent public enquiries, non-account rate-limit flags and the catalogue.
    removed = {}
    for table in reversed(tables):
        stmt = delete(table)
        if table is Contact.__table__:
            stmt = stmt.where(
                or_(
                    Contact.user_id.is_not(None),
                    func.lower(Contact.email).in_(select(func.lower(User.email))),
                )
            )
        if table is Audit.__table__:
            stmt = stmt.where(or_(Audit.actor_id.is_not(None), Audit.action != "flag.velocity"))
        removed[table.name] = db.execute(stmt).rowcount
    for table in tables:
        q = select(table.c.id).limit(1)
        if table is Contact.__table__:
            q = q.where(Contact.user_id.is_not(None))
        if table is Audit.__table__:
            q = q.where(Audit.actor_id.is_not(None))
        if db.scalar(q) is not None:
            raise RuntimeError("Residual account data")
    if (
        removed["users"] != accounts
        or removed["bookings"] != 2
        or removed["file_payloads"] != info["payloads"]
    ):
        raise RuntimeError("Incomplete reset")
    if db.scalar(select(func.count()).select_from(Category)) != info["categories"]:
        raise RuntimeError("Catalog changed")
    return dict(
        accounts_removed=removed["users"],
        bookings_removed=removed["bookings"],
        notices_removed=removed["notifications"],
        uploads_removed=removed["file_payloads"],
        sessions_removed=removed["sessions"],
        accounts_left=0,
        categories=info["categories"],
    )


if __name__ == "__main__":
    digest = hashlib.sha256(os.environ.get("FIXSURE_MAINTENANCE", "").encode()).hexdigest()
    if secrets.compare_digest(digest, APPROVED_OPERATION):
        with Factory.begin() as db:
            result = reset(db, os.environ.get("FIXSURE_DELIVERY_CHECK", ""), CUTOFF, 4)
        print("FixSure account reset", result if result else "skipped")
