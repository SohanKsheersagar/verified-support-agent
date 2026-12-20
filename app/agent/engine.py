"""Orchestrate one support turn. Providers cannot change its policy decision."""

import os
from time import perf_counter

from app.agent.policy import triage
from app.commerce.lookup import LOOKUPS, lookup
from app.storage.db import transaction
from app.agent.verification import check
from app.knowledge.catalog import catalog, public_articles, version
from app.knowledge.retrieval import retrieve
from app.llm.gateway import generate


def evaluate(turn):
    start = perf_counter()
    trace = {"policy": "v3"}

    def elapsed():
        return round((perf_counter() - start) * 1000, 2)

    def finish(state, reason, reply="", source="", draft=""):
        trace["elapsed_ms"] = elapsed()
        return dict(state=state, reason=reason, reply=reply, source=source, draft=draft, trace=trace)

    question = turn["question"]
    public = public_articles(catalog())
    route = triage(question, turn, public, prior=turn["ownership"])
    trace.update(triage_ms=elapsed(), intent=route.reason, similarity=route.similarity)
    if route.reason in LOOKUPS and turn.get("customer_id"):
        with transaction() as db:
            record = lookup(db, turn["customer_id"], question, route.reason)
        trace.update(lookup=record.model_dump(), provider="store", input_tokens=0, verified=True)
        if record.intent == "refund_status" and record.failed_refund:
            return finish("review", "failed_refund", draft=record.answer)
        if record.intent == "return_check" and record.records and not record.policy_wording:
            trace["verified"] = False
            return finish("review", "missing_evidence")
        if os.getenv("AUTO_REPLY") != "true":
            return finish("review", "approval_required", draft=record.answer)
        return finish("published", route.reason, reply=record.answer)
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
    if meta.get("provider") != "offline":
        trace["llm_answer"] = proposal.get("draft")
    problem = check(proposal, evidence, route.reason, trace)
    if problem:
        draft = proposal.get("draft")
        return finish("review", problem, draft=draft[:2000] if isinstance(draft, str) else "")
    if os.getenv("AUTO_REPLY") != "true":
        return finish("review", "approval_required", draft=proposal["draft"])
    return finish("published", "approved", reply=proposal["draft"], source=route.reason)
