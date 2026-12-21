"""Local sentence-level classification. Similarity is not a calibrated probability."""

import json
from dataclasses import dataclass
from functools import lru_cache

from app.settings import ROOT

STAFF_ACTIONS = {"cancellation", "exchange", "replacement", "address"}


@dataclass(frozen=True)
class Intent:
    label: str
    similarity: float | None = None


@lru_cache(maxsize=1)
def reference_vectors():
    from app.knowledge.retrieval import load_encoder

    examples = json.loads((ROOT / "data/intent_examples.json").read_text())
    pairs = [(label, text) for label, texts in examples.items() for text in texts]
    labels, texts = zip(*pairs)
    encoder = load_encoder()
    return encoder, labels, encoder.encode(list(texts), normalize_embeddings=True)


def classify(text):
    if not text.strip():
        return Intent("clarify")
    try:
        encoder, labels, references = reference_vectors()
        scores = references @ encoder.encode(text, normalize_embeddings=True)
    except (ImportError, OSError, ValueError, RuntimeError):
        return Intent("classifier_unavailable")
    best = {}
    for label, score in zip(labels, scores, strict=True):
        best[label] = max(best.get(label, -1), float(score))
    first, runner_up = sorted(best, key=best.get, reverse=True)[:2]
    score = best[first]
    # Require a distinct lead before a clarification can reach the customer.
    if first == "urgent" and score >= 0.74:
        return Intent("urgent", round(best["urgent"], 4))
    if (
        first in {"order_status", "refund_status", "return_check"} | STAFF_ACTIONS
        and score >= 0.79
        and score - best[runner_up] >= 0.02
    ):
        return Intent(first, round(score, 4))
    if first == "clarify" and score >= 0.78 and score - best[runner_up] >= 0.05:
        return Intent("clarify", round(score, 4))
    if first == "payment" and score >= 0.75:
        return Intent("payment", round(score, 4))
    return Intent("uncertain", round(score, 4))
