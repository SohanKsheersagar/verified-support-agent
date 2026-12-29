"""Bound semantic manual decisions to a single current source and approved fact groups."""

import os
import re
from time import perf_counter

from app.agent import context
from app.commerce.lookup import references
from app.llm.gateway import provider
from app.llm.manual import select

# Both sentences in these sections describe independent facts. All other instructions,
# qualifications and safety conditions must stay together.
INDEPENDENT = {("PK", "compatibility"), ("DF", "specs"), ("TN", "specs")}


def options(source, answer):
    sku, section = source.split("#")
    if (sku.split("-")[0], section) in INDEPENDENT:
        parts = re.split(r"(?<=\.) ", answer)
        if len(parts) == 3 and parts[0].endswith(f"({sku})."):
            return [parts[0] + " " + sentence for sentence in parts[1:]] + [answer]
    return [answer]


def retrieve(question, trace):
    from app.knowledge.hybrid import search

    result = search(question)
    hits = result["hits"]
    trace.update(
        retrieval="hybrid",
        corpus=result.get("corpus"),
        accepted=result["accepted"],
        margin=result.get("margin"),
        retrieved=[h["id"] for h in hits[:5]],
        ranking=[{k: h[k] for k in ("id", "score", "topic", "similarity")} for h in hits[:5]],
        candidates={k: result[k][:5] for k in ("dense", "lexical", "fused")},
    )
    if not hits or not result["accepted"]:
        return None
    best = hits[0]
    trace["covered"] = assess(question, best, result, trace)
    trace["manual_backend"] = "pgvector" if os.getenv("MANUAL_PGVECTOR") == "true" else "memory"
    return best


def assess(question, hit, result, trace):
    target = result.get("attribute", {})
    trace.update(attribute=target, identity=result.get("identity"))
    source = hit["id"]
    if context.sufficient(question, hit, trace):
        return True
    if os.getenv("MANUAL_REASONER") != "local" or provider() != "offline" or references(question):
        return False
    if target.get("section") == "unsupported" and target["confidence"] >= 0.62 and target["lead"] >= 0.01:
        trace["answerability"] = dict(status="unsupported_attribute")
        return False
    if not result.get("identity") and not source.startswith("GUIDE-"):
        return False
    choices = options(source, hit["answer"])
    # A resolved pronoun carries a single verified SKU. Give the interpreter its public name too.
    sku = result.get("identity")
    if sku and trace.get("memory", {}).get("reference") == sku:
        question = question.replace(sku, f"the {hit['title']} ({sku})", 1)
    started = perf_counter()
    decision = select(question, choices)
    decision["elapsed_ms"] = round((perf_counter() - started) * 1000, 2)
    trace["answerability"] = decision
    return decision["status"] == "local" and 1 <= decision["choice"] <= len(choices)


def response(source, answer, trace):
    choice = trace.get("answerability", {})
    if choice.get("status") != "local":
        return answer
    choices = options(source, answer)
    idx = choice.get("choice")
    if type(idx) is int and 1 <= idx <= len(choices):
        return choices[idx - 1]
    return ""


def current(source, trace, reply):
    from app.knowledge import passages

    item = passages.article(source)
    return bool(
        item
        and trace.get("verified")
        and trace.get("covered")
        and item["version"] == trace.get("version")
        and reply == response(source, item["answer"], trace)
    )
