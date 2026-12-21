"""Classify delivery reports locally. Product references come only from owned order lines."""

import re
from functools import lru_cache

from app.knowledge.retrieval import load_encoder

EXAMPLES = {
    "both": (
        "My order arrived but one thing is missing and the other one is broken.",
        "One item was damaged and another was missing from the parcel.",
    ),
    "missing": (
        "One thing is missing.",
        "I didn't receive my item.",
        "My package never arrived.",
        "The item wasn't in the box.",
        "The item is missing.",
        "The item was missing.",
        "One item was left out of my order.",
    ),
    "damaged": (
        "The other one is broken.",
        "The item arrived damaged.",
        "It doesn't work.",
        "My item is broken.",
        "The item was broken.",
        "My item arrived torn.",
        "I received a defective item.",
        "It won't turn on.",
    ),
    "other": (
        "My item is not missing.",
        "The other one is fine.",
        "The item is not broken.",
        "Nothing is missing.",
        "It isn't broken.",
        "The item is fine.",
        "Where is my order?",
        "How do I fix this?",
        "How do I return a damaged item?",
        "What if an item is missing?",
        "My order arrived yesterday.",
        "Is my item covered by warranty?",
    ),
}


@lru_cache(maxsize=1)
def prototypes():
    pairs = [(label, text) for label, examples in EXAMPLES.items() for text in examples]
    labels, texts = zip(*pairs)
    return labels, load_encoder().encode(list(texts), normalize_embeddings=True)


def classify_reports(messages):
    labels, vectors = prototypes()
    results = []
    for scores in load_encoder().encode(messages, normalize_embeddings=True) @ vectors.T:
        best = {label: max(s for k, s in zip(labels, scores) if k == label) for label in EXAMPLES}
        first, second = sorted(best, key=best.get, reverse=True)[:2]
        results.append(first if best[first] >= 0.79 and best[first] - best[second] >= 0.02 else "other")
    return results


def parse(question, rows):
    """Bind a reported problem to a line only when the clause has a unique referent."""
    aliases = {}
    for row in rows:
        name = row["item"]
        for alias in (name, name.split()[-1]):
            aliases.setdefault(alias.casefold(), set()).add(name)
    names = sorted(aliases, key=len, reverse=True)
    pattern = re.compile(r"\b(?:" + "|".join(map(re.escape, names)) + r")\b", re.I)
    parts = [p.strip() for p in re.split(r"[,;.!?]|\b(?:and|but)\b", question, flags=re.I) if p.strip()]
    if not parts or len(parts) > 6:
        return {}, None
    masked = [pattern.sub("item", p) for p in [question, *parts]]
    overall, *labels = classify_reports(masked)
    issues = {}
    if overall == "both":
        issues = dict(missing=None, damaged=None)
    seen = set()
    for part, label in zip(parts, labels):
        if label not in ("missing", "damaged"):
            continue
        matches = {item for word in pattern.findall(part) for item in aliases[word.casefold()]}
        issues[label] = next(iter(matches)) if len(matches) == 1 and label not in seen else None
        seen.add(label)
    bare = re.fullmatch(r"(?:(?:it's|it’s|it is) )?(?:the |my )?(.+?)", question.strip(" .!").casefold())
    items = aliases.get(bare[1], set()) if bare else set()
    return issues, next(iter(items)) if len(items) == 1 else None
