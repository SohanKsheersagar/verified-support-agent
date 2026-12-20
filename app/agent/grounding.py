"""Diagnostic sentence-level entailment. No publication decisions depend on this model."""

from functools import lru_cache
import math
import re

MODEL = "cross-encoder/nli-MiniLM2-L6-H768"
REVISION = "b95119ce93d3e065de6214e38cd4a97b0f2f2c6d"
LABELS = ("contradiction", "entailment", "neutral")
QUANTITY = re.compile(
    r"(?:[A-Z]{2,}-)?[-+]?[$€£₹]?\d+(?:[.,]\d+)*(?:\s*(?:%|(?:kg|g|lb|oz|ml|l|mm|cm|m|liters?|days?|hours?)\b))?",
    re.I,
)


def quantities(text):
    return {re.sub(r"\s+", "", value.casefold()) for value in QUANTITY.findall(text)}


@lru_cache(maxsize=1)
def model():
    from sentence_transformers import CrossEncoder

    encoder = CrossEncoder(MODEL, revision=REVISION, device="cpu", local_files_only=True)
    if encoder.model.config.id2label != dict(enumerate(LABELS)):
        raise ValueError("Unexpected NLI label order")
    return encoder


def assess(evidence_text, draft_text):
    unavailable = dict(status="bounds", supported=False, claims=[])
    if not evidence_text.strip() or max(len(evidence_text), len(draft_text)) > 2000:
        return unavailable
    sentences = [s for s in re.split(r"(?<=[.!?;])\s+|\n+", draft_text.strip()) if s]
    if not 1 <= len(sentences) <= 8:
        return unavailable
    encoder = model()
    pairs = [(evidence_text, sentence) for sentence in sentences]
    tokens = encoder.tokenizer(pairs, truncation=False, padding=False)["input_ids"]
    if any(len(ids) > encoder.max_seq_length for ids in tokens):
        return dict(unavailable, status="truncation")

    rows = encoder.predict(pairs, apply_softmax=True, show_progress_bar=False)
    claims = []
    facts = quantities(evidence_text)
    for text, row in zip(sentences, rows, strict=True):
        scores = dict(zip(LABELS, map(float, row), strict=True))
        if not all(math.isfinite(value) for value in scores.values()):
            raise ValueError("Non-finite NLI scores")
        label = max(scores, key=scores.get)
        claims.append(dict(text=text, label=label, scores=scores, numbers_ok=quantities(text) <= facts))
    supported = all(c["label"] == "entailment" and c["numbers_ok"] for c in claims)
    return dict(status="scored", supported=supported, claims=claims)
