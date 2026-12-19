"""Orchestrate one support turn. Providers cannot change its policy decision."""

import os
from time import perf_counter

from app.agent.policy import triage
from app.agent.verification import check
from app.knowledge.catalog import catalog, public_articles, version
from app.knowledge.retrieval import retrieve
from app.llm.gateway import generate


def evaluate(turn):
    start = perf_counter()
    trace = {"policy": "v2"}

    def elapsed():
        return round((perf_counter() - start) * 1000, 2)

    def finish(state, reason, reply="", source="", draft=""):
        trace["elapsed_ms"] = elapsed()
        return dict(state=state, reason=reason, reply=reply, source=source, draft=draft, trace=trace)

    question = turn["question"]
    public = public_articles(catalog())
    route = triage(question, turn, public, prior=turn["ownership"])
    trace.update(triage_ms=elapsed(), intent=route.reason, similarity=route.similarity)
    if route.route == "clarify":
        trace["template"] = "clarify"
        return finish("published", route.reason, route.reply)
    if route.route != "candidate":
        return finish(route.route, route.reason)

    hits, method = retrieve(public, question)
    evidence = {key: dict(public[key], version=version(public[key])) for key in hits}
    trace.update(retrieved=hits, retrieval=method, retrieval_ms=round(elapsed() - trace["triage_ms"], 2))
    if route.reason not in evidence:
        return finish("review", "missing_evidence")

    before = elapsed()
    proposal, meta = generate(question, evidence, route.reason)
    trace.update(meta, draft_ms=round(elapsed() - before, 2))
    if "error" in meta:
        return finish("review", meta["error"])
    problem = check(proposal, evidence, route.reason, trace)
    if problem:
        draft = proposal.get("draft")
        return finish("review", problem, draft=draft[:2000] if isinstance(draft, str) else "")
    if os.getenv("AUTO_REPLY") != "true":
        return finish("review", "approval_required", draft=proposal["draft"])
    return finish("published", "approved", reply=proposal["draft"], source=route.reason)
