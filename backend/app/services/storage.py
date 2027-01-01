from functools import lru_cache
from io import BytesIO
from pathlib import Path
from typing import Literal

import boto3
from fastapi import APIRouter, HTTPException, Response, UploadFile
from PIL import Image, ImageOps
from sqlalchemy.orm import object_session

from app.api.auth import Me
from app.core.db import DB, add, audit, check, get, one
from app.core.settings import cfg
from app.models import Booking, File, FilePayload, Media, Photo, Repair, Request, Tech
from app.schemas import ID

router = APIRouter()


@lru_cache
def client():
    return boto3.client("s3", endpoint_url=cfg.s3_endpoint or None, region_name=cfg.s3_region)


def save(db, uid, raw, mime, purpose):
    f = add(db, File, owner_id=uid, mime=mime, purpose=purpose, size=len(raw))
    if cfg.postgres_files:
        add(db, FilePayload, id=f.id, payload=raw)
    elif cfg.s3_bucket:
        client().put_object(Bucket=cfg.s3_bucket, Key=f.id, Body=raw, ContentType=mime)
    else:
        root = Path(cfg.file_root)
        root.mkdir(parents=True, exist_ok=True)
        (root / f.id).write_bytes(raw)
    return f.id


def read(f):
    # Preserve access to existing records if a deployment later switches to S3.
    db = object_session(f)
    content = db.get(FilePayload, f.id) if db is not None else None
    if content is not None:
        return content.payload
    if cfg.s3_bucket:
        return client().get_object(Bucket=cfg.s3_bucket, Key=f.id)["Body"].read()
    check(not cfg.production, "Stored file unavailable", 404)
    return (Path(cfg.file_root) / f.id).read_bytes()


def owned(db, me, id, purpose):
    if id:
        f = get(db, File, id)
        check(f.owner_id == me.id and f.purpose == purpose, "Invalid file selection")
        return f


def image_bytes(raw):
    try:
        im = Image.open(BytesIO(raw), formats=["PNG", "WEBP", "JPEG"])
        check(im.width * im.height <= 16000000, "Photo resolution too large", 413)
        im.load()
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((2200, 2200))
        buf = BytesIO()
        im.save(buf, format="JPEG", quality=91)
        return buf.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(415, "Use a valid JPEG, PNG or WebP photo")


@router.post("/files/{purpose}", status_code=201)
def upload(
    purpose: Literal["document", "profile", "request", "appliance", "repair", "evidence"],
    file: UploadFile,
    db: DB,
    me: Me,
):
    raw = file.file.read(4000001)
    check(0 < len(raw) <= 4000000, "Upload a file up to 4 MB", 413)
    if purpose == "document" and raw.startswith(b"%PDF-") and b"%%EOF" in raw[-1024:]:
        mime = "application/pdf"
    elif (
        purpose == "request"
        and file.content_type == "video/mp4"
        and raw[4:8] == b"ftyp"
        and b"moov" in raw
        and b"mdat" in raw
    ):
        mime = "video/mp4"
    else:
        raw, mime = image_bytes(raw), "image/jpeg"
    return {"id": save(db, me.id, raw, mime, purpose), "mime": mime}


@router.get("/files/{id}")
def download(id: ID, me: Me, db: DB):
    from app.services.jobs import access

    f = get(db, File, id)
    ok = f.owner_id == me.id or me.role == "admin"
    if not ok and f.purpose == "profile":
        ok = one(db, Tech, photo_id=id, status="verified")
    if not ok and f.purpose == "request":
        m = one(db, Media, file_id=id)
        if m:
            b = one(db, Booking, request_id=m.request_id)
            access(db, me, b.id)
            ok = True
    if not ok and f.purpose == "repair":
        photo = one(db, Photo, file_id=id)
        if photo:
            repair = get(db, Repair, photo.repair_id)
            req = get(db, Request, get(db, Booking, repair.booking_id).request_id)
            ok = req.customer_id == me.id
    check(ok)
    if me.role == "admin":
        audit(db, me, "file accessed", f)
    return Response(
        read(f),
        media_type=f.mime,
        headers={
            "Content-Disposition": "attachment",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
        },
    )
