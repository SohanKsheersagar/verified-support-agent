"""A route may become stricter after evidence checks. A model cannot grant approval."""

import hashlib
import json
import os
from time import perf_counter

from app.db import ROOT
from app.gemini import generate
from app.policy import APPROVED, decide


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
    return bool(
        article
        and source in APPROVED
        and version(article) == approved().get(source) == trace.get("version")
    )


def retrieve(articles, question):
    if os.getenv("USE_PGVECTOR") == "true":
        from app.index import nearest

        return nearest(articles, question), "pgvector"
    if os.getenv("USE_EMBEDDINGS", "false") == "true":
        from app.retrieval import search

        return search(articles, [question])[0], "BGE small"
    words = set(question.lower().strip("?.!").split())

    def overlap(key):
        return len(words.intersection(articles[key]["question"].lower().strip("?.!").split()))

    return sorted(articles, key=overlap, reverse=True)[:3], "keyword"


def evaluate(turn):
    start = perf_counter()
    trace = {"policy": "v1"}

    def elapsed():
        return round((perf_counter() - start) * 1000, 2)

    def finish(state, reason, reply="", source="", draft=""):
        trace["elapsed_ms"] = elapsed()
        return dict(state=state, reason=reason, reply=reply, source=source, draft=draft, trace=trace)

    question = turn["question"]
    articles = catalog()
    route = decide(question, turn, articles, list(articles), prior=turn["ownership"])
    trace["triage_ms"] = elapsed()
    if route.route == "clarify":
        trace["template"] = "clarify"
        return finish("published", route.reason, route.reply)
    if route.route != "send" and route.reason != "unclassified":
        return finish(route.route, route.reason)

    versions = approved()
    public = {k: a for k, a in articles.items() if k in APPROVED and version(a) == versions.get(k)}
    if not public:
        return finish("review", "no_approved_evidence")
    hits, method = retrieve(public, question)
    evidence = {k: dict(public[k], version=version(public[k])) for k in hits}
    trace.update(retrieved=hits, retrieval=method, retrieval_ms=round(elapsed() - trace["triage_ms"], 2))
    if route.route == "send" and route.reason not in hits:
        return finish("review", "missing_evidence")
    if os.getenv("GEMINI_ENABLED") == "true":
        before = elapsed()
        proposal, meta = generate(question, evidence)
        trace.update(meta, draft_ms=round(elapsed() - before, 2))
        if "error" in meta:
            return finish("review", meta["error"])
    elif route.route == "send":
        proposal = dict(
            answerable=True,
            source=route.reason,
            version=evidence[route.reason]["version"],
            draft=route.reply,
            quote=route.reply,
        )
        trace["model"] = "approved FAQ"
    else:
        return finish("review", route.reason)

    source = proposal.get("source")
    draft = proposal.get("draft")
    if not isinstance(draft, str) or not isinstance(source, str):
        return finish("review", "invalid_output")
    article = evidence.get(source)
    valid = bool(
        article
        and proposal.get("answerable") is True
        and proposal.get("version") == article["version"]
        and proposal.get("quote") == draft == article["answer"]
        and draft.strip()
    )
    trace["verified"] = valid
    if article:
        trace["evidence"] = {"id": source, "version": article["version"], "answer": article["answer"]}
    if not valid:
        return finish("review", "unsupported", draft=draft[:2000])
    trace["version"] = article["version"]
    if route.route != "send" or route.reason != source:
        return finish("review", "relevance_review", draft=draft)
    if os.getenv("AUTO_REPLY") != "true":
        return finish("review", "approval_required", draft=draft)
    return finish("published", "approved", reply=draft, source=source)
