from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import func, or_, select, update

from app import schemas as s
from app.api.auth import Admin, Me, profile, revoke
from app.core.db import DB, add, audit, change, check, data, get, one
from app.models import (
    Appliance,
    Audit,
    Booking,
    Category,
    Commission,
    Complaint,
    Contact,
    Document,
    Notice,
    Offer,
    Payment,
    Review,
    Tech,
    User,
    now,
)
from app.services.events import changed
from app.services.jobs import catch_up, mine
from app.services.notifications import notify

router = APIRouter()


@router.get("/admin/users")
def users(
    db: DB,
    me: Admin,
    role: str = "",
    search: str = "",
    status: str = "",
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
):
    q = select(User)
    if role:
        q = q.where(User.role == role)
    if search:
        q = q.where(or_(User.name.ilike("%" + search + "%"), User.email.ilike("%" + search + "%")))
    if status:
        q = q.join(Tech).where(Tech.status == status)
    return [
        profile(db, u)
        for u in db.scalars(q.order_by(User.created_at.desc()).offset(offset).limit(limit))
    ]


@router.put("/admin/users/{id}")
def suspend(id: s.ID, p: s.Account, me: Admin, db: DB):
    u = get(db, User, id, True)
    check(u.role != "admin")
    u.active = p.active
    if not p.active:
        revoke(db, u.id)
    audit(db, me, "account reactivated" if u.active else "account suspended", u, reason=p.reason)
    if p.active and u.role == "technician":
        catch_up(db, id, me)
    return profile(db, u)


@router.put("/admin/verify/{id}")
def verify(id: s.ID, p: s.Verdict, db: DB, me: Admin):
    t = db.scalar(select(Tech).where(Tech.user_id == id).with_for_update())
    check(t, "Technician not found", 404)
    check(
        p.status != "verified" or (one(db, Document, user_id=id) and t.photo_id),
        "Documents and photograph required",
        409,
    )
    change(t, p.model_dump())
    audit(db, me, "verification." + p.status, t, reason=p.reason)
    notify(
        db,
        id,
        {
            "verified": "You’re approved. You can now receive matching repair requests.",
            "more_documents": "More documents are required. Check the verification instructions.",
            "rejected": "Your verification was declined. Review the reason and update your application.",
            "suspended": "Your verification was suspended. Contact support for details.",
        }[p.status],
        target="/desk/application",
    )
    if p.status == "verified":
        invited = catch_up(db, id, me)
        notice = f"Technician approved. New job invitations sent · {invited}."
    else:
        notice = "Review saved · " + p.status.replace("_", " ") + "."
    notify(db, me.id, notice, target="/desk/users", push=False)
    return data(t)


@router.post("/admin/categories", status_code=201)
def category(p: s.Service, me: Admin, db: DB):
    c = add(db, Category, **p.model_dump())
    audit(db, me, "category added", c)
    return data(c)


@router.put("/admin/categories/{id}")
def edit_service(p: s.Service, id: s.ID, me: Admin, db: DB):
    c = get(db, Category, id, True)
    audit(db, me, "category edited", c, old_name=c.name, active=p.active)
    return data(change(c, p.model_dump()))


@router.post("/admin/reviews/{id}/remove")
def remove(id: s.ID, p: s.Reason, me: Admin, db: DB):
    r = get(db, Review, id, True)
    check(not r.removed, "Already removed", 409)
    r.removed = p.reason
    audit(db, me, "review removed", r, reason=p.reason)
    return data(r)


@router.get("/admin/list/{section}")
def records(
    section: Literal["categories", "audit", "complaints", "reviews", "contact", "flags"],
    db: DB,
    me: Admin,
    actor: s.ID | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
):
    m = {
        "categories": Category,
        "audit": Audit,
        "reviews": Review,
        "complaints": Complaint,
        "contact": Contact,
        "flags": Audit,
    }[section]
    q = select(m)
    if actor and m == Audit:
        q = q.where(Audit.actor_id == actor)
    if section == "flags":
        q = q.where(Audit.action.like("flag.%"))
    return [
        data(x) for x in db.scalars(q.order_by(m.created_at.desc()).offset(offset).limit(limit))
    ]


@router.get("/notifications")
def notifications(
    db: DB, me: Me, offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)
):
    return [
        data(n)
        for n in db.scalars(
            select(Notice)
            .filter_by(user_id=me.id)
            .order_by(Notice.created_at.desc(), Notice.id.desc())
            .offset(offset)
            .limit(limit)
        )
    ]


@router.post("/notifications/read")
def seen(db: DB, me: Me):
    changed(db, me.id)
    db.execute(update(Notice).where(Notice.user_id == me.id).values(seen=True))
    return {"ok": True}


@router.get("/dashboard")
def dashboard(me: Me, db: DB):
    ids = mine(db, me).subquery()

    def count(model, *where):
        return db.scalar(select(func.count()).select_from(model).where(*where))

    stats = dict(db.execute(select(ids.c.status, func.count()).group_by(ids.c.status)).all())
    summary = dict(
        statuses=stats,
        total=sum(stats.values()),
        unread=count(Notice, Notice.user_id == me.id, ~Notice.seen),
    )
    summary["active"] = sum(
        n for s, n in stats.items() if s not in ("cancelled", "completed", "disputed")
    )
    if me.role == "customer":
        summary["appliances"] = count(
            Appliance, Appliance.customer_id == me.id, ~Appliance.archived
        )
    if me.role == "technician":
        summary["invitations"] = count(
            Offer,
            Offer.technician_id == me.id,
            Offer.status == "assigned",
            Offer.booking_id.in_(select(ids.c.id)),
        )
        summary["active"] -= summary["invitations"]
        summary["rating"] = db.scalar(
            select(func.avg(Review.rating)).filter_by(technician_id=me.id, removed="")
        )

    def month(col):
        return func.to_char(func.timezone("Asia/Kolkata", col), "YYYY-MM")

    periods = {}
    d = (now() + timedelta(hours=5, minutes=30)).date().replace(day=1)
    for i in range(6):
        periods[d.strftime("%Y-%m")] = dict(
            month=d.strftime("%Y-%m"), bookings=0, customers=0, income=0
        )
        d = (d - timedelta(days=1)).replace(day=1)

    def fill(key, query):
        for m, n in db.execute(query):
            if m in periods:
                periods[m][key] = n

    m = month(ids.c.created_at)
    fill("bookings", select(m, func.count()).select_from(ids).group_by(m))
    if me.role == "admin":
        summary.update(
            customers=count(User, User.role == "customer"),
            technicians=count(Tech),
            verified=count(Tech, Tech.status == "verified"),
            pending=count(Tech, Tech.status == "pending", Tech.photo_id.is_not(None)),
        )
        m = month(User.created_at)
        fill("customers", select(m, func.count()).where(User.role == "customer").group_by(m))
        summary["performance"] = [
            dict(name=name, completed=n)
            for name, n in db.execute(
                select(User.name, func.count(Booking.id))
                .join(Booking, Booking.technician_id == User.id)
                .where(Booking.status == "completed")
                .group_by(User.id)
                .order_by(func.count(Booking.id).desc())
                .limit(15)
            )
        ]
    if me.role != "customer":
        value = (
            Commission.amount
            if me.role == "admin"
            else Payment.amount - Payment.refunded - Commission.amount
        )
        m = month(Payment.paid_at)
        q = (
            select(m, func.sum(value))
            .select_from(Payment)
            .join(Commission)
            .where(Payment.booking_id.in_(select(ids.c.id)))
            .group_by(m)
        )
        fill("income", q)
        summary["income"] = sum(n for _, n in db.execute(q))
    summary["trends"] = list(reversed(periods.values()))
    return summary
