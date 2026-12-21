"""Apply publication and ownership rules to local semantic decisions."""

import re
from dataclasses import dataclass

from app.agent.intent import STAFF_ACTIONS, classify
from app.knowledge.catalog import public_articles
from app.privacy import WITHHELD
from app.commerce.lookup import question_only

CLARIFY = "What do you need help with?"


@dataclass(frozen=True)
class Decision:
    route: str
    reason: str
    reply: str = ""
    similarity: float | None = None
    requests: tuple[tuple[str, str], ...] = ()


def normalize(text):
    return " ".join(text.casefold().split()).rstrip("?.!")


def split_requests(text):
    return [
        p.strip()
        for p in re.split(r"(?<=[?!;।])\s*|[.\n]\s+|\s+(?:and|but)\s+", text, flags=re.I)
        if p.strip()
    ]


def triage(text, customer, public, prior=""):
    """A candidate still requires retrieval and verification before publication."""
    if text == WITHHELD:
        return Decision("escalate", "sensitive_input")
    if prior == "escalate":
        return Decision("escalate", "staff_owned")

    # Only a complete match to one versioned question can grant automatic publication.
    question = normalize(text)
    matches = [
        (key, a) for key, a in public.items() if question and normalize(a["question"]) == question
    ]
    intent = None if matches else classify(question_only(text) or text)
    if intent and intent.label == "urgent":
        return Decision("escalate", "urgent", similarity=intent.similarity)
    requests = ()
    # A product name can dominate an additional, higher-risk request.
    if intent:
        clauses = split_requests(text)
        if len(clauses) > 6:
            return Decision("review", "complex_request")
        if len(clauses) > 1:
            requests = tuple((part, classify(question_only(part) or part).label) for part in clauses)
            labels = {label for _, label in requests}
            if "urgent" in labels:
                return Decision("escalate", "urgent")
            if intent.label == "payment" or intent.label in STAFF_ACTIONS:
                return Decision("review", intent.label, requests=requests)
            if "payment" in labels or re.search(r"[?;!]\s*\w", text):
                return Decision("review", "mixed_request", requests=requests)
    if prior == "review":
        return Decision("review", "staff_owned")
    if customer["tier"] == "VIP":
        return Decision("review", "vip")
    if intent:
        if intent.label == "clarify":
            return Decision("clarify", "missing_detail", CLARIFY, intent.similarity, requests)
        return Decision("review", intent.label, similarity=intent.similarity, requests=requests)
    if len(matches) != 1:
        return Decision("review", "conflicting_evidence")
    key, article = matches[0]
    if not article["answer"].strip():
        return Decision("review", "missing_evidence")
    return Decision("candidate", key, article["answer"])


def decide(text, customer, articles, retrieved, *, draft=None, prior=""):
    """Score a policy case against precomputed retrieval results in the offline suite."""
    route = triage(text, customer, public_articles(articles), prior)
    if route.route != "candidate":
        return route
    if route.reason not in retrieved:
        return Decision("review", "missing_evidence")
    if draft is not None and draft != route.reply:
        return Decision("review", "unsupported")
    return Decision("send", route.reason, route.reply)
