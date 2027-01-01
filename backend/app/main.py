import time
from collections import defaultdict, deque

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from app.ai import provider
from app.api import alerts, auth, catalog, finance, jobs, management
from app.api.auth import digest
from app.core.db import DB, Factory
from app.core.settings import cfg
from app.models import Audit
from app.services import reports, storage
from app.services.push import lifespan

app = FastAPI(lifespan=lifespan, title="FixSure", version="1.0", docs_url="/docs", redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[cfg.frontend_url],
    allow_credentials=True,
    allow_headers=["Content-Type", "Authorization", "X-FixSure-Session"],
    allow_methods=["GET", "PUT", "POST", "DELETE"],
)
buckets = defaultdict(deque)


def flag(key):
    with Factory.begin() as db:
        db.add(
            Audit(
                action="flag.velocity",
                record=digest(key),
                details={"reason": "Repeated requests beyond the one-minute limit"},
            )
        )


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.method not in ("GET", "OPTIONS", "HEAD") and request.headers.get("origin") not in [
        None,
        cfg.frontend_url,
    ]:
        return JSONResponse({"detail": "Origin not allowed"}, 403)
    size = request.headers.get("content-length")
    if size and (not size.isdigit() or int(size) > 4200000):
        return JSONResponse({"detail": "File too large"}, 413)
    route = request.url.path.split("/")
    group = route[2] if len(route) > 2 else ""
    cap = {"support": 12, "ai": 10, "auth": 45, "contact": 6, "files": 120}.get(group, 450)
    key = (request.client.host if request.client else "unknown") + "|" + group
    ts = time.monotonic()
    if len(buckets) > 5000:
        for k in list(buckets):
            if not buckets[k] or ts - buckets[k][-1] > 60:
                del buckets[k]
    window = buckets[key]
    while window and window[0] < ts - 60:
        window.popleft()
    if len(window) >= cap:
        if len(window) == cap:
            window.append(ts)
            await run_in_threadpool(flag, key)
        return JSONResponse({"detail": "Too many requests. Try again in a minute."}, 429)
    window.append(ts)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(IntegrityError)
async def conflict(request, exc):
    return JSONResponse({"detail": "Duplicate or invalid record"}, 409)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    err = exc.errors()[0]
    return JSONResponse(
        {"detail": ".".join(str(i) for i in err["loc"][1:]) + " — " + err["msg"]}, 422
    )


@app.exception_handler(Exception)
async def failure(request, exc):
    return JSONResponse({"detail": "Unable to complete this operation"}, 500)


@app.get("/api/health")
def health(db: DB):
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "ai": bool(cfg.ai_model and cfg.ai_key and cfg.ai_base),
        "browser_push": bool(cfg.vapid_private_key),
        "voice": bool(cfg.speech_model and cfg.ai_key and cfg.ai_base),
        "payments": bool(cfg.razorpay_key and cfg.razorpay_secret),
        "email": bool(cfg.smtp_host and cfg.smtp_from),
    }


for module in [alerts, auth, catalog, storage, jobs, finance, management, reports, provider]:
    app.include_router(module.router, prefix="/api", tags=[module.__name__.split(".")[-1]])
