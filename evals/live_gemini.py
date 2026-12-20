"""Explicit two-call smoke test. No real tickets, retries, transcripts or model switching."""

import argparse
import os
from time import perf_counter

from app.agent.verification import check
from app.agent.context import public_topic
from app.knowledge.catalog import catalog, public_articles, version
from app.knowledge.passages import article
from app.llm.gateway import generate


def examples():
    faq = public_articles(catalog())["RET-1"]
    manual = "PK-101#compatibility"
    passage = article(manual)
    if not passage:
        raise RuntimeError("Manual approval missing")
    return [
        ("RET-1", faq["question"], dict(faq, version=version(faq))),
        (manual, public_topic(manual, passage), passage),
    ]


def run():
    if not os.getenv("GEMINI_API_KEY") or not os.getenv("LLM_MODEL", "").startswith("gemini-"):
        raise RuntimeError("Set a Gemini model and server credential")
    print("Model", os.environ["LLM_MODEL"])
    for key, topic, item in examples():
        start = perf_counter()
        try:
            proposal, meta = generate(topic, {key: item}, key)
        except Exception as exc:
            print(key, type(exc).__name__)
            return 1
        elapsed = round(1000 * (perf_counter() - start))
        problem = meta.get("error") or check(proposal, {key: item}, key, {})
        print(
            key,
            problem or "verified",
            elapsed,
            "ms",
            meta.get("input_tokens"),
            "prompt tokens",
            meta.get("tokens"),
            "total tokens",
        )
        if problem and problem != "paraphrase_review":
            return 1
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--billing-disabled", action="store_true", required=True)
    parser.parse_args()
    os.environ["LLM_PROVIDER"] = "gemini"
    raise SystemExit(run())
