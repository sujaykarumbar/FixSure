from typing import Literal

from fastapi import APIRouter, Query
from sqlalchemy import delete, select

from app import schemas as s
from app.api.auth import Admin, Customer, Me, Technician
from app.api.catalog import appliance, candidates
from app.core.db import DB, add, audit, change, check, data, get, many, one
from app.models import (
    Appliance,
    Booking,
    Category,
    Complaint,
    Dispute,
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
    now,
)
from app.services.jobs import OPEN, access, detail, invites, mine, rebalance, state, summary
from app.services.notifications import notify
from app.services.storage import owned

router = APIRouter()


def assign(db, me, p, b=None):
    editing = b is not None
    a = appliance(db, p.appliance_id, me)
    cat = get(db, Category, a.category_id)
    check(cat.active, "Service disabled", 409)
    previous = set()
    if b:
        previous = {
            o.technician_id for o in many(db, Offer, booking_id=b.id) if o.status == "assigned"
        }
        check(
            b.status in ("request_received", "technician_assigned"),
            "Jobs with a response cannot be edited",
            409,
        )
        r = get(db, Request, b.request_id)
        check(a.id == r.appliance_id, "Appliance mismatch", 409)
        for model, col, key in [(Media, Media.request_id, r.id), (Offer, Offer.booking_id, b.id)]:
            db.execute(delete(model).where(col == key))
    values = p.model_dump(exclude={"technicians", "media"})
    if not b:
        r = add(
            db,
            Request,
            customer_id=me.id,
            snapshot={"category": cat.name, "brand": a.brand, "model": a.model},
            **values,
        )
        b = add(db, Booking, request_id=r.id, status="pending")
        state(db, b, me, "pending")
    else:
        change(r, values)
    state(db, b, me, "request_received")
    for id in set(p.media):
        owned(db, me, id, "request")
        add(db, Media, request_id=r.id, file_id=id)
    if not editing and not p.technicians:
        # Order discovery and approval if a new request arrives during review.
        db.scalar(
            select(Category.id).where(Category.id == a.category_id).with_for_update(read=True)
        )
    q = candidates(a.category_id, p.pin)
    if p.technicians:
        q = q.where(Tech.user_id.in_(p.technicians))
    ids = [t.user_id for t in db.scalars(q.limit(10))]
    check(
        not p.technicians or set(ids) == set(p.technicians),
        "Choose verified technicians who cover this PIN and category",
        422,
    )
    invites(db, b, r, me, ids)
    for uid in previous.difference(ids):
        notify(db, uid, "The request was updated. Your previous invitation is no longer active.")
    notify(
        db,
        me.id,
        "Request received. "
        + (
            "Technicians invited."
            if ids
            else "Waiting for an approved technician in your PIN code and appliance category. We’ll invite one automatically before your visit."
        ),
        b,
    )
    return summary(db, b, me)


@router.post("/requests", status_code=201)
def create(p: s.Job, db: DB, me: Customer):
    return assign(db, me, p)


@router.put("/requests/{id}")
def edit_request(id: s.ID, p: s.Job, db: DB, me: Customer):
    b, _ = access(db, me, id, True)
    return assign(db, me, p, b)


@router.get("/requests")
@router.get("/bookings")
def bookings(
    db: DB,
    me: Me,
    status: str = "",
    offset: int = Query(0, ge=0),
    limit: int = Query(30, ge=1, le=100),
):
    q = mine(db, me)
    if status:
        q = q.where(Booking.status == status)
    return [
        summary(db, b, me)
        for b in db.scalars(q.order_by(Booking.updated_at.desc()).limit(limit).offset(offset))
    ]


@router.get("/requests/{id}")
@router.get("/bookings/{id}")
def read_booking(id: s.ID, db: DB, me: Me):
    return detail(db, *access(db, me, id), me)


@router.post("/bookings/{id}/match")
def match(id: s.ID, db: DB, me: Me):
    b, r = access(db, me, id, True)
    check(me.role in ("customer", "admin") and b.status in OPEN)
    old = select(Offer.technician_id).where(Offer.booking_id == id)
    q = candidates(get(db, Appliance, r.appliance_id).category_id, r.pin).where(
        Tech.user_id.not_in(old)
    )
    ids = [t.user_id for t in db.scalars(q.limit(10))]
    check(
        ids,
        "No new verified technicians cover this PIN and appliance category. Check your PIN or reschedule a past visit.",
        409,
    )
    invites(db, b, r, me, ids)
    rebalance(db, b, me)
    notify(db, r.customer_id, f"Sent {len(ids)} additional technician invitation(s).", b)
    return {"count": len(ids)}


@router.post("/bookings/{id}/reschedule")
def reschedule(id: s.ID, p: s.Schedule, db: DB, me: Customer):
    b, r = access(db, me, id, True)
    check(b.status in OPEN + ("confirmed",), "Appointment is locked", 409)
    r.appointment = p.appointment
    state(db, b, me, b.status, "Appointment changed to " + p.appointment.isoformat())
    notify(db, r.customer_id, "Your visit has been rescheduled.", b)
    if b.status == "request_received" and not one(db, Offer, booking_id=b.id):
        category_id = get(db, Appliance, r.appliance_id).category_id
        if get(db, Category, category_id).active:
            ids = [t.user_id for t in db.scalars(candidates(category_id, r.pin).limit(10))]
            invites(db, b, r, me, ids)
            return summary(db, b, me)
    for o in many(db, Offer, booking_id=id):
        if o.status not in ("declined", "closed"):
            notify(db, o.technician_id, "Appointment rescheduled", b)
    return summary(db, b, me)


@router.delete("/requests/{id}")
@router.post("/bookings/{id}/cancel")
def cancel(id: s.ID, p: s.Reason, db: DB, me: Me):
    b, r = access(db, me, id, True)
    check(
        me.role == "admin" or me.role == "customer" and b.status in OPEN + ("confirmed",),
        "Contact support after the technician departs",
    )
    check(b.status not in ("completed", "cancelled", "disputed"), "Booking is locked", 409)
    state(db, b, me, "cancelled", p.reason)
    notify(db, r.customer_id, "Booking cancelled", b)
    for o in many(db, Offer, booking_id=id):
        if o.status not in ("declined", "closed"):
            notify(db, o.technician_id, "Booking cancelled", None)
        o.status = "closed"
    return summary(db, b, me)


def offer(db, b, me, status):
    o = one(db, Offer, booking_id=b.id, technician_id=me.id)
    check(b.status in OPEN and o and o.status == status, "Invitation is no longer open", 409)
    return o


@router.post("/bookings/{id}/accept")
def accept(id: s.ID, db: DB, me: Technician):
    b, r = access(db, me, id, True)
    offer(db, b, me, "assigned").status = "accepted"
    state(db, b, me, "accepted")
    rebalance(db, b, me)
    notify(db, r.customer_id, me.name + " accepted your request. Awaiting a quotation.", b)
    notify(db, me.id, "You accepted this request. Send a quotation to continue.", b)
    return {"ok": True}


@router.post("/bookings/{id}/decline")
def decline(id: s.ID, p: s.Reason, db: DB, me: Technician):
    b, r = access(db, me, id, True)
    o = offer(db, b, me, "assigned")
    o.status = "declined"
    o.reason = p.reason
    audit(db, me, "declined job", b, reason=p.reason)
    rebalance(db, b, me)
    notify(
        db,
        r.customer_id,
        "A technician declined your request."
        + (
            " No invitations remain open. Find more technicians."
            if b.status == "request_received"
            else ""
        ),
        b,
    )
    notify(db, me.id, "You declined the request.")
    return {"ok": True}


@router.post("/bookings/{id}/quotes", status_code=201)
def quote(id: s.ID, p: s.Pricing, db: DB, me: Technician):
    b, r = access(db, me, id, True)
    o = offer(db, b, me, "accepted")
    total = p.inspection + p.labour + p.additional + sum(i.quantity * i.price for i in p.items)
    check(
        0 < total <= 100000000 and (not p.additional or p.explanation.strip()),
        "Check total and explain extra charges",
        422,
    )
    q = add(
        db,
        Quote,
        booking_id=id,
        technician_id=me.id,
        total=total,
        **p.model_dump(exclude={"items"}),
    )
    for i in p.items:
        add(db, Item, quote_id=q.id, **i.model_dump())
    o.status = "quoted"
    state(db, b, me, "quotation_submitted")
    state(db, b, me, "awaiting_customer_approval")
    notify(db, r.customer_id, "New quotation from " + me.name, b)
    notify(db, me.id, "Quotation sent. Waiting for customer approval.", b)
    return data(q)


@router.post("/bookings/{id}/quotes/{qid}/{decision}")
def decide(id: s.ID, qid: s.ID, decision: Literal["approve", "reject"], db: DB, me: Customer):
    b, r = access(db, me, id, True)
    q = get(db, Quote, qid)
    check(
        q.booking_id == id and b.status in OPEN and q.status == "submitted",
        "Quote is no longer available",
        409,
    )
    o = one(db, Offer, booking_id=id, technician_id=q.technician_id)
    if decision == "reject":
        q.status = "rejected"
        o.status = "closed"
        rebalance(db, b, me)
        notify(db, q.technician_id, "Quotation declined", None)
        notify(db, me.id, "You declined the quotation. The booking was not confirmed.", b)
    else:
        check(
            one(db, Tech, user_id=q.technician_id, status="verified")
            and get(db, User, q.technician_id).active,
            "Technician unavailable",
            409,
        )
        for other in many(db, Quote, booking_id=id, status="submitted"):
            other.status = "approved" if other.id == qid else "closed"
        for other in many(db, Offer, booking_id=id):
            if other.id != o.id and other.status not in ("closed", "declined"):
                other.status = "closed"
                notify(db, other.technician_id, "The customer selected another technician")
        o.status = "confirmed"
        b.technician_id = q.technician_id
        state(db, b, me, "confirmed")
        for uid in [me.id, q.technician_id]:
            notify(db, uid, "Booking confirmed", b)
    audit(db, me, "quotation." + decision, q)
    return summary(db, b, me)


@router.post("/bookings/{id}/messages")
def message(id: s.ID, p: s.Reply, db: DB, me: Me):
    b, r = access(db, me, id, True)
    check(b.technician_id and me.id in (r.customer_id, b.technician_id) and b.status != "cancelled")
    notify(
        db, b.technician_id if me.id == r.customer_id else r.customer_id, "New booking message", b
    )
    return data(add(db, Message, booking_id=id, sender_id=me.id, body=p.body))


def active(db, me, b):
    check(b.technician_id == me.id and one(db, Tech, user_id=me.id, status="verified"))
    q = one(db, Quote, booking_id=b.id, technician_id=me.id, status="approved")
    check(q, "Customer approval required", 409)
    return q


@router.post("/bookings/{id}/progress/{step}")
def progress(id: s.ID, step: Literal["on_the_way", "in_progress"], db: DB, me: Technician):
    b, r = access(db, me, id, True)
    active(db, me, b)
    check(
        {"confirmed": "on_the_way", "on_the_way": "in_progress"}.get(b.status) == step,
        "Invalid next step",
        409,
    )
    state(db, b, me, step)
    notify(
        db,
        me.id,
        "Travel update sent to the customer."
        if step == "on_the_way"
        else "Repair started. Customer notified.",
        b,
    )
    notify(
        db, r.customer_id, "Technician on the way" if step == "on_the_way" else "Repair started", b
    )
    return summary(db, b, me)


@router.post("/bookings/{id}/complete", status_code=201)
def complete(id: s.ID, p: s.Completion, db: DB, me: Technician):
    b, r = access(db, me, id, True)
    q = active(db, me, b)
    check(b.status == "in_progress", "Start the approved job first", 409)
    items = {i.id: i for i in many(db, Item, quote_id=q.id)}
    check(
        len(items) == len(p.parts) and set(items) == {a.item_id for a in p.parts},
        "Confirm each approved part",
        422,
    )
    check(
        p.before != p.after and (not p.until or p.until >= now().date()),
        "Check photos and warranty date",
        422,
    )
    rep = add(
        db,
        Repair,
        booking_id=id,
        technician_id=me.id,
        technician_name=me.name,
        diagnosis=p.diagnosis,
        work=p.work,
        finished=now(),
        labour=q.labour,
        additional=q.additional,
    )
    for a in p.parts:
        i = items[a.item_id]
        add(
            db,
            Part,
            repair_id=rep.id,
            name=i.name,
            quantity=i.quantity,
            price=i.price,
            brand=a.brand,
            identifier=a.identifier,
        )
    for stage, f in [("before", p.before), ("after", p.after)]:
        owned(db, me, f, "repair")
        add(db, Photo, repair_id=rep.id, file_id=f, stage=stage)
    add(db, Warranty, repair_id=rep.id, terms=p.warranty, until=p.until)
    add(db, Invoice, booking_id=id, quote_id=q.id, amount=q.total)
    add(db, Payment, booking_id=id, amount=q.total)
    state(db, b, me, "completed")
    notify(db, r.customer_id, "Repair completed. Your passport and invoice are ready.", b)
    notify(db, r.customer_id, "Review your technician when you are ready.", b, push=False)
    notify(db, b.technician_id, "Repair completed. Waiting for customer confirmation.", b)
    return data(rep)


@router.post("/bookings/{id}/confirm")
def confirm(id: s.ID, db: DB, me: Customer):
    b, r = access(db, me, id, True)
    check(b.status == "completed" and not b.customer_confirmed, "Confirmation unavailable", 409)
    b.customer_confirmed = now()
    audit(db, me, "repair confirmed", b)
    notify(db, b.technician_id, "Customer confirmed your work", b)
    notify(db, me.id, "You confirmed the completed repair.", b)
    return summary(db, b, me)


@router.get("/appliances/{id}/passport")
def passport(id: s.ID, db: DB, me: Me):
    a = get(db, Appliance, id)
    check(me.role == "admin" or a.customer_id == me.id)
    jobs = db.scalars(
        select(Booking)
        .join(Request)
        .join(Repair)
        .where(Request.appliance_id == id)
        .order_by(Repair.finished.desc())
    )
    return dict(
        appliance=data(a), repairs=[detail(db, b, get(db, Request, b.request_id), me) for b in jobs]
    )


@router.post("/bookings/{id}/review", status_code=201)
def review(id: s.ID, p: s.Rating, db: DB, me: Customer):
    b, r = access(db, me, id, True)
    check(
        b.status == "completed" and not one(db, Review, booking_id=id),
        "One review per completed booking",
        409,
    )
    owned(db, me, p.evidence_id, "evidence")
    return data(add(db, Review, booking_id=id, technician_id=b.technician_id, **p.model_dump()))


@router.post("/bookings/{id}/report-review")
def report_review(id: s.ID, p: s.Reason, db: DB, me: Technician):
    b, r = access(db, me, id, True)
    rev = one(db, Review, booking_id=id)
    check(rev and not rev.removed, "Review unavailable", 409)
    rev.reported = p.reason
    audit(db, me, "review reported", rev)
    return {"ok": True}


@router.post("/bookings/{id}/complaints", status_code=201)
def complain(id: s.ID, p: s.Feedback, db: DB, me: Customer):
    b, r = access(db, me, id, True)
    check(b.status != "disputed", "An investigation is already open", 409)
    owned(db, me, p.evidence_id, "evidence")
    c = add(db, Complaint, booking_id=id, user_id=me.id, **p.model_dump())
    add(db, Dispute, complaint_id=c.id, prior_status=b.status)
    state(db, b, me, "disputed")
    for uid in [me.id, b.technician_id]:
        notify(db, uid, "Complaint opened", b)
    return data(c)


@router.post("/admin/complaints/{cid}/resolve")
def resolve(cid: s.ID, p: s.Reason, db: DB, me: Admin):
    c = get(db, Complaint, cid, True)
    b = get(db, Booking, c.booking_id, True)
    d = one(db, Dispute, complaint_id=cid)
    check(not d.resolved_at and b.status == "disputed", "Complaint already resolved", 409)
    c.resolution = p.reason
    d.resolved_by = me.id
    d.resolved_at = now()
    state(db, b, me, d.prior_status, "Dispute resolved")
    audit(db, me, "complaint resolved", c, resolution=p.reason)
    for uid in [c.user_id, b.technician_id]:
        notify(db, uid, "Complaint resolved. See booking for details.", b)
    return data(c)
