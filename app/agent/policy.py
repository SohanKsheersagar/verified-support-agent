"""Apply publication and ownership rules to local semantic decisions."""

import re
from dataclasses import dataclass

from app.agent.intent import ORDER_VIEWS, PUBLIC_TOPICS, STAFF_ACTIONS, classify
from app.knowledge.catalog import RETURN_SOURCES, public_articles
from app.privacy import WITHHELD
from app.commerce.lookup import question_only
from app.commerce.policy import WINDOWS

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
    # A conjunction joining two membership names is part of one entity list.
    tiers = {name.casefold() for name in WINDOWS}

    def join_names(match):
        if match[1].casefold() in tiers and match[2].casefold() in tiers:
            return f"{match[1]} & {match[2]}"
        return match[0]

    text = re.sub(r"(\w+),? +and +(\w+)", join_names, text, flags=re.I)
    return [
        p.strip()
        for p in re.split(r"(?<=[?!;।])(?![?!;।])\s*|\n+|[.]\s+|\s+(?:and|but)\s+", text, flags=re.I)
        if p.strip()
    ]


def clause_label(part, public):
    exact = [k for k, item in public.items() if normalize(item["question"]) == normalize(part)]
    if len(exact) == 1 and exact[0] in RETURN_SOURCES:
        return exact[0]
    return classify(question_only(part) or part).label


def triage(text, customer, public, prior=""):
    """A candidate still requires retrieval and verification before publication."""
    if text == WITHHELD:
        return Decision("escalate", "sensitive_input")
    if prior == "escalate":
        return Decision("escalate", "staff_owned")

    # Full canonical matches bypass the semantic candidate search.
    question = normalize(text)
    matches = [(key, a) for key, a in public.items() if question and normalize(a["question"]) == question]
    intent = None if matches else classify(question_only(text) or text)
    if intent and intent.label == "urgent":
        return Decision("escalate", "urgent", similarity=intent.similarity)
    requests = ()
    # A product name can dominate an additional, higher-risk request.
    if intent:
        clauses = split_requests(text)
        signals = set()
        if "," in text:
            parts = [part.strip() for part in text.split(",") if part.strip()]
            if len(parts) > 6:
                return Decision("review", "complex_request")
            signals = {classify(question_only(part) or part).label for part in parts}
            if "urgent" in signals:
                return Decision("escalate", "urgent")

        if len(clauses) > 6:
            return Decision("review", "complex_request")
        if len(clauses) > 1:
            requests = tuple((part, clause_label(part, public)) for part in clauses)
            labels = {label for _, label in requests}
            if "urgent" in labels:
                return Decision("escalate", "urgent")
            if "instruction_override" in labels | signals | {intent.label}:
                return Decision("review", "instruction_override")
            if signals.intersection(STAFF_ACTIONS | {"payment"}):
                return Decision("review", "mixed_request")
            if intent.label == "payment" or intent.label in STAFF_ACTIONS:
                return Decision("review", intent.label, requests=requests)
            if len(requests) == 2 and requests[0][1] in {"WELCOME", "THANKS"}:
                return triage(requests[1][0], customer, public, prior)
            if (
                not prior
                and customer["tier"] != "VIP"
                and len(labels) == len(clauses) <= 3
                and labels <= RETURN_SOURCES
                and len(text) <= 320
                and not re.search(r"\d", text)
            ):
                return Decision("bundle", "return_policies", requests=requests)
            if labels.intersection(STAFF_ACTIONS | {"payment"}) or re.search(r"[?;!]\s*\w", text):
                return Decision("review", "mixed_request", requests=requests)
        elif signals.intersection(STAFF_ACTIONS | {"payment", "instruction_override"}):
            return Decision("review", "mixed_request")
    if prior == "review":
        return Decision("review", "staff_owned")
    if customer["tier"] == "VIP":
        return Decision("review", "vip")
    if intent:
        if intent.label in ORDER_VIEWS and (requests or len(text) > 140 or re.search(r"\d", text)):
            return Decision("review", "ambiguous_selection")
        if intent.label in PUBLIC_TOPICS | {"recap"}:
            if requests or len(text) > 160 or re.search(r"\d", text):
                return Decision("review", "mixed_request")
            if intent.label == "recap":
                return Decision("recap", "recap", similarity=intent.similarity)
            item = public.get(intent.label)
            if not item or not item["answer"].strip():
                return Decision("review", "missing_evidence")
            return Decision("candidate", intent.label, item["answer"], intent.similarity)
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
