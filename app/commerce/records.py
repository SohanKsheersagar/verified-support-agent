"""Validate connector records before policy evaluation or rendering."""

from typing import Literal
from pydantic import Field
from app.contracts import Contract, Text


class Case(Contract):
    line_id: Text
    id: Text
    kind: Text
    quantity: int = Field(gt=0)
    state: Text
    fee_cents: int = Field(ge=0)
    refund_status: Literal["Approved, pending settlement", "Issued", "Failed"] | None
    refund_cents: int | None = Field(ge=0)
    updated: str | None


class Line(Contract):
    id: Text
    order_id: Text
    membership: Literal["Standard", "Plus", "Summit"]
    placed: Text
    currency: Literal["USD"]
    item: Text = Field(max_length=100)
    quantity: int = Field(gt=0)
    unit_cents: int = Field(gt=0)
    final_sale: Literal[0, 1]
    shipment: Text
    status: Literal["Processing", "In transit", "Delivered", "Cancelled"]
    delivered: str | None
    tracking: str | None = Field(max_length=80)
    cases: list[Case]
