import asyncio
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import delete, func, select
from starlette.concurrency import run_in_threadpool

from app.api.auth import Admin, Me, current
from app.core.db import DB, Factory, add, audit, check, data, get, one
from app.core.settings import cfg
from app.models import Contact, Notice, PushDevice, User
from app.schemas import ID, Reply, Subscription
from app.services.events import listen
from app.services.notifications import admins, notify
from app.services.push import public_key, valid_device

router = APIRouter()
Credentials = Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]


def identify(credentials):
    with Factory.begin() as db:
        return current(db, credentials).id


def snapshot(credentials):
    with Factory.begin() as db:
        owner = current(db, credentials)
        q = select(Notice).where(Notice.user_id == owner.id)
        latest = db.scalar(q.order_by(Notice.created_at.desc(), Notice.id.desc()).limit(1))
        unread = db.scalar(
            select(func.count(Notice.id)).where(Notice.user_id == owner.id, ~Notice.seen)
        )
        return dict(
            latest=data(latest),
            unread=unread,
            cursor=f"{latest.id if latest else 'empty'}-{unread}",
        )


@router.get("/notifications/live")
async def live(credentials: Credentials, after: str = Query("", max_length=60)):
    # Register before the first snapshot so a commit between reads is never lost.
    # No SQL connection is held while sleeping. Re-authenticate at delivery.
    uid = await run_in_threadpool(identify, credentials)
    with listen(uid) as signal:
        state = await run_in_threadpool(snapshot, credentials)
        if state["cursor"] == after:
            try:
                await asyncio.wait_for(signal.wait(), timeout=15)
            except TimeoutError:
                pass
            state = await run_in_threadpool(snapshot, credentials)
        return state


@router.get("/notifications/device")
def device_status(db: DB, me: Me):
    return {
        "public_key": public_key(),
        "enabled": bool(one(db, PushDevice, session_id=db.info["session_id"], user_id=me.id)),
    }


@router.put("/notifications/device")
def subscribe(p: Subscription, db: DB, me: Me):
    check(cfg.vapid_private_key, "Browser notifications are not configured", 503)
    check(valid_device(p), "Unsupported browser subscription", 422)
    sid = db.info["session_id"]
    db.execute(
        delete(PushDevice).where(
            PushDevice.user_id == me.id,
            (PushDevice.endpoint == p.endpoint) | (PushDevice.session_id == sid),
        )
    )
    add(db, PushDevice, user_id=me.id, session_id=sid, **p.model_dump())
    return {"enabled": True}


@router.delete("/notifications/device")
def unsubscribe(db: DB, me: Me):
    db.execute(
        delete(PushDevice).where(
            PushDevice.session_id == db.info["session_id"], PushDevice.user_id == me.id
        )
    )
    return {"enabled": False}


@router.get("/support")
def support(db: DB, me: Me):
    return {
        "staffed": bool(one(db, User, role="admin", active=True)),
        "setup": bool(cfg.first_admin_token and not one(db, User, role="admin")),
        "messages": [
            data(c)
            for c in db.scalars(
                select(Contact)
                .where(Contact.user_id == me.id)
                .order_by(Contact.created_at.desc())
                .limit(50)
            )
        ],
    }


@router.post("/support", status_code=201)
def ask(p: Reply, db: DB, me: Me):
    check(me.role != "admin")
    c = add(db, Contact, user_id=me.id, email=me.email, name=me.name, body=p.body)
    admins(db, "New support request from a " + me.role, "/desk/contact")
    notify(
        db,
        me.id,
        "Your support request has been saved. Replies will appear in Contact support.",
        target="/desk/support",
    )
    return {"id": c.id}


@router.post("/admin/contact/{id}/reply")
def answer(id: ID, p: Reply, db: DB, me: Admin):
    c = get(db, Contact, id, True)
    check(c.user_id, "Use the contact email for a public enquiry", 409)
    check(not c.reply, "A reply has already been recorded", 409)
    c.reply = p.body
    audit(db, me, "support reply", c)
    notify(db, c.user_id, "Support replied to your request.", target="/desk/support")
    return {"ok": True}
