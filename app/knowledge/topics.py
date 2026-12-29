"""Learn the requested section from whole questions, including unsupported attributes."""

import json
from functools import lru_cache

from app.knowledge.retrieval import load_encoder
from app.settings import ROOT


@lru_cache(maxsize=1)
def examples():
    data = json.loads((ROOT / "data/manual_topics.json").read_text())
    pairs = [
        ((family, section), text)
        for family, sections in data.items()
        for section, texts in sections.items()
        for text in texts
    ]
    keys, texts = zip(*pairs)
    vectors = load_encoder().encode(list(texts), normalize_embeddings=True)
    return keys, vectors


def predict(codes, embedding):
    if len(codes) > 1:
        return {}
    family = next(iter(codes), "GUIDE").split("-")[0]
    keys, vectors = examples()
    scores = {}
    for (prefix, section), score in zip(keys, vectors @ embedding, strict=True):
        if prefix == family:
            scores[section] = max(round(float(score), 5), scores.get(section, -1))
    if len(scores) < 2:
        return {}
    first, second = sorted(scores, key=scores.get, reverse=True)[:2]
    return dict(section=first, confidence=scores[first], lead=round(scores[first] - scores[second], 5))
