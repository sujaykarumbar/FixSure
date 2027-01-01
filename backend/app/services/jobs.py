from sqlalchemy import select

from app.core.db import add, audit, check, data, get, many, one
from app.models import (
    Booking,
    Complaint,
    History,
    Invoice,
    Item,
    Media,
    Message,
    Offer,
    Part,
    Payment,
    Photo,
    Quote,
    Repair,
    Request,
    Review,
    Tech,
    User,
    Warranty,
)
from app.services.notifications import notify

OPEN = (
    "pending",
    "request_received",
    "technician_assigned",
    "accepted",
    "quotation_submitted",
    "awaiting_customer_approval",
)


def access(db, me, id, lock=False):
    b = get(db, Booking, id, lock)
    r = get(db, Request, b.request_id)
    if me.role == "customer":
        check(r.customer_id == me.id)
    elif me.role == "technician":
        if b.technician_id:
            check(b.technician_id == me.id)
        else:
            check(b.status in OPEN and one(db, Tech, user_id=me.id, status="verified"))
            offer = one(db, Offer, booking_id=id, technician_id=me.id)
            check(offer and offer.status in ("assigned", "accepted", "quoted"))
    else:
        check(me.role == "admin")
    return b, r


def state(db, b, me, status, note=""):
    b.status = status
    add(db, History, booking_id=b.id, actor_id=me.id, status=status, note=note)
    audit(db, me, "booking." + status, b, note=note)


def invites(db, b, r, me, ids):
    for id in ids:
        add(db, Offer, booking_id=b.id, technician_id=id)
        notify(db, id, "New service request in " + r.pin, b)
    if ids:
        state(db, b, me, "technician_assigned")


def rebalance(db, b, me):
    statuses = {o.status for o in many(db, Offer, booking_id=b.id)}
    new = next(
        (
            s
            for key, s in [
                ("quoted", "awaiting_customer_approval"),
                ("accepted", "accepted"),
                ("assigned", "technician_assigned"),
            ]
            if key in statuses
        ),
        "request_received",
    )
    if new != b.status:
        state(db, b, me, new)


def mine(db, me):
    q = select(Booking).join(Request)
    if me.role == "customer":
        return q.where(Request.customer_id == me.id)
    if me.role == "technician":
        pending = (
            select(Offer.booking_id)
            .join(Tech, Tech.user_id == Offer.technician_id)
            .where(
                Tech.status == "verified",
                Offer.technician_id == me.id,
                Offer.status.in_(["assigned", "accepted", "quoted"]),
            )
        )
        return q.where(
            (Booking.technician_id == me.id)
            | (
                (Booking.technician_id.is_(None))
                & Booking.status.in_(OPEN)
                & Booking.id.in_(pending)
            )
        )
    return q


def summary(db, b, me):
    r = get(db, Request, b.request_id)
    return dict(
        id=b.id,
        status=b.status,
        appointment=r.appointment,
        urgency=r.urgency,
        device=r.snapshot,
        problem=r.problem,
        pin=r.pin,
        created_at=b.created_at,
        customer_confirmed=b.customer_confirmed,
        technician_id=b.technician_id,
    )


def quote_info(db, q):
    return dict(
        **data(q),
        technician=get(db, User, q.technician_id).name,
        items=[data(i) for i in many(db, Item, quote_id=q.id)],
    )


def repair_info(db, repair):
    if not repair:
        return None
    return dict(
        **data(repair),
        warranty=data(one(db, Warranty, repair_id=repair.id)),
        parts=[data(p) for p in many(db, Part, repair_id=repair.id)],
        photos=[data(p) for p in many(db, Photo, repair_id=repair.id)],
    )


def detail(db, b, r, me):
    full = me.role != "technician" or me.id == b.technician_id

    def rows(model):
        return many(db, model, booking_id=b.id)

    tech = get(db, User, b.technician_id) if b.technician_id else None
    return dict(
        **summary(db, b, me),
        appliance_id=r.appliance_id if full else None,
        request_id=r.id,
        address=r.address if full else None,
        technician=tech.name if tech else None,
        media=[data(get_file(db, m.file_id), "owner_id") for m in many(db, Media, request_id=r.id)],
        history=[data(h, "actor_id") for h in rows(History)] if full else [],
        offers=[
            data(o) for o in rows(Offer) if me.role != "technician" or o.technician_id == me.id
        ],
        quotes=[
            quote_info(db, q)
            for q in rows(Quote)
            if me.role != "technician" or q.technician_id == me.id
        ],
        messages=[data(m) for m in rows(Message)] if full else [],
        repair=repair_info(db, one(db, Repair, booking_id=b.id)),
        invoice=data(one(db, Invoice, booking_id=b.id)),
        payment=data(one(db, Payment, booking_id=b.id), "checkout"),
        review=data(one(db, Review, booking_id=b.id)),
        complaints=[data(c) for c in rows(Complaint)] if full else [],
    )


def get_file(db, id):
    from app.models import File

    return get(db, File, id)
