"""Exact cosine search over a tiny local collection of public articles."""

from functools import lru_cache
from sentence_transformers import SentenceTransformer

MODEL = "BAAI/bge-small-en-v1.5"
REVISION = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def load_encoder():
    encoder = SentenceTransformer(
        MODEL, revision=REVISION, device="cpu", local_files_only=True, trust_remote_code=False
    )
    return encoder


def search(articles, questions):
    encoder = load_encoder()
    keys = list(articles)
    documents = [a["title"] + "\n" + a["answer"] for a in articles.values()]
    index = encoder.encode(documents, normalize_embeddings=True)
    if index.shape[1] != 384:
        raise ValueError("Unexpected embedding dimensions")
    queries = encoder.encode([PREFIX + q for q in questions], normalize_embeddings=True)
    return [[keys[i] for i in row.argsort()[::-1][:3]] for row in queries @ index.T]
