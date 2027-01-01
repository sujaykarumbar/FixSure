from fastapi import APIRouter, Query
from sqlalchemy import delete, func, select

from app.api.auth import Customer, Me, Technician, profile
from app.core.db import DB, add, audit, change, check, data, get, one
from app.models import (
    Appliance,
    Area,
    Booking,
    Category,
    Contact,
    Document,
    Repair,
    Request,
    Review,
    Specialty,
    Tech,
    User,
)
from app.schemas import ID, Application, ContactInput, Device
from app.services.notifications import admins, notify
from app.services.storage import owned

router = APIRouter()


@router.post("/contact", status_code=201)
def contact(p: ContactInput, db: DB):
    contact = add(db, Contact, **p.model_dump())
    admins(db, "New public support enquiry.", "/desk/contact")
    return {"id": contact.id}


@router.get("/categories")
def categories(db: DB):
    return [
        data(c)
        for c in db.scalars(
            select(Category).filter_by(active=True).order_by(Category.position, Category.name)
        )
    ]


@router.put("/technicians/application")
def application(p: Application, db: DB, me: Technician):
    t = db.scalar(select(Tech).filter_by(user_id=me.id).with_for_update())
    check(t.status != "suspended")
    check(t.status != "verified", "Contact support to change verified details", 409)
    owned(db, me, p.photo_id, "profile")
    for id in p.documents:
        owned(db, me, id, "document")
    for id in p.categories:
        check(get(db, Category, id).active, "Service unavailable", 409)
    for model, key, ids in [
        (Document, "file_id", p.documents),
        (Area, "pin", p.pins),
        (Specialty, "category_id", p.categories),
    ]:
        db.execute(delete(model).where(model.user_id == me.id))
        for id in set(ids):
            add(db, model, user_id=me.id, **{key: id})
    change(t, p.model_dump(exclude={"documents", "pins", "categories"}))
    t.status = "pending"
    t.reason = ""
    audit(db, me, "application submitted", t)
    admins(db, "New technician application ready to review.", "/desk/users")
    notify(
        db,
        me.id,
        "Application submitted. An administrator must review your documents.",
        target="/desk/application",
    )
    return profile(db, me)


def candidates(category=None, pin=None):
    query = (
        select(Tech)
        .join(User, User.id == Tech.user_id)
        .where(Tech.status == "verified", User.active)
    )
    if category:
        query = query.join(Specialty, Specialty.user_id == Tech.user_id).where(
            Specialty.category_id == category
        )
    if pin:
        query = query.join(Area, Area.user_id == Tech.user_id).where(Area.pin == pin)
    return query.order_by(Tech.created_at)


def card(db, t):
    id = t.user_id
    reviews = select(Review).filter_by(technician_id=id, removed="")
    return dict(
        id=id,
        name=get(db, User, id).name,
        status=t.status,
        photo_id=t.photo_id,
        skills=t.skills,
        business=t.business,
        experience=t.experience,
        pins=db.scalars(select(Area.pin).filter_by(user_id=id)).all(),
        categories=db.scalars(
            select(Category.name).join(Specialty).where(Specialty.user_id == id)
        ).all(),
        completed=db.scalar(select(func.count()).select_from(Repair).filter_by(technician_id=id)),
        rating=db.scalar(select(func.avg(Review.rating)).filter_by(technician_id=id, removed="")),
        reviews=[
            dict(rating=r.rating, body=r.body)
            for r in db.scalars(reviews.order_by(Review.created_at.desc()).limit(10))
        ],
    )


@router.get("/technicians")
def discover(
    db: DB,
    me: Me,
    category: ID | None = None,
    pin: str = "",
    offset: int = Query(0, ge=0),
    limit: int = Query(24, ge=1, le=60),
):
    return [card(db, t) for t in db.scalars(candidates(category, pin).offset(offset).limit(limit))]


@router.get("/appliances")
def devices(db: DB, me: Customer, archived: bool = False):
    return [
        data(a)
        for a in db.scalars(
            select(Appliance)
            .filter_by(customer_id=me.id, archived=archived)
            .order_by(Appliance.created_at.desc())
        )
    ]


def appliance(db, id, me):
    a = get(db, Appliance, id, True)
    check(a.customer_id == me.id and not a.archived)
    return a


def validate(db, p, me):
    check(get(db, Category, p.category_id).active, "Service disabled", 409)
    check(
        not p.purchased or not p.warranty or p.warranty >= p.purchased, "Check warranty dates", 422
    )
    owned(db, me, p.photo_id, "appliance")


@router.post("/appliances", status_code=201)
def create(p: Device, db: DB, me: Customer):
    validate(db, p, me)
    a = add(db, Appliance, customer_id=me.id, **p.model_dump())
    audit(db, me, "appliance registered", a)
    return data(a)


@router.put("/appliances/{id}")
def edit(id: ID, p: Device, db: DB, me: Customer):
    a = appliance(db, id, me)
    validate(db, p, me)
    check(
        a.category_id == p.category_id or not one(db, Request, appliance_id=id),
        "Cannot change a serviced appliance category",
        409,
    )
    audit(db, me, "appliance updated", a)
    return data(change(a, p.model_dump()))


@router.delete("/appliances/{id}")
def archive(id: ID, db: DB, me: Customer):
    a = appliance(db, id, me)
    check(
        not db.scalar(
            select(Booking)
            .join(Request)
            .where(Request.appliance_id == id, Booking.status.not_in(["completed", "cancelled"]))
        ),
        "This appliance has an open booking",
        409,
    )
    a.archived = True
    audit(db, me, "appliance archived", a)
    return {"ok": True}
