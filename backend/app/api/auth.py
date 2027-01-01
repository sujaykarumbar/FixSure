import hashlib
import secrets
from datetime import timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter, Depends, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, update

from app.core.db import DB, add, audit, change, check, data, one
from app.core.settings import cfg
from app.models import Area, Challenge, Document, Profile, SessionToken, Specialty, Tech, User, now
from app.schemas import Email, Login, ProfileInput, Register, Reset, Token
from app.services.notifications import mail

router = APIRouter()
hasher = PasswordHasher()
dummy = hasher.hash(secrets.token_urlsafe())


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def issue(db, user, response, s=None):
    raw = secrets.token_urlsafe(48)
    if not s:
        s = add(
            db,
            SessionToken,
            user_id=user.id,
            expires=now() + timedelta(days=14),
            digest=digest(raw),
        )
    else:
        s.digest = digest(raw)
    token = jwt.encode(
        {
            "sub": user.id,
            "sid": s.id,
            "exp": now() + timedelta(minutes=10),
            "iss": "fixsure",
            "iat": now(),
        },
        cfg.jwt_secret,
        algorithm="HS256",
    )
    response.set_cookie(
        "fs_refresh",
        raw,
        httponly=True,
        secure=cfg.production,
        samesite="strict",
        path="/api/auth",
        max_age=1209600,
    )
    return {"access_token": token, "role": user.role}


def current(db: DB, credentials: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]):
    try:
        t = jwt.decode(
            credentials.credentials,
            cfg.jwt_secret,
            algorithms=["HS256"],
            issuer="fixsure",
            options={"require": ["sub", "sid", "exp", "iat"]},
        )
    except jwt.InvalidTokenError:
        check(False, "Sign in again", 401)
    s = db.get(SessionToken, t["sid"])
    check(s and s.user_id == t["sub"] and not s.revoked and s.expires > now(), "Session ended", 401)
    user = db.get(User, s.user_id)
    check(user.active, "Account suspended")
    return user


Me = Annotated[User, Depends(current)]


def role(name):
    def authorize(me: Me):
        check(me.role == name)
        return me

    return authorize


Admin = Annotated[User, Depends(role("admin"))]
Customer = Annotated[User, Depends(role("customer"))]
Technician = Annotated[User, Depends(role("technician"))]


def challenge(db, user, purpose):
    token = secrets.token_urlsafe(36)
    add(
        db,
        Challenge,
        digest=digest(token),
        purpose=purpose,
        user_id=user.id,
        expires=now() + timedelta(minutes=30),
    )
    action = "Verify your email" if purpose == "verify" else "Reset your password"
    return mail(
        user.email,
        action + " • FixSure",
        f"{action} within 30 minutes.\n{cfg.frontend_url}/{purpose}#token={token}",
    )


def consume(db, token, purpose):
    c = db.scalar(
        select(Challenge).filter_by(digest=digest(token), purpose=purpose).with_for_update()
    )
    check(c and not c.used and c.expires > now(), "Invalid or expired link", 400)
    db.execute(
        update(Challenge)
        .where(Challenge.user_id == c.user_id, Challenge.purpose == purpose)
        .values(used=True)
    )
    return db.get(User, c.user_id)


def revoke(db, id):
    db.execute(update(SessionToken).where(SessionToken.user_id == id).values(revoked=True))


@router.post("/auth/register", status_code=201)
def register(p: Register, db: DB, response: Response):
    check(not one(db, User, email=p.email.lower()), "This email is already registered", 409)
    u = add(
        db,
        User,
        name=p.name,
        phone=p.phone,
        email=p.email.lower(),
        role=p.role,
        password_hash=hasher.hash(p.password),
    )
    add(db, Tech if u.role == "technician" else Profile, user_id=u.id)
    audit(db, u, "registered", u)
    return {**issue(db, u, response), "email_state": challenge(db, u, "verify")}


@router.post("/auth/login")
def login(p: Login, db: DB, response: Response):
    user = one(db, User, email=p.email.lower())
    try:
        hasher.verify(user.password_hash if user else dummy, p.password)
    except VerificationError:
        check(False, "Incorrect email or password", 401)
    check(user and user.active, "Account unavailable")
    audit(db, user, "login", user)
    return issue(db, user, response)


def cookie(db, request):
    return db.scalar(
        select(SessionToken)
        .filter_by(digest=digest(request.cookies.get("fs_refresh", "")))
        .with_for_update()
    )


@router.post("/auth/refresh")
def refresh(request: Request, response: Response, db: DB):
    s = cookie(db, request)
    check(s and not s.revoked and s.expires > now(), "Sign in to continue", 401)
    u = db.get(User, s.user_id)
    check(u.active, "Account suspended", 401)
    return issue(db, u, response, s)


@router.post("/auth/logout")
def logout(request: Request, response: Response, db: DB):
    s = cookie(db, request)
    if s:
        s.revoked = True
    response.delete_cookie("fs_refresh", path="/api/auth")
    return {"ok": True}


@router.post("/auth/forgot")
def forgot(p: Email, db: DB):
    check(cfg.smtp_host and cfg.smtp_from, "Password reset email is not configured", 503)
    u = one(db, User, email=p.email.lower())
    if u and u.active:
        challenge(db, u, "reset")
    return {"message": "If this account exists, check your email for a reset link."}


@router.post("/auth/reset")
def reset(p: Reset, db: DB):
    u = consume(db, p.token, "reset")
    u.password_hash = hasher.hash(p.password)
    revoke(db, u.id)
    audit(db, u, "reset password", u)
    return {"ok": True}


@router.post("/auth/verify")
def verify(p: Token, db: DB):
    consume(db, p.token, "verify").verified = True
    return {"ok": True}


@router.post("/auth/resend")
def resend(me: Me, db: DB):
    check(challenge(db, me, "verify") == "accepted", "Email delivery unavailable", 503)
    return {"message": "Check your inbox."}


def profile(db, user):
    details = data(one(db, Tech if user.role == "technician" else Profile, user_id=user.id)) or {}
    if user.role == "technician":
        for k, m, col in [
            ("pins", Area, Area.pin),
            ("categories", Specialty, Specialty.category_id),
            ("documents", Document, Document.file_id),
        ]:
            details[k] = db.scalars(select(col).where(m.user_id == user.id)).all()
    return {**data(user, "password_hash"), "profile": details}


@router.get("/me")
def me_info(me: Me, db: DB):
    return profile(db, me)


@router.put("/me")
def edit(p: ProfileInput, me: Me, db: DB):
    if me.role == "technician" and (me.name != p.name or me.phone != p.phone):
        tech = one(db, Tech, user_id=me.id)
        check(tech.status != "suspended")
        tech.status = "pending"
        tech.reason = "Contact information changed"
    change(me, dict(name=p.name, phone=p.phone))
    if me.role == "customer":
        change(one(db, Profile, user_id=me.id), dict(address=p.address, pin=p.pin))
    audit(db, me, "profile updated", me)
    return profile(db, me)
