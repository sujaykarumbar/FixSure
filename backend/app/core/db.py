from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.settings import cfg
from app.models import Audit

engine = create_engine(cfg.database_url, pool_pre_ping=True)
Factory = sessionmaker(engine, expire_on_commit=False)


def session():
    with Factory() as db:
        with db.begin():
            yield db


DB = Annotated[Session, Depends(session, scope="function")]


def check(ok, message="Access denied", code=403):
    if not ok:
        raise HTTPException(code, message)


def get(db, model, id, lock=False):
    obj = db.get(model, id, with_for_update=lock)
    check(obj, "Record not found", 404)
    return obj


def add(db, klass, **values):
    obj = klass(**values)
    db.add(obj)
    db.flush()
    return obj


def data(obj, *omit):
    if obj is None:
        return None
    return {c.name: getattr(obj, c.name) for c in obj.__table__.columns if c.name not in omit}


def many(db, model, **kw):
    return db.scalars(select(model).filter_by(**kw).order_by(model.created_at)).all()


def one(db, model, **kw):
    return db.scalar(select(model).filter_by(**kw))


def change(obj, values):
    for k, v in values.items():
        setattr(obj, k, v)
    return obj


def audit(db, user, action, target, **details):
    add(
        db,
        Audit,
        actor_id=user.id if user else None,
        action=action,
        record=target.id,
        details=details,
    )
