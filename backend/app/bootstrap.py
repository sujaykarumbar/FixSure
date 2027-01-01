"""Run after migrations. Idempotent catalogue and interactive admin provisioning."""

import argparse
from getpass import getpass

from argon2 import PasswordHasher
from pydantic import EmailStr, TypeAdapter

from app.core.db import Factory, add, one
from app.models import Category, User

CATALOG = [
    ("Air conditioner", "Cooling, drainage and airflow"),
    ("Refrigerator", "Cooling, leaks and unusual noise"),
    ("Washing machine", "Drainage, spin and wash cycles"),
    ("Television", "Display, audio and power"),
    ("Microwave", "Heating, door and turntable"),
    ("Water purifier", "Filters, water flow and leaks"),
    ("Dishwasher", "Cleaning, drainage and racks"),
    ("Electrical equipment", "Water heaters and other electrical equipment"),
    ("Other appliances", "Tell us which appliance needs attention"),
]


def seed(db):
    for i, (name, description) in enumerate(CATALOG):
        if not one(db, Category, position=i):
            add(db, Category, name=name, description=description, position=i)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin")
    args = parser.parse_args()
    with Factory.begin() as db:
        seed(db)
        if args.admin:
            email = TypeAdapter(EmailStr).validate_python(args.admin).lower()
            if one(db, User, email=email):
                raise SystemExit("Account already exists. Refusing promotion.")
            p = getpass("New admin password (14+ characters) ")
            if len(p) < 14 or p != getpass("Confirm password "):
                raise SystemExit("Invalid password or mismatch")
            add(
                db,
                User,
                email=email,
                password_hash=PasswordHasher().hash(p),
                name="Administrator",
                role="admin",
                verified=True,
            )
