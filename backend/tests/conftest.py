import os
import secrets

import pytest
from sqlalchemy.engine import make_url

db_url = os.environ.get("TEST_DATABASE_URL", "")
if not db_url or not make_url(db_url).database.endswith("_test"):
    raise RuntimeError("Use a dedicated TEST_DATABASE_URL ending in _test")
os.environ.update(
    DATABASE_URL=db_url,
    JWT_SECRET=secrets.token_urlsafe(40),
    ENVIRONMENT="development",
    SMTP_HOST="",
    S3_BUCKET="",
    POSTGRES_FILES="false",
    AI_KEY="",
    RAZORPAY_SECRET="",
    TWILIO_TOKEN="",
)
from app.api.auth import hasher
from app.bootstrap import seed
from app.core.db import Factory, add, engine
from app.core.settings import cfg
from app.main import buckets
from app.models import Base, User


@pytest.fixture(autouse=True)
def fresh(tmp_path):
    cfg.file_root = str(tmp_path)
    buckets.clear()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Factory.begin() as db:
        seed(db)
        add(
            db,
            User,
            role="admin",
            name="Admin",
            email="admin@example.com",
            password_hash=hasher.hash("test-password-only"),
        )
