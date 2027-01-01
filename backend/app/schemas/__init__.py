from datetime import date
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    FutureDatetime,
    StringConstraints,
)

ID = Annotated[
    str,
    StringConstraints(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]
Pin = Annotated[str, StringConstraints(pattern=r"^[1-9][0-9]{5}$")]
Name = Annotated[str, StringConstraints(min_length=2, max_length=100, strip_whitespace=True)]
Text = Annotated[str, StringConstraints(min_length=3, max_length=2000, strip_whitespace=True)]
Phone = Annotated[str, StringConstraints(pattern=r"^\+?[0-9]{10,15}$")]
Money = Annotated[int, Field(strict=True, ge=0, le=100000000)]
Password = Annotated[str, StringConstraints(min_length=10, max_length=128)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=2000)


class Email(Body):
    email: EmailStr


class Login(Email):
    password: str = Field(max_length=128)


class FirstAdmin(Email):
    token: str = Field(max_length=256)
    password: str = Field(min_length=14, max_length=128)


class Register(Email):
    name: Name
    phone: Phone
    role: Literal["customer", "technician"]
    password: Password


class ProfileInput(Body):
    name: Name
    phone: Phone
    address: str = ""
    pin: Pin | Literal[""] = ""


class Token(Body):
    token: str


class Reset(Token):
    password: Password


class Application(Body):
    skills: Text
    business: str = ""
    address: Text
    experience: int = Field(ge=0, le=80)
    pins: list[Pin] = Field(min_length=1, max_length=50)
    categories: list[ID] = Field(min_length=1, max_length=50)
    documents: list[ID] = Field(min_length=1, max_length=5)
    photo_id: ID


class Device(Body):
    category_id: ID
    brand: Name
    model: Name
    serial: str = ""
    purchased: date | None = None
    warranty: date | None = None
    photo_id: ID | None = None


class Schedule(Body):
    appointment: Annotated[AwareDatetime, FutureDatetime]


class Job(Schedule):
    appliance_id: ID
    problem: Text
    address: Text
    pin: Pin
    urgency: Literal["standard", "urgent", "flexible"] = "standard"
    media: list[ID] = Field(default_factory=list, max_length=6)
    technicians: list[ID] = Field(default_factory=list, max_length=10)


class Reason(Body):
    reason: Text


class Reply(Body):
    body: Text


class Feedback(Reply):
    evidence_id: ID | None = None


class Rating(Feedback):
    rating: int = Field(ge=1, le=5)


class Charge(Body):
    name: Name
    quantity: int = Field(ge=1, le=100)
    price: Money


class Pricing(Body):
    inspection: Money
    labour: Money
    additional: Money
    explanation: str = ""
    minutes: int = Field(ge=1, le=43200)
    items: list[Charge] = Field(max_length=30)


class Actual(Body):
    item_id: ID
    brand: str = Field(default="", max_length=120)
    identifier: str = Field(default="", max_length=120)


class Completion(Body):
    diagnosis: Text
    work: Text
    parts: list[Actual] = Field(max_length=30)
    before: ID
    after: ID
    warranty: Text
    until: date | None = None


class Verdict(Body):
    status: Literal["verified", "rejected", "more_documents", "suspended"]
    reason: Text


class Account(Reason):
    active: bool


class Service(Body):
    name: Name
    description: Text
    active: bool = True


class ContactInput(Email, Reply):
    name: Name


class Reference(Body):
    reference: Name


class Subscription(Body):
    endpoint: str = Field(min_length=20, max_length=1900)
    public_key: str = Field(pattern=r"^[A-Za-z0-9_-]{87}$")
    auth_secret: str = Field(pattern=r"^[A-Za-z0-9_-]{22}$")
