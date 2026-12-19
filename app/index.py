"""Optional PostgreSQL index. Store only approved articles, keyed by content revision."""

import json

from app.db import transaction
from app.engine import approved, catalog, version
from app.retrieval import MODEL, PREFIX, REVISION, load_encoder

ENCODER = MODEL + "@" + REVISION


def build():
    versions = approved()
    articles = {k: a for k, a in catalog().items() if version(a) == versions.get(k)}
    texts = [item["title"] + "\n" + item["answer"] for item in articles.values()]
    vectors = load_encoder().encode(texts, normalize_embeddings=True)
    with transaction(write=True) as db:
        if not db.postgres:
            raise RuntimeError("Set DATABASE_URL to a PostgreSQL database with vector installed")
        db.execute("""CREATE TABLE IF NOT EXISTS support_vectors(
                      article TEXT PRIMARY KEY, version TEXT NOT NULL,
                      encoder TEXT NOT NULL, embedding vector(384) NOT NULL)""")
        for key, vector in zip(articles, vectors, strict=True):
            db.execute(
                """INSERT INTO support_vectors VALUES (?,?,?,?::vector)
                          ON CONFLICT(article) DO UPDATE SET version=excluded.version,
                          encoder=excluded.encoder, embedding=excluded.embedding""",
                (key, versions[key], ENCODER, json.dumps(vector.tolist())),
            )
    return len(articles)


def nearest(articles, question):
    vector = load_encoder().encode(PREFIX + question, normalize_embeddings=True)
    with transaction() as db:
        if not db.postgres:
            raise RuntimeError("pgvector requires PostgreSQL")
        rows = db.all(
            """SELECT article,version FROM support_vectors WHERE encoder=?
                         ORDER BY embedding <=> ?::vector,article LIMIT 3""",
            (ENCODER, json.dumps(vector.tolist())),
        )
    return [
        r["article"]
        for r in rows
        if r["article"] in articles and r["version"] == version(articles[r["article"]])
    ]


if __name__ == "__main__":
    print("Indexed", build(), "approved articles")
