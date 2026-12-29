"""Retrieve approved support sections. Scores never grant publication authority."""

from functools import lru_cache

import os
from app.knowledge.manual_index import GENERATION, documents, similarities as score_vectors

from app.knowledge import passages
from app.knowledge.passages import article
from app.knowledge.ranking import BM25, fuse
from app.knowledge.identity import resolve
from app.knowledge.topics import predict
from app.knowledge.retrieval import MODEL, PREFIX, REVISION, load_encoder

__all__ = ["article", "search"]


@lru_cache(maxsize=1)
def _index(digest, model, revision):
    items = passages.passages()
    keys = list(items)
    titles = {key.split("#")[0]: item["title"] for key, item in items.items()}
    return keys, titles, BM25(documents(GENERATION))


def search(question, *, include_pool=False):
    items = passages.passages()
    if not items or not question.strip():
        return dict(accepted=False, hits=[], dense=[], lexical=[], fused=[], reason="unavailable")
    keys, titles, bm25 = _index(passages.APPROVED, MODEL, REVISION)
    codes, focus, ambiguous = resolve(question, titles)
    query, topic, intent = load_encoder().encode(
        [PREFIX + question, PREFIX + focus, focus], normalize_embeddings=True
    )
    target = predict(codes, intent)
    similarities, relevance = score_vectors(items, query, topic, os.getenv("MANUAL_PGVECTOR") == "true")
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
        aligned = (match and target.get("section") == key.split("#")[1]) or (
            not codes and target.get("section") == key.split("#")[0]
        )
        if aligned and target["confidence"] >= 0.63:
            score += min(0.10, target["lead"])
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
            and (
                first["topic"] >= 0.55
                or (
                    first["topic"] >= 0.48
                    and first["similarity"] >= 0.64
                    and target.get("section") == first["id"].split("#")[1]
                    and target["confidence"] >= 0.73
                    and target["lead"] >= 0.07
                )
            )
            and margin > 0.01
        )
    else:
        aligned = target.get("section") == first["id"].split("#")[0]
        accepted = (
            first["id"].startswith("GUIDE-")
            and margin > 0.025
            and (
                first["similarity"] >= 0.68
                or (
                    aligned
                    and first["similarity"] >= 0.62
                    and target["confidence"] >= 0.73
                    and target["lead"] >= 0.07
                )
            )
        )
    return dict(
        accepted=accepted and not ambiguous,
        ambiguous=ambiguous,
        identity=next(iter(codes)) if len(codes) == 1 and not ambiguous else None,
        attribute=target,
        hits=hits[:5],
        pool=[hit["id"] for hit in hits] if include_pool else [],
        dense=[keys[i] for i in dense],
        lexical=[keys[i] for i in lexical],
        fused=[keys[i] for i in fused],
        margin=round(margin, 5),
        corpus=passages.APPROVED,
    )
