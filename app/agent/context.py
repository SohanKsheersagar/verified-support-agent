"""Bound model context and separate source support from question coverage."""

import os
from app.agent.coverage import covered
from app.agent.answerability import inspect_span


def public_topic(source, evidence):
    title = evidence["title"]
    section = source.split("#")[-1]
    return f"{title} — {section}"


def shadow(trace, evidence, proposal):
    """Diagnostic only. Never turn a score or model failure into a publication decision."""
    from app.agent.grounding import assess

    try:
        trace["grounding"] = assess(evidence["answer"], proposal["draft"])
    except Exception:
        trace["grounding"] = {"status": "unavailable"}


def sufficient(question, hit, trace):
    if covered(question, hit["id"], hit.get("title")):
        trace["answerability"] = {"status": "approved_form"}
        return True
    if os.getenv("MANUAL_READER") != "true":
        trace["answerability"] = {"status": "disabled"}
        return False
    try:
        assessment = inspect_span(question, hit["answer"])
    except (ImportError, OSError, ValueError, RuntimeError, TypeError, KeyError, AttributeError):
        assessment = {"status": "unavailable", "suggested": False}
    trace["answerability"] = assessment
    # A plausible span does not establish that it answers the requested attribute.
    return False
