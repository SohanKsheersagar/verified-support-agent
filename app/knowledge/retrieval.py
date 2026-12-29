"""Exact cosine search over a tiny local collection of public articles."""

import os
from functools import lru_cache

from app.settings import EMBEDDING_MODEL as MODEL, EMBEDDING_REVISION as REVISION

PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def load_encoder():
    from sentence_transformers import SentenceTransformer

    encoder = SentenceTransformer(
        MODEL, revision=REVISION, device="cpu", local_files_only=True, trust_remote_code=False
    )
    return encoder


@lru_cache(maxsize=4)
def approved_vectors(documents, model, revision):
    index = load_encoder().encode(list(documents), normalize_embeddings=True)
    if index.shape != (len(documents), 384):
        raise ValueError("Unexpected embedding dimensions")
    return index


def document(article):
    return "\n".join(article[field] for field in ("question", "title", "answer"))


def search(articles, questions):
    encoder = load_encoder()
    keys = list(articles)
    documents = [document(a) for a in articles.values()]
    index = approved_vectors(tuple(documents), MODEL, REVISION)
    queries = encoder.encode([PREFIX + q for q in questions], normalize_embeddings=True)
    return [[keys[i] for i in row.argsort()[::-1][:3]] for row in queries @ index.T]


def retrieve_many(articles, questions):
    """Encode related clauses together while retaining separate ranked evidence."""
    if os.getenv("USE_PGVECTOR") == "true":
        from app.knowledge.index import nearest

        return [nearest(articles, question) for question in questions], "pgvector"
    if os.getenv("USE_EMBEDDINGS") == "true":
        return search(articles, questions), MODEL
    return [list(articles) for _ in questions], "approved catalog"


def retrieve(articles, question):
    groups, method = retrieve_many(articles, [question])
    return groups[0], method
