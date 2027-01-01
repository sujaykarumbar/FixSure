"""Persistence model. Monetary values are integer paise, appointments are UTC."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy import Boolean as B
from sqlalchemy import Column as C
from sqlalchemy import Integer as I
from sqlalchemy import String as S
from sqlalchemy.orm import DeclarativeBase


def now():
    return datetime.now(timezone.utc)


def uid():
    return str(uuid4())


def fk(table, unique=False, nullable=False):
    return C(
        Uuid(as_uuid=False), ForeignKey(table + ".id"), index=True, nullable=nullable, unique=unique
    )


def string(default=""):
    return C(S, nullable=False, default=default)


def number(default=0):
    return C(I, nullable=False, default=default)


def flag(default=False):
    return C(B, nullable=False, default=default)


def stamp():
    return C(DateTime(timezone=True))


class Base(DeclarativeBase):
    id = C(Uuid(as_uuid=False), primary_key=True, default=uid)
    created_at = C(DateTime(timezone=True), default=now, nullable=False, index=True)
    updated_at = C(DateTime(timezone=True), default=now, onupdate=now, nullable=False)


class User(Base):
    __tablename__ = "users"
    email = C(S, unique=True, nullable=False)
    name = string()
    phone = string()
    password_hash = string()
    role = string()
    active = flag(True)
    verified = flag()
    __table_args__ = (CheckConstraint("role in ('customer','technician','admin')"),)


class SessionToken(Base):
    __tablename__ = "sessions"
    user_id = fk("users")
    digest = C(S, unique=True, nullable=False)
    expires = stamp()
    revoked = flag()


class Challenge(Base):
    __tablename__ = "challenges"
    user_id = fk("users")
    digest = C(S, unique=True)
    purpose = string()
    expires = stamp()
    used = flag()


class Profile(Base):
    __tablename__ = "customer_profiles"
    user_id = fk("users", True)
    address = string()
    pin = string()


class Tech(Base):
    __tablename__ = "technician_profiles"
    user_id = fk("users", True)
    address = string()
    skills = string()
    experience = number()
    business = string()
    photo_id = fk("files", nullable=True)
    status = string("pending")
    reason = string()


class Area(Base):
    __tablename__ = "technician_areas"
    user_id = fk("users")
    pin = C(S, index=True, nullable=False)
    __table_args__ = (UniqueConstraint("user_id", "pin"),)


class Specialty(Base):
    __tablename__ = "technician_categories"
    user_id = fk("users")
    category_id = fk("service_categories")
    __table_args__ = (UniqueConstraint("user_id", "category_id"),)


class File(Base):
    __tablename__ = "files"
    owner_id = fk("users")
    mime = string()
    purpose = string()
    size = number()


class FilePayload(Base):
    """Private bytes fetched separately so metadata responses never include payloads."""

    __tablename__ = "file_payloads"
    id = C(Uuid(as_uuid=False), ForeignKey("files.id", ondelete="CASCADE"), primary_key=True)
    payload = C(LargeBinary, nullable=False)


class Document(Base):
    __tablename__ = "technician_documents"
    user_id = fk("users")
    file_id = fk("files", True)


class Category(Base):
    __tablename__ = "service_categories"
    name = C(S, unique=True, nullable=False)
    description = string()
    active = flag(True)
    position = number(99)


class Appliance(Base):
    __tablename__ = "appliances"
    customer_id = fk("users")
    category_id = fk("service_categories")
    brand = string()
    model = string()
    serial = string()
    purchased = C(Date)
    warranty = C(Date)
    photo_id = fk("files", nullable=True)
    archived = flag()


class Request(Base):
    __tablename__ = "service_requests"
    appliance_id = fk("appliances")
    customer_id = fk("users")
    problem = string()
    address = string()
    pin = string()
    appointment = stamp()
    urgency = string()
    snapshot = C(JSON, nullable=False)
    __table_args__ = (Index("requests_area_time", "pin", "appointment"),)


class Booking(Base):
    __tablename__ = "bookings"
    request_id = fk("service_requests", True)
    technician_id = fk("users", nullable=True)
    status = C(S, nullable=False, index=True)
    customer_confirmed = stamp()


class Media(Base):
    __tablename__ = "request_media"
    request_id = fk("service_requests")
    file_id = fk("files", True)


class Offer(Base):
    __tablename__ = "job_invitations"
    booking_id = fk("bookings")
    technician_id = fk("users")
    status = string("assigned")
    reason = string()
    __table_args__ = (UniqueConstraint("booking_id", "technician_id"),)


class History(Base):
    __tablename__ = "booking_status_history"
    booking_id = fk("bookings")
    actor_id = fk("users")
    status = string()
    note = string()


class Quote(Base):
    __tablename__ = "quotations"
    booking_id = fk("bookings")
    technician_id = fk("users")
    inspection = number()
    labour = number()
    additional = number()
    explanation = string()
    total = number()
    minutes = number()
    status = string("submitted")
    __table_args__ = (
        UniqueConstraint("booking_id", "technician_id"),
        CheckConstraint("total>0 and inspection>=0 and labour>=0 and additional>=0"),
    )


class Item(Base):
    __tablename__ = "quotation_items"
    quote_id = fk("quotations")
    name = string()
    quantity = number()
    price = number()
    __table_args__ = (CheckConstraint("quantity>0 and price>=0"),)


class Repair(Base):
    __tablename__ = "repair_records"
    booking_id = fk("bookings", True)
    technician_id = fk("users")
    diagnosis = string()
    work = string()
    labour = number()
    additional = number()
    finished = stamp()
    technician_name = string()


class Part(Base):
    __tablename__ = "repair_parts"
    repair_id = fk("repair_records")
    name = string()
    quantity = number()
    brand = string()
    identifier = string()
    price = number()


class Warranty(Base):
    __tablename__ = "repair_warranties"
    repair_id = fk("repair_records", True)
    terms = string()
    until = C(Date)


class Photo(Base):
    __tablename__ = "repair_photos"
    repair_id = fk("repair_records")
    file_id = fk("files", True)
    stage = string()


class Invoice(Base):
    __tablename__ = "invoices"
    booking_id = fk("bookings", True)
    quote_id = fk("quotations", True)
    amount = number()
    currency = string("INR")
    file_id = fk("files", nullable=True)
    report_id = fk("files", nullable=True)


class Payment(Base):
    __tablename__ = "payments"
    booking_id = fk("bookings", True)
    amount = number()
    reference = C(S, unique=True)
    transaction = C(S, unique=True)
    checkout = string()
    status = string("due")
    refunded = number()
    paid_at = stamp()
    __table_args__ = (CheckConstraint("amount>0 and refunded>=0 and refunded<=amount"),)


class Refund(Base):
    __tablename__ = "refunds"
    payment_id = fk("payments")
    reference = C(S, unique=True, nullable=False)
    amount = number()
    status = string()


class Commission(Base):
    __tablename__ = "platform_commissions"
    payment_id = fk("payments", True)
    amount = number()
    bps = number()


class Payout(Base):
    __tablename__ = "technician_payouts"
    payment_id = fk("payments", True)
    technician_id = fk("users")
    amount = number()
    reference = C(S, unique=True, nullable=False)


class Review(Base):
    __tablename__ = "reviews"
    booking_id = fk("bookings", True)
    technician_id = fk("users")
    rating = number()
    body = string()
    evidence_id = fk("files", nullable=True)
    reported = string()
    removed = string()
    __table_args__ = (CheckConstraint("rating between 1 and 5"),)


class Complaint(Base):
    __tablename__ = "complaints"
    booking_id = fk("bookings")
    user_id = fk("users")
    body = string()
    evidence_id = fk("files", nullable=True)
    resolution = string()


class Dispute(Base):
    __tablename__ = "disputes"
    complaint_id = fk("complaints", True)
    prior_status = string()
    resolved_by = fk("users", nullable=True)
    resolved_at = stamp()


class Message(Base):
    __tablename__ = "messages"
    booking_id = fk("bookings")
    sender_id = fk("users")
    body = string()


class Notice(Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_time", "user_id", "created_at", "id"),)
    user_id = fk("users")
    booking_id = fk("bookings", nullable=True)
    body = string()
    seen = flag()
    target = C(S, nullable=True)
    email_state = string("unconfigured")
    mobile_state = string("unconfigured")


class Audit(Base):
    __tablename__ = "audit_logs"
    actor_id = fk("users", nullable=True)
    action = string()
    record = string()
    details = C(JSON, default=dict, nullable=False)


class Contact(Base):
    __tablename__ = "contact_requests"
    user_id = fk("users", nullable=True)
    reply = C(S, nullable=True)
    name = string()
    email = string()
    body = string()


class PushDevice(Base):
    __tablename__ = "push_devices"
    session_id = fk("sessions", True)
    user_id = fk("users")
    endpoint = string()
    public_key = string()
    auth_secret = string()
    __table_args__ = (UniqueConstraint("user_id", "endpoint"),)


class PushDelivery(Base):
    __tablename__ = "push_deliveries"
    notice_id = fk("notifications")
    device_id = C(
        Uuid(as_uuid=False),
        ForeignKey("push_devices.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    attempts = number()
    due = C(DateTime(timezone=True), default=now, nullable=False, index=True)
    __table_args__ = (UniqueConstraint("notice_id", "device_id"),)
