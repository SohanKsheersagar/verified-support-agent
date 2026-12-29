"""Golden browser scenarios. Keep expected facts outside application inputs."""

import json
from datetime import date, timedelta

from app.commerce.store import lines
from app.settings import ROOT
from app.storage.db import transaction
from evals.proof.audio import listen, save
from evals.proof.portal import require
from evals.voice import generate


def order(portal, new_session):
    with transaction() as db:
        (jacket,) = lines(db, "C01", line_id="TH-1001-1")
    require(
        jacket["membership"] == "Standard"
        and jacket["item"] == "Alpine rain jacket"
        and jacket["status"] == "Delivered",
        "Need C01's delivered Standard jacket",
    )
    limit = date.fromisoformat(jacket["delivered"]) + timedelta(days=30)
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
    page = portal.page
    first, step = order(portal, False)
    question = generate(dict(voice="en-us", spoken=step["ask"]))
    playback = {}

    def observed(response):
        if response.url.startswith(page.url + "voice/play/") and response.ok:
            key = response.url.split("/")[-1].split("?")[0]
            playback.setdefault(key, []).append(response.status)

    page.on("response", observed)
    page.locator("#call").click()
    page.locator("#voiceStatus").filter(has_text="Listening").wait_for()
    require(page.evaluate("window.micTrack?.readyState === 'live' && !!window.say"), "No synthetic mic")
    portal.shot("listening")
    page.evaluate("beginCallProof()")
    answer = portal.turn(
        "spoken-return", step, question, ["jacket", "unused", "tags", "condition", "return", "fee"]
    )
    require(answer["committed"]["memory"] == first["id"], "Call lost chat context")
    fixture = ROOT / "evals/audio"
    tracking = portal.turn(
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
    charge = portal.turn(
        "duplicate-charge",
        dict(ask="I was charged twice.", expect="escalate"),
        (fixture / "en_charge.wav").read_bytes(),
    )
    require(
        page.locator("#call").get_attribute("aria-pressed") == "false"
        and page.evaluate("window.micTrack.readyState") == "ended",
        "Microphone still live",
    )
    page.remove_listener("response", observed)
    portal.report["playback_http"] = playback
    require(
        answer["id"] in playback
        and tracking["id"] in playback
        and set(playback) <= {first["id"], answer["id"], tracking["id"]},
        "Unexpected playback authorization",
    )
    portal.report["mic_stopped"] = True
    path = portal.folder / "call.wav"
    save(path, page.evaluate("endCallProof()"))
    portal.report["duration_s"] = listen(path, [answer, tracking, charge])
