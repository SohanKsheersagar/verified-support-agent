"""LangGraph routes one sanitized turn. The worker retains the publication lease."""

import os
from time import perf_counter
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from app.agent.checkpoints import pause
from app.agent import context, memory
from app.agent.policy import triage
from app.agent.telemetry import span
from app.agent.verification import check
from app.commerce.lookup import LOOKUPS, lookup
from app.knowledge.catalog import catalog, public_articles, version
from app.knowledge.retrieval import retrieve
from app.llm.gateway import generate
from app.storage.db import transaction


class TurnState(TypedDict, total=False):
    turn: dict
    trace: dict
    branch: str
    source: str
    evidence: dict
    proposal: dict
    result: dict
    human_reply: str


def finish(state, reason, reply="", source="", draft=""):
    return {"result": dict(state=state, reason=reason, reply=reply, source=source, draft=draft)}


def route(s):
    t = s["turn"]
    decision = triage(t["question"], t, public_articles(catalog()), prior=t["ownership"])
    t, reason = memory.follow_up(t, decision.reason, s["trace"])
    s["trace"].update(intent=reason, similarity=decision.similarity)
    if reason in ("uncertain", "missing_detail") and all(
        t.get(k) for k in ("thread_id", "customer_id", "created")
    ) and "memory" not in s["trace"] and len(t["question"]) <= 400:
        from app.agent.investigation import investigate

        result = investigate(t, s["trace"])
        if result:
            return {"result": result}
    if reason in LOOKUPS and t.get("customer_id"):
        return {"branch": "store", "turn": t}
    if decision.route == "candidate":
        return {"branch": "faq", "source": reason}
    if decision.route == "clarify":
        s["trace"]["template"] = "clarify"
        return finish("published", reason, decision.reply)
    if reason == "uncertain" and len(t["question"]) <= 400:
        return {"branch": "manuals", "turn": t}
    return finish(decision.route, reason)


def store(s):
    t, trace = s["turn"], s["trace"]
    with transaction() as db:
        record = lookup(db, t["customer_id"], t["question"], trace["intent"])
    trace.update(lookup=record.model_dump(), provider="store", input_tokens=0, verified=True)
    if record.intent == "refund_status" and record.failed_refund:
        return finish("review", "failed_refund", draft=record.answer)
    if record.intent == "return_check" and record.records and not record.policy_wording:
        trace["verified"] = False
        return finish("review", "missing_evidence")
    if os.getenv("AUTO_REPLY") != "true":
        return finish("review", "approval_required", draft=record.answer)
    return finish("published", record.intent, reply=record.answer)


def faq(s):
    public = public_articles(catalog())
    hits, method = retrieve(public, s["turn"]["question"])
    s["trace"].update(retrieved=hits, retrieval=method)
    if s["source"] not in hits:
        return finish("review", "missing_evidence")
    return {"evidence": {key: dict(public[key], version=version(public[key])) for key in hits}}


def manuals(s):
    from app.knowledge.hybrid import search

    result = search(s["turn"]["question"])
    hits = result["hits"]
    s["trace"].update(
        retrieval="hybrid",
        corpus=result.get("corpus"),
        accepted=result["accepted"],
        margin=result.get("margin"),
        retrieved=[h["id"] for h in hits[:5]],
        ranking=[{k: h[k] for k in ("id", "score", "topic", "similarity")} for h in hits[:5]],
        candidates={k: result[k][:5] for k in ("dense", "lexical", "fused")},
    )
    if not hits or not result["accepted"]:
        return finish("review", "insufficient_relevance")
    best = hits[0]
    s["trace"]["covered"] = context.sufficient(s["turn"]["question"], best, s["trace"])
    s["trace"]["manual_backend"] = "pgvector" if os.getenv("MANUAL_PGVECTOR") == "true" else "memory"
    return {
        "source": best["id"],
        "evidence": {best["id"]: {k: best[k] for k in ("title", "answer", "version")}},
    }


def draft(s):
    question = s["turn"]["question"]
    if s["branch"] == "manuals":
        # Keep raw user instructions and personal details out of provider prompts.
        question = context.public_topic(s["source"], s["evidence"][s["source"]])
    proposal, meta = generate(question, s["evidence"], s["source"])
    s["trace"].update(meta)
    if "error" in meta:
        return finish("review", meta["error"])
    if meta.get("provider") != "offline":
        s["trace"]["llm_answer"] = proposal.get("draft")
    return {"proposal": proposal}


def verify(s):
    proposal = s["proposal"]
    problem = check(proposal, s["evidence"], s["source"], s["trace"])
    if os.getenv("NLI_SHADOW") == "true":
        context.shadow(s["trace"], s["evidence"][s["source"]], proposal)
    if problem:
        text = proposal.get("draft")
        return finish("review", problem, draft=text[:2000] if isinstance(text, str) else "")
    if s["branch"] == "manuals" and not s["trace"]["covered"]:
        return finish("review", "answerability_review", draft=proposal["draft"])
    if os.getenv("AUTO_REPLY") != "true" or (
        s["branch"] == "manuals" and os.getenv("AUTO_MANUALS") != "true"
    ):
        return finish("review", "approval_required", draft=proposal["draft"])
    return finish("published", "approved", reply=proposal["draft"], source=s["source"])


def human(s):
    return {"human_reply": interrupt({"reason": s["result"]["reason"]})}


def timed(name, node):
    def run(state):
        start = perf_counter()
        trace = dict(state["trace"])
        with span(name) as stage:
            result = node({**state, "trace": trace})
            if stage and "accepted" in trace:
                stage.set_attribute("support.retrieval.accepted", trace["accepted"])
        trace[name + "_ms"] = round((perf_counter() - start) * 1000, 2)
        trace["path"] = [*trace.get("path", []), name]
        return {**result, "trace": trace}

    return run


def next_node(s):
    if "result" in s:
        return END if s["result"]["state"] == "published" else "human"
    if "proposal" in s:
        return "verify"
    return "draft" if "evidence" in s else s["branch"]


workflow = StateGraph(TurnState)
for node in (route, store, faq, manuals, draft, verify):
    workflow.add_node(node.__name__, timed(node.__name__, node))
    workflow.add_conditional_edges(node.__name__, next_node)
workflow.add_edge(START, "route")
workflow.add_node("human", human)
workflow.add_edge("human", END)


def evaluate(turn):
    start = perf_counter()
    config = {"configurable": {"thread_id": turn.get("id") or uuid4().hex}}
    saver = InMemorySaver()
    graph = workflow.compile(checkpointer=saver)
    safe = {
        k: turn[k]
        for k in ("question", "tier", "ownership", "customer_id", "thread_id", "created")
        if k in turn
    }
    out = graph.invoke({"turn": safe, "trace": {"policy": "v4", "workflow": "langgraph"}}, config)
    trace = out["trace"]
    result = dict(out["result"], trace=trace)
    if out.get("__interrupt__"):
        result["checkpoint"] = pause(saver, config)
        trace["interrupted"] = True
    trace["elapsed_ms"] = round((perf_counter() - start) * 1000, 2)
    return result
