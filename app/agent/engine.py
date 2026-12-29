"""LangGraph routes one sanitized turn. The worker retains the publication lease."""

import os
from time import perf_counter
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt

from app.agent.checkpoints import pause
from app.agent import context, manual, memory
from app.agent.policy import triage
from app.agent.telemetry import span
from app.agent.verification import check
from app.agent.planner import dispatch
from app.agent.plan_execution import store
from app.knowledge.catalog import approved_block, catalog, public_articles, version
from app.knowledge.retrieval import retrieve_many
from app.llm.gateway import generate


class TurnState(TypedDict, total=False):
    turn: dict
    trace: dict
    branch: str
    source: str
    queries: tuple[tuple[str, str], ...]
    evidence: dict
    proposal: dict
    result: dict
    human_reply: str


def finish(state, reason, reply="", source="", draft=""):
    return {"result": dict(state=state, reason=reason, reply=reply, source=source, draft=draft)}


def route(s):
    t = s["turn"]
    public = public_articles(catalog())
    decision = triage(t["question"], t, public, prior=t["ownership"])
    reason = decision.reason
    if not decision.requests:
        t, reason = memory.follow_up(t, reason, s["trace"])
    s["trace"].update(intent=reason, similarity=decision.similarity)
    planned = dispatch(s["turn"], decision, s["trace"])
    if planned:
        return planned
    if decision.route == "recap":
        from app.agent.recap import respond

        return {"result": respond(t, s["trace"])}
    if decision.route == "bundle":
        return {
            "branch": "faq",
            "source": "+".join(key for _, key in decision.requests),
            "queries": decision.requests,
        }
    if decision.route == "candidate":
        return {"branch": "faq", "source": reason}
    if decision.route == "clarify":
        s["trace"]["template"] = "clarify"
        return finish("published", reason, decision.reply)
    if reason == "uncertain" and len(t["question"]) <= 400:
        return {"branch": "manuals", "turn": t}
    return finish(decision.route, reason)


def faq(s):
    public = public_articles(catalog())
    source = s["source"]
    block = approved_block(source, public)
    if not block:
        return finish("review", "missing_evidence")
    trace = s["trace"]
    requests = s.get("queries", ((s["turn"]["question"], source),))
    groups, trace["retrieval"] = retrieve_many(public, [q for q, _ in requests])
    trace["retrieved"] = [key for hits in groups for key in hits]
    if len(groups) != len(requests) or any(
        expected not in hits for (_, expected), hits in zip(requests, groups, strict=True)
    ):
        return finish("review", "missing_evidence")
    return {"evidence": {source: dict(block, version=version(block))}}


def manuals(s):
    best = manual.retrieve(s["turn"]["question"], s["trace"])
    if not best:
        return finish("review", "insufficient_relevance")
    return {
        "source": best["id"],
        "evidence": {best["id"]: {k: best[k] for k in ("title", "answer", "version")}},
    }


def draft(s):
    question = s["turn"]["question"]
    if s["branch"] == "manuals":
        question = context.public_topic(s["source"], s["evidence"][s["source"]])
    proposal, meta = generate(question, s["evidence"], s["source"])
    s["trace"].update(meta)
    local = s["trace"].get("answerability", {})
    if local.get("status") == "local":
        for field in ("input_tokens", "tokens"):
            s["trace"][field] = local[field]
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
    reply = proposal["draft"]
    if s["branch"] == "manuals":
        reply = manual.response(s["source"], reply, s["trace"])
    return finish("published", "approved", reply=reply, source=s["source"])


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
    out = graph.invoke({"turn": safe, "trace": {"policy": "v8", "workflow": "langgraph"}}, config)
    trace = out["trace"]
    result = {"source": "", "reply": "", "draft": "", **out["result"], "trace": trace}
    if out.get("__interrupt__"):
        result["checkpoint"] = pause(saver, config)
        trace["interrupted"] = True
    trace["elapsed_ms"] = round((perf_counter() - start) * 1000, 2)
    return result
