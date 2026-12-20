"""Bound model context and separate source support from question coverage."""

import os
from app.agent.policy import normalize
from app.agent.answerability import inspect_span


def public_topic(source, evidence):
    title = evidence["title"]
    section = source.split("#")[-1]
    return f"{title} — {section}"


def covered(question, source):
    """Authorize only audited, complete question forms for automatic product replies."""
    product, section = source.split("#", 1)
    if product.startswith("GUIDE-"):
        return False
    forms = {
        "care": [f"How do I clean {product}?", f"How should I care for {product}?"],
        "specs": [f"What are the specifications for {product}?"],
        "compatibility": [f"What accessories fit {product}?"],
    }
    if product.startswith("PK-"):
        forms["compatibility"].extend(
            [f"Which cover fits {product} in a downpour?", f"Which rain cover fits {product}?"]
        )
    return normalize(question) in {normalize(form) for form in forms.get(section, [])}


def shadow(trace, evidence, proposal):
    """Diagnostic only. Never turn a score or model failure into a publication decision."""
    from app.agent.grounding import assess

    try:
        trace["grounding"] = assess(evidence["answer"], proposal["draft"])
    except Exception:
        trace["grounding"] = {"status": "unavailable"}


def sufficient(question, hit, trace):
    if covered(question, hit["id"]):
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
