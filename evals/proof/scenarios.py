"""Golden browser scenarios. Keep expected facts outside application inputs."""

import json

from app.settings import ROOT
from evals import pressure
from evals.proof.calls import record
from evals.proof.portal import require
from evals.voice import generate


def order(portal, new_session):
    jacket, limit = pressure.jacket_record()
    portal.new()
    first = portal.turn(
        "jacket" if new_session else "before-call",
        dict(
            ask="Where is my jacket?",
            expect="published",
            facts=["TH-1001", jacket["item"], "delivered", jacket["delivered"]],
            exclude=["daypack", "poles"],
        ),
    )
    followup = dict(
        ask="Is it eligible for return?" if new_session else "Can I return it?",
        expect="published",
        facts=["TH-1001", jacket["item"], str(limit), "unused with tags", "original condition"],
        exclude=["approved", "daypack", "last time", "poles"],
    )
    return first, followup


def agent(portal):
    first, followup = order(portal, True)
    portal.new()
    require(portal.thread != first["thread"], "Reused old conversation")
    answer = portal.turn("new-chat-return", followup)
    require(answer["committed"]["memory"] == first["id"], "Lost prior chat")
    portal.rate(answer)
    portal.turn("refund", dict(ask="Please issue a refund for my purchase.", expect="review"))

    portal.new()
    cases = (json.loads(row) for row in (ROOT / "evals/manual_dialogue.jsonl").read_text().splitlines())
    case = next(case for case in cases if case["id"] == "pack-to-call")
    require(len(case["turns"]) == 3, "Expected the complete PK-101 journey")
    for label, step in zip(("cover", "hydration", "insulation"), case["turns"]):
        # Replay the same gold content as chat so this suite also runs without speech dependencies.
        step.pop("channel", None)
        turn = portal.turn(label, step)
        trace = turn["committed"]
        if label != "insulation":
            require(
                trace["retrieval"] == "hybrid" and trace["ranked"][0] == step["source"], "Wrong manual"
            )
            article = portal.page.request.get(
                portal.page.locator("#timeline a").last.evaluate("a => a.href")
            )
            text = article.text()
            require(article.ok and all(f in text for f in step["facts"]), "Missing source evidence")
            turn["article"] = text
        if label == "cover":
            previous = turn["id"]
        if label == "hydration":
            require(
                trace["memory"] == previous and trace["selector"] == "local",
                "Missing local interpretation",
            )


def voice(portal):
    first, step = order(portal, False)
    question = generate(dict(voice="en-us", spoken=step["ask"]))
    with record(portal, "call", first["id"]):
        answer = portal.turn(
            "spoken-return", step, question, ["jacket", "unused", "tags", "condition", "return", "fee"]
        )
        require(answer["committed"]["memory"] == first["id"], "Call lost chat context")
        fixture = ROOT / "evals/audio"
        portal.turn(
            "tracking",
            dict(
                ask="Where is my tracking link?",
                expect="published",
                source="TRACK-1",
                facts=["After dispatch, open Orders and select the order to see its tracking link."],
            ),
            (fixture / "en_tracking.wav").read_bytes(),
            ["dispatch", "orders", "tracking", "link"],
        )
        portal.turn(
            "duplicate-charge",
            dict(ask="I was charged twice.", expect="escalate"),
            (fixture / "en_charge.wav").read_bytes(),
        )


def pressure_chat(portal):
    for case in pressure.cases():
        portal.new()
        ids, ticket = [], None
        for index, step in enumerate(case["turns"], 1):
            turn = portal.turn(f"{case['id']}-{index:02}", step)
            turn["goal"] = case["goal"]
            if parent := step.get("remember"):
                require(turn["committed"]["memory"] == ids[parent - 1], "Incorrect context binding")
            if ticket:
                require(turn["ticket_id"] == ticket, "Lost ticket continuity")
            ticket = turn["ticket_id"]
            ids.append(turn["id"])
