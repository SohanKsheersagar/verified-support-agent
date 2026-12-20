"""Retrieve approved support sections. Scores never grant publication authority."""

from functools import lru_cache

import numpy as np

from app.knowledge import passages
from app.knowledge.passages import article
from app.knowledge.ranking import BM25, focus_text, fuse, identify
from app.knowledge.retrieval import MODEL, PREFIX, REVISION, load_encoder

__all__ = ["article", "search"]


@lru_cache(maxsize=1)
def _index(digest, model, revision):
    items = passages.passages()
    keys = list(items)
    titles = {key.split("#")[0]: item["title"] for key, item in items.items()}
    docs = [
        item["answer"] if not key.startswith("GUIDE-") else item["title"] + " " + item["answer"]
        for key, item in items.items()
    ]
    focused = [focus_text(key, item) for key, item in items.items()]
    vectors = load_encoder().encode(docs + focused, normalize_embeddings=True, show_progress_bar=False)
    if vectors.shape != (len(keys) * 2, 384) or not np.isfinite(vectors).all():
        raise ValueError("Invalid knowledge embeddings")
    return keys, titles, BM25(docs), vectors[: len(keys)], vectors[len(keys) :]


def search(question):
    items = passages.passages()
    if not items or not question.strip():
        return dict(accepted=False, hits=[], dense=[], lexical=[], fused=[], reason="unavailable")
    keys, titles, bm25, vectors, sections = _index(passages.APPROVED, MODEL, REVISION)
    codes, focus = identify(question, titles)
    query, topic = load_encoder().encode([PREFIX + question, PREFIX + focus], normalize_embeddings=True)
    similarities = vectors @ query
    relevance = sections @ topic
    dense = similarities.argsort()[::-1][:40].tolist()
    lexical = [index for index, _ in bm25.score(question).most_common(40)]
    weights = fuse(dense, lexical)
    fused = [index for index, _ in weights.most_common(24)]
    candidates = set(fused)
    if codes:
        candidates.update(i for i, key in enumerate(keys) if key.split("#")[0] in codes)
    hits = []
    for i in sorted(candidates):
        key = keys[i]
        match = key.split("#")[0] in codes
        score = 0.65 * relevance[i] + 0.35 * similarities[i] + weights[i] + 0.3 * match
        hits.append(
            dict(
                id=key,
                **items[key],
                score=round(float(score), 5),
                topic=round(float(relevance[i]), 5),
                similarity=round(float(similarities[i]), 5)
            )
        )
    hits.sort(key=lambda hit: hit["score"], reverse=True)
    first = hits[0]
    margin = first["score"] - hits[1]["score"]
    if codes:
        accepted = (
            len(codes) == 1
            and first["id"].split("#")[0] in codes
            and first["topic"] >= 0.55
            and margin > 0.01
        )
    else:
        accepted = first["id"].startswith("GUIDE-") and first["similarity"] >= 0.68 and margin > 0.025
    return dict(
        accepted=accepted,
        hits=hits[:5],
        dense=[keys[i] for i in dense],
        lexical=[keys[i] for i in lexical],
        fused=[keys[i] for i in fused],
        margin=round(margin, 5),
        corpus=passages.APPROVED,
    )
