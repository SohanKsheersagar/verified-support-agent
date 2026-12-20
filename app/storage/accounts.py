"""Local demo account provisioning. Passwords are shown only on creation."""

import csv
import hashlib
import secrets

from app.settings import ROOT
from app.commerce.store import seed_store
from app.storage.db import initialize, transaction


def digest(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def provision(db, account, name, tier, role, password):
    salt = secrets.token_hex(16)
    stored = salt + "." + digest(password, salt)
    return db.execute(
        "INSERT INTO accounts VALUES (?,?,?,?,?) ON CONFLICT(id) DO NOTHING",
        (account, name, role, tier, stored),
    ).rowcount


def seed():
    from app.api.identity import external

    if external():
        raise RuntimeError("Demo provisioning is disabled with external authentication")
    initialize()
    with (ROOT / "data/customers.csv").open() as file:
        people = list(csv.DictReader(file))
    people.append(dict(id="admin", name="Support team", tier="staff"))
    credentials = []
    with transaction(write=True) as db:
        for person in people:
            password = secrets.token_urlsafe(16)
            role = "staff" if person["id"] == "admin" else "customer"
            if provision(db, person["id"], person["name"], person["tier"], role, password):
                credentials.append((person["id"], password))
        seed_store(db)
    return credentials


if __name__ == "__main__":
    for user, password in seed():
        print(user, password)
