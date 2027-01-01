import httpx
from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.api.auth import Admin, Customer, Me
from app.core.db import DB, add, audit, check, data, get, many, one
from app.core.settings import cfg
from app.models import Booking, Commission, Payment, Payout, Refund, now
from app.schemas import ID, Reference
from app.services.jobs import access, mine
from app.services.notifications import notify

router = APIRouter()


def gateway(method, path, **kwargs):
    check(cfg.razorpay_key and cfg.razorpay_secret, "Online payments are not configured", 503)
    try:
        response = httpx.request(
            method,
            "https://api.razorpay.com/v1/" + path,
            auth=(cfg.razorpay_key, cfg.razorpay_secret),
            timeout=12,
            **kwargs,
        )
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError):
        raise HTTPException(
            502, "Payment provider unavailable. Check the provider dashboard before retrying."
        )


@router.post("/bookings/{id}/checkout")
def checkout(id: ID, me: Customer, db: DB):
    b, r = access(db, me, id, True)
    p = one(db, Payment, booking_id=id)
    check(b.status == "completed" and p and not p.paid_at, "Payment unavailable", 409)
    if not p.reference:
        link = gateway(
            "POST",
            "payment_links",
            json={
                "amount": p.amount,
                "currency": "INR",
                "reference_id": p.id,
                "accept_partial": False,
                "description": "FixSure " + b.id,
            },
        )
        check(
            link.get("short_url", "").startswith("https://") and link.get("id"),
            "Invalid checkout link",
            502,
        )
        p.reference, p.checkout, p.status = link["id"], link["short_url"], "pending"
        audit(db, me, "checkout created", p)
    return {"url": p.checkout}


@router.post("/bookings/{id}/sync-payment")
def sync(id: ID, me: Me, db: DB):
    b, r = access(db, me, id, True)
    check(me.role in ("customer", "admin"))
    p = one(db, Payment, booking_id=id)
    check(p and p.reference, "No checkout yet", 409)
    before = (p.status, p.refunded)
    link = gateway("GET", "payment_links/" + p.reference)
    check(
        link.get("id") == p.reference
        and link.get("reference_id") == p.id
        and link.get("currency") == "INR"
        and link.get("amount") == p.amount,
        "Payment mismatch",
        502,
    )
    if not p.transaction:
        if link.get("status") in ["expired", "cancelled"]:
            audit(db, me, "checkout expired", p, reference=p.reference)
            p.reference, p.checkout, p.status = None, "", "due"
            return data(p, "checkout")
        if link.get("status") != "paid":
            return data(p, "checkout")
        rows = link.get("payments") or []
        check(
            len(rows) == 1 and rows[0].get("payment_id") and rows[0].get("amount") == p.amount,
            "Capture not verified",
            502,
        )
        p.transaction = rows[0]["payment_id"]
    txn = gateway("GET", "payments/" + p.transaction)
    check(
        txn.get("id") == p.transaction
        and txn.get("currency") == "INR"
        and txn.get("amount") == p.amount
        and txn.get("status") in ("captured", "refunded"),
        "Capture not verified",
        502,
    )
    if not p.paid_at:
        p.paid_at = now()
    p.refunded = txn["amount_refunded"]
    p.status = (
        "refunded" if p.refunded == p.amount else "partially_refunded" if p.refunded else "paid"
    )
    if p.refunded:
        for refund in gateway("GET", "payments/" + p.transaction + "/refunds?count=100")["items"]:
            record = one(db, Refund, reference=refund["id"]) or add(
                db, Refund, payment_id=p.id, reference=refund["id"], amount=refund["amount"]
            )
            record.status = refund["status"]
    fee = one(db, Commission, payment_id=p.id) or add(
        db, Commission, payment_id=p.id, bps=cfg.commission_bps
    )
    fee.amount = (p.amount - p.refunded) * fee.bps // 10000
    if before != (p.status, p.refunded):
        audit(db, me, "payment." + p.status, p, refunded=p.refunded)
        for uid in [b.technician_id, r.customer_id]:
            notify(db, uid, "Payment update · " + p.status.replace("_", " "), b)
    return data(p, "checkout")


@router.post("/admin/payouts/{id}")
def payout(id: ID, p: Reference, db: DB, me: Admin):
    pay = get(db, Payment, id, True)
    b = get(db, Booking, pay.booking_id)
    fee = one(db, Commission, payment_id=id)
    check(
        b.status == "completed"
        and fee
        and pay.amount > pay.refunded
        and not one(db, Payout, payment_id=id),
        "Payout not available",
        409,
    )
    result = add(
        db,
        Payout,
        payment_id=id,
        technician_id=b.technician_id,
        amount=pay.amount - pay.refunded - fee.amount,
        reference=p.reference,
    )
    audit(db, me, "external payout recorded", result)
    notify(db, b.technician_id, "Payout recorded", b)
    return data(result)


@router.get("/payments")
def transactions(
    db: DB, me: Me, offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100)
):
    ids = mine(db, me).with_only_columns(Booking.id, maintain_column_froms=True)
    rows = db.scalars(
        select(Payment)
        .where(Payment.booking_id.in_(ids))
        .order_by(Payment.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    return [
        dict(
            **data(p, "checkout"),
            commission=data(one(db, Commission, payment_id=p.id))
            if me.role != "customer"
            else None,
            payout=data(one(db, Payout, payment_id=p.id)) if me.role != "customer" else None,
            refunds=[data(f) for f in many(db, Refund, payment_id=p.id)],
        )
        for p in rows
    ]
