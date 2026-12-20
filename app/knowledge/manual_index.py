"""Persistent manual embedding pairs. Never index private records or unapproved content."""

import json
from functools import lru_cache

import numpy as np

from app.knowledge import passages
from app.knowledge.ranking import focus_text
from app.knowledge.retrieval import MODEL, REVISION, load_encoder
from app.storage.db import transaction

GENERATION = f"{passages.APPROVED}:{MODEL}@{REVISION}:section-v1"


@lru_cache(maxsize=1)
def documents(generation):
    items = passages.passages()
    if not items or generation != GENERATION:
        raise ValueError("Unapproved manual generation")
    return [
        item["answer"] if not key.startswith("GUIDE-") else item["title"] + " " + item["answer"]
        for key, item in items.items()
    ]


@lru_cache(maxsize=1)
def vectors(generation):
    items = passages.passages()
    docs = documents(generation)
    focused = [focus_text(key, item) for key, item in items.items()]
    result = load_encoder().encode(docs + focused, normalize_embeddings=True, show_progress_bar=False)
    if result.shape != (len(items) * 2, 384) or not np.isfinite(result).all():
        raise ValueError("Invalid manual vectors")
    return result[: len(items)], result[len(items) :]


def build():
    items = passages.passages()
    if not items:
        raise ValueError("Review the manual corpus before indexing")
    full, focused = vectors(GENERATION)
    with transaction(True) as db:
        if not db.postgres:
            raise RuntimeError("Configure DATABASE_URL for pgvector")
        db.execute("""CREATE TABLE IF NOT EXISTS manual_vectors(
            generation text, passage text, version text NOT NULL,
            whole vector(384) NOT NULL, topic vector(384) NOT NULL,
            PRIMARY KEY(generation,passage))""")
        db.execute("LOCK TABLE manual_vectors IN SHARE ROW EXCLUSIVE MODE")
        db.execute("DELETE FROM manual_vectors WHERE generation=?", (GENERATION,))
        with db.connection.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO manual_vectors VALUES (%s,%s,%s,%s::vector,%s::vector)""",
                [
                    (GENERATION, key, item["version"], json.dumps(a.tolist()), json.dumps(b.tolist()))
                    for (key, item), a, b in zip(items.items(), full, focused, strict=True)
                ],
            )
    return len(items)


def similarities(items, query, topic, persistent):
    if not persistent:
        whole, sections = vectors(GENERATION)
        return whole @ query, sections @ topic
    with transaction() as db:
        if not db.postgres:
            raise RuntimeError("Manual pgvector requires PostgreSQL")
        # Exact scoring supports reranking lexical-only candidates, including rare identifiers.
        rows = db.all(
            """SELECT passage, version, 1-(whole <=> ?::vector) AS full_score,
                         1-(topic <=> ?::vector) AS topic_score
                       FROM manual_vectors WHERE generation=?""",
            (json.dumps(query.tolist()), json.dumps(topic.tolist()), GENERATION),
        )
    found = {r["passage"]: r for r in rows}
    if found.keys() != items.keys() or any(
        found[k]["version"] != v["version"] for k, v in items.items()
    ):
        raise ValueError("Incomplete or stale manual index")
    scores = np.asarray(
        [(found[k]["full_score"], found[k]["topic_score"]) for k in items], dtype=np.float32
    )
    if not np.isfinite(scores).all():
        raise ValueError("Invalid similarity")
    return scores[:, 0], scores[:, 1]


if __name__ == "__main__":
    print("Indexed", build(), "public sections")
