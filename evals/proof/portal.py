"""Drive the visible customer controls. Compare the screen with owned history and committed decisions."""

import json
from urllib.parse import quote

from app.settings import ROOT
from app.llm.local import server as selector
from app.speech.worker import english
from app.storage.db import transaction
from evals.browser_session import say
from evals.journeys import grade


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


def doctor(page, url, manual, voice):
    def get(path):
        response = page.request.get(url + path)
        require(response.ok, f"{path} returned HTTP {response.status}")
        return response

    require(page.url == url and get("ready").json()["ready"], "Worker or loopback URL unavailable")
    require(get("me").json()["id"] == "C01" and get("threads").json() == [], "Expected fresh C01")
    require(get("customer.js").body() == (ROOT / "ui/customer.js").read_bytes(), "Wrong UI build")
    require(page.locator("#newThread").is_visible(), "Customer controls unavailable")
    if manual:
        require(selector.process and selector.process.poll() is None, "Local manual model unavailable")
    return dict(
        origin=url,
        customer="C01",
        empty=True,
        worker=True,
        ui_matches_checkout=True,
        manual=manual,
        recognizer=english().task if voice else None,
    )


def committed(thread, row):
    with transaction() as db:
        record = db.one(
            """SELECT t.state,t.trace,t.revision,h.ownership,s.priority
               FROM turns t JOIN threads h ON h.id=t.thread_id
               LEFT JOIN ticket_turns m ON m.turn_id=t.id
               LEFT JOIN support_tickets s ON s.id=m.ticket_id AND s.thread_id=h.id AND s.closed IS NULL
               WHERE t.id=? AND h.id=? AND h.customer_id='C01'""",
            (row["id"], thread),
        )
    require(
        record and record["state"] == row["state"] and record["revision"] == 1, "Wrong committed turn"
    )
    trace = json.loads(record.pop("trace"))
    decision = trace["decision"]
    require(decision["state"] == row["state"] and decision["turn_id"] == row["id"], "Decision mismatch")
    if row["state"] == "published":
        require(decision["verified"] and decision["answer"] == row["reply"], "Unverified answer")
        require(not record["ownership"] and not row["ticket_id"], "Published on staff thread")
    else:
        expected = "urgent" if row["state"] == "escalate" else "standard"
        require(record["ownership"] == row["state"] and record["priority"] == expected, "Wrong ticket")
        require(not decision["answer"] and trace["ticket_id"] == row["ticket_id"], "Handoff mismatch")
    return dict(
        **record,
        verified=decision["verified"],
        memory=trace.get("memory", {}).get("from_turn"),
        retrieval=trace.get("retrieval"),
        ranked=trace.get("retrieved", [])[:3],
        selector=trace.get("answerability", {}).get("status"),
    )


class Portal:
    def __init__(self, page, folder, report):
        self.page, self.folder, self.report = page, folder, report

    def shot(self, action):
        shots = self.report["screens"]
        name = f"{len(shots)+1:02}-{action}.png"
        self.page.screenshot(path=self.folder / name, full_page=True)
        shots.append(name)

    def new(self):
        with self.page.expect_response(
            lambda r: r.url.endswith("/threads") and r.request.method == "POST"
        ) as response:
            self.page.locator("#newThread").click()
        self.thread = response.value.json()["id"]
        self.page.locator("#threadRef").filter(has_text=self.thread).wait_for()
        self.page.locator("#send:enabled").wait_for()
        self.count = 0

    def turn(self, label, step, audio=None, audible=()):
        page = self.page
        channel = "voice" if audio else "text"
        entry = dict(
            label=label, thread=self.thread, channel=channel, audible=audible, ask=step["ask"], gold=step
        )
        self.report["turns"].append(entry)
        print(label, flush=True)
        if audio:
            entry["start_ms"] = round(page.evaluate("proofTime()"))
            say(page, audio)
        else:
            page.locator("#message").fill(step["ask"])
            self.shot(label + "-ask")
            page.locator("#send").click()
        reply = page.locator("#timeline .message:not(.outgoing)").nth(self.count)
        reply.locator("p:not(:has-text('Working on your message'))").first.wait_for()
        if audio and reply.locator("button").count():
            page.locator("#voiceStatus").filter(has_text="Speaking").wait_for()
        self.shot(label + "-result")
        self.count += 1
        history = page.request.get(page.url + "threads/" + self.thread).json()
        require(len(history) == self.count == page.locator(".outgoing").count(), "Missing or extra turn")
        row = history[-1]
        entry.update(row)
        entry["committed"] = committed(self.thread, row)
        errors = list(grade(step, row))
        require(not errors, f"{label} failed gold checks {errors}")
        require(
            row["channel"] == channel
            and row["question"].casefold().rstrip("?.") == step["ask"].casefold().rstrip("?."),
            "Wrong utterance or channel",
        )
        require(page.locator(".outgoing p").last.text_content() == row["question"], "Wrong UI question")
        if row["reply"]:
            require(reply.locator("p").first.text_content() == row["reply"], "Wrong UI reply")
        else:
            require(reply.locator("strong").text_content() == row["ticket_id"], "Case absent in UI")
            status = "priority review" if row["state"] == "escalate" else "passed your question"
            require(
                status in reply.text_content() and not reply.locator("a,button").count(), "Unsafe handoff"
            )
        if row["source"]:
            link = reply.locator("a")
            require(
                link.text_content() == "Source · " + row["source"]
                and link.get_attribute("href") == "/articles/" + quote(row["source"], safe=""),
                "Wrong citation",
            )
        if audio and step.get("interrupt"):
            require(page.evaluate("waitForSpeech()"), "No sustained speech to interrupt")
            require("Speaking" in page.locator("#voiceStatus").text_content(), "Reply already finished")
        elif audio and row["reply"]:
            page.locator("#voiceStatus").filter(has_text="Listening").wait_for()
            require(page.locator("#voiceStatus").text_content() == "Listening…", "Playback failed")
        return entry

    def rate(self, turn):
        button = self.page.get_by_role("button", name="Helpful", exact=True).last
        button.click()
        self.page.locator('#timeline button[aria-pressed="true"]').filter(has_text="Helpful").wait_for()
        with transaction() as db:
            ratings = db.all("SELECT rating FROM reply_feedback WHERE turn_id=?", (turn["id"],))
        require(ratings == [{"rating": "helpful"}], "Feedback did not persist")
        turn["rating"] = "helpful"
        self.shot("helpful")
