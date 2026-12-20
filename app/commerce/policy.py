"""Fictional store rules. Dates use the delivered parcel's UTC calendar date."""

from datetime import date, timedelta
from typing import Literal

from pydantic import Field
from app.contracts import Contract

from app.commerce.store import today
from app.knowledge.catalog import catalog, public_articles, version

WINDOWS = {"Standard": 30, "Plus": 45, "Summit": 60}
VERSION = "RET-v1"


class RequestDetails(Contract):
    kind: Literal["return", "refund", "exchange", "replacement", "cancellation", "address", "missing"]
    quantity: int = Field(ge=1, strict=True)
    reason: Literal["unused", "damaged", "wrong", "defective", "used", "other"]


class Offer(Contract):
    line_id: str
    version: str
    membership: str
    deadline: str | None
    fee_cents: int | None
    outcome: Literal["eligible", "staff_review", "blocked"]
    explanation: str
    wording: str
    fingerprint: str


def money(cents):
    return f"${cents//100}.{cents%100:02d}"


def deadline(line):
    days = WINDOWS.get(line["membership"])
    if not days or not line["delivered"] or line["status"] != "Delivered":
        return None
    delivered = date.fromisoformat(line["delivered"])
    if delivered > today():
        return None
    return delivered + timedelta(days=days)


def policy_text(line):
    article = public_articles(catalog()).get("RET-1")
    days = WINDOWS.get(line["membership"])
    if not article or not days:
        return ""
    return (
        f'{line["membership"]} members have {days} days from delivery to return unused items '
        "in original condition with tags. Final-sale items require staff review. " + article["answer"]
    )


def remaining(line):
    return line["quantity"] - sum(
        c["quantity"]
        for c in line["cases"]
        if c["state"] != "declined"
        and c["kind"] in ("return", "refund", "exchange", "replacement", "cancellation")
    )


def preview(line, details):
    limit = deadline(line)
    wording = policy_text(line)
    fee = None
    outcome = "staff_review"
    explanation = "I can send this to our team to check. Nothing will change until they review it."
    if details.kind in ("address", "missing") and any(
        c["kind"] == details.kind and c["state"] != "declined" for c in line["cases"]
    ):
        outcome = "blocked"
        explanation = "We already have this request for your item."
    elif details.quantity > remaining(line) or line["status"] == "Cancelled":
        outcome = "blocked"
        explanation = "These units are already covered by a request or unavailable."
    elif details.kind == "return":
        fee = 0 if details.reason in ("wrong", "damaged", "defective") else 795
        if not wording or not limit:
            explanation = "We need staff to verify the delivery and return terms."
        elif line["final_sale"]:
            explanation = "This item was final sale. Only staff can approve an exception."
        elif today() > limit:
            explanation = f"The return window ended on {limit}. Staff can review an exception."
        elif details.reason in ("used", "other"):
            explanation = "Staff must check the item condition."
        else:
            outcome = "eligible"
            explanation = (
                f"Return by {limit}. Label fee {money(fee)}. "
                "Refunds require inspection and staff approval."
            )
    if details.kind == "return" and outcome == "staff_review":
        explanation += f" If approved, the return label fee is {money(fee)}."
    snapshot = dict(
        line=line,
        details=details.model_dump(),
        policy=wording,
        version=VERSION,
        outcome=outcome,
        fee=fee,
    )
    return Offer(
        line_id=line["id"],
        version=VERSION,
        membership=line["membership"],
        deadline=str(limit) if limit else None,
        fee_cents=fee,
        outcome=outcome,
        explanation=explanation,
        wording=wording,
        fingerprint=version(snapshot),
    )
