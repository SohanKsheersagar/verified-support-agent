import hashlib
import json
from app.settings import ROOT


def version(article):
    return hashlib.sha256(json.dumps(article, sort_keys=True).encode()).hexdigest()


def catalog():
    return json.loads((ROOT / "data/articles.json").read_text())


def approved():
    return json.loads((ROOT / "data/approved.json").read_text())


def current(source, trace, reply=None):
    if not source:
        return trace.get("template") == "clarify"
    article = approved_block(source, public_articles(catalog()))
    return bool(
        article
        and version(article) == trace.get("version")
        and (reply is None or article["answer"] == reply)
    )


def public_articles(articles):
    versions = approved()
    return {key: item for key, item in articles.items() if version(item) == versions.get(key)}


CONVERSATION_SOURCES = {"WELCOME", "SCOPE", "THANKS"}
RETURN_SOURCES = {"WINDOW", "FINAL", "INSPECT", "RET-1", "AMOUNT", "SPLIT", "REGION"}


def approved_block(source, public):
    """An ordered bundle binds every component's identity, wording and approval."""
    if source in public:
        return public[source]
    ids = source.split("+")
    if not (2 <= len(ids) <= 3 and len(set(ids)) == len(ids) and set(ids) <= RETURN_SOURCES):
        return None
    if any(key not in public for key in ids):
        return None
    return {
        "title": " · ".join(public[key]["title"] for key in ids),
        "question": " ".join(public[key]["question"] for key in ids),
        "answer": "\n\n".join(public[key]["answer"] for key in ids),
        "versions": {key: version(public[key]) for key in ids},
    }
