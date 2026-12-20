"""Shared wire contracts. Credentials have their own validation, never normalize passwords."""

from typing import Annotated, Literal
import unicodedata
from pydantic import Field
from pydantic import AfterValidator, BaseModel, ConfigDict


def clean_text(value):
    if not value.strip() or any(
        (unicodedata.category(c) in {"Cc", "Cs"} and c not in "\n\r\t")
        or c in "\u202a\u202b\u202c\u202d\u202e"
        for c in value
    ):
        raise ValueError("Expected printable text")
    return value


Text = Annotated[str, AfterValidator(clean_text)]


class Contract(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class Proposal(Contract):
    answerable: bool
    source: Text = Field(max_length=80)
    version: str = Field(pattern=r"^[0-9a-f]{64}$")
    quote: Text = Field(max_length=2000)
    draft: Text = Field(max_length=2000)


class DecisionRecord(Contract):
    turn_id: Text
    customer_id: Text
    state: Literal["queued", "review", "escalate", "published"]
    reason: Text
    answer: str | None = Field(max_length=2000)
    llm_answer: str | None = Field(max_length=2000)
    verified: bool
