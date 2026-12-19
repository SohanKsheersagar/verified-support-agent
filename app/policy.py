"""Offline decision policy for fictional support conversations. No side effects."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Decision:
    route: str
    reason: str
    reply: str = ""


URGENT = re.compile(
    r"\b(fraud\w*|unauthori[sz]ed|not mine|didn't (?:buy|pay|order)|"
    r"charged (?:me )?twice|double charged|duplicate charge|stolen|"
    r"legal action|lawyer|chargeback|otp|cvv|(?:\d[ -]?){13,19})\b"
)
PAYMENT = re.compile(r"\b(pay\w*|upi|cards?|refund\w*|charg\w*|billing|debit\w*|money)\b")
APPROVED = {"CARE-1", "TRACK-1", "GIFT-1", "RET-1"}


def normalize(text):
    return text.lower().replace("’", "'").strip().rstrip("?.!")


def decide(text, customer, articles, retrieved, *, draft=None, prior=""):
    question = normalize(text)
    if URGENT.search(question) or re.search(
        r"दो बार.{0,25}(कट|चार्ज|डेबिट)|दोहरा भुगतान|धोखाधड़ी|चोरी|अनधिकृत|"
        r"do ba+r.{0,25}(kat|charge|debit)|charged (?:me )?two times|sensitive credentials withheld",
        question,
    ):
        return Decision("escalate", "urgent")
    if prior in {"review", "escalate"}:
        return Decision(prior, "staff_owned")
    if customer["tier"] == "VIP":
        return Decision("review", "vip")
    if PAYMENT.search(question) or re.search(r"रिफंड|भुगतान|कार्ड|पैसे|पेमेंट|paise", question):
        return Decision("review", "payment")
    if question in {"help", "what about it", "can you help", ""}:
        return Decision("clarify", "missing_detail", "What do you need help with?")
    for key, article in articles.items():
        if key not in APPROVED or question != normalize(article["question"]):
            continue
        if key not in retrieved or not article["answer"].strip():
            return Decision("review", "missing_evidence")
        if draft is not None and draft != article["answer"]:
            return Decision("review", "unsupported")
        return Decision("send", key, article["answer"])
    return Decision("review", "unclassified")
