from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str
    jwt_secret: str = Field(min_length=32)
    first_admin_token: str = ""
    vapid_private_key: str = ""
    environment: str = "development"
    frontend_url: str = "http://localhost:3000"
    file_root: str = "private"
    postgres_files: bool = False
    s3_bucket: str = ""
    s3_endpoint: str = ""
    s3_region: str = "ap-south-1"
    smtp_host: str = ""
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_port: int = 587
    twilio_sid: str = ""
    twilio_token: str = ""
    twilio_from: str = ""
    ai_base: str = ""
    ai_key: str = ""
    ai_model: str = ""
    speech_model: str = ""
    razorpay_key: str = ""
    razorpay_secret: str = ""
    commission_bps: int = Field(default=1000, ge=0, le=10000)

    @field_validator("database_url")
    @classmethod
    def postgres_driver(cls, url: str) -> str:
        # Render provides a standard PostgreSQL URL. Use psycopg 3 explicitly.
        if url.startswith(("postgres://", "postgresql://")):
            return "postgresql+psycopg://" + url.split("://", 1)[1]
        return url

    @property
    def production(self):
        return self.environment != "development"


cfg = Settings()
if cfg.production and (
    not cfg.frontend_url.startswith("https://")
    or not (cfg.s3_bucket or cfg.postgres_files)
    or not cfg.database_url.startswith("postgresql+psycopg://")
):
    raise RuntimeError("Production requires HTTPS, PostgreSQL and durable private file storage")
