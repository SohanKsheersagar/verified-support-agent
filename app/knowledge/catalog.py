import hashlib
import json
from app.settings import ROOT


def version(article):
    return hashlib.sha256(json.dumps(article, sort_keys=True).encode()).hexdigest()


def catalog():
    return json.loads((ROOT / "data/articles.json").read_text())


def approved():
    return json.loads((ROOT / "data/approved.json").read_text())


def current(source, trace):
    if not source:
        return trace.get("template") == "clarify"
    article = catalog().get(source)
    return bool(article and version(article) == approved().get(source) == trace.get("version"))


def public_articles(articles):
    versions = approved()
    return {key: item for key, item in articles.items() if version(item) == versions.get(key)}
