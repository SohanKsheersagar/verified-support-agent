"""Local Chrome test with a synthetic microphone, real offline speech and a temporary store."""

import argparse
import os

from app.settings import ROOT
from evals.voice import generate
from evals.browser_session import launch, login, say
from evals.call_timing import INSTRUMENT, Timings


def run(page, url, password, timings):
    login(page, url, password, INSTRUMENT)
    page.locator("#newThread").click()
    page.locator("#message").fill("Hi")
    page.evaluate("""() => {
        document.querySelector('#compose').addEventListener('submit',()=>window.sent=performance.now());
        new MutationObserver(()=>{
            if (!window.greeted && document.querySelector('#timeline a')) window.greeted=performance.now();
        }).observe(document.querySelector('#timeline'),{childList:true});
        new MutationObserver(()=>{
            if (document.querySelector('#voiceStatus').textContent.includes('Speaking')) {
                window.started=performance.now();
            }
        }).observe(document.querySelector('#voiceStatus'),{childList:true});
    }""")
    page.locator("#send").click()
    page.get_by_text("Source · WELCOME").wait_for()
    timings.add("chat", total=page.evaluate("window.greeted-window.sent"))
    assert page.evaluate("() => navigator.mediaDevices.getUserMedia.toString().includes('window.say')")
    page.locator("#message").fill("Where is my jacket?")
    page.locator("#send").click()
    page.locator("#timeline").get_by_text("rain jacket was delivered", exact=False).wait_for()
    page.locator("#call").click()
    page.locator("#voiceStatus").filter(has_text="Listening").wait_for()
    end = say(page, generate({"voice": "en-us", "spoken": "Can I return it?"}))
    page.locator("#voiceStatus").filter(has_text="Speaking").wait_for()
    timings.speech(page, "order", end)
    answer = page.locator("#timeline .message").last.text_content()
    assert "Alpine rain jacket" in answer and "unused with tags" in answer and "daypack" not in answer
    # Interrupt a personal reply while Kokoro is generating a later sentence.
    assert page.evaluate("window.micTrack.readyState") == "live"
    for attempt in ("first", "repeat"):
        end = say(page, (ROOT / "evals/audio/en_tracking.wav").read_bytes())
        page.locator("#voiceStatus").filter(has_text="Speaking").wait_for()
        timings.speech(page, attempt, end)
        page.get_by_text("Source · TRACK-1").last.wait_for()
        if attempt == "first":
            page.locator("#voiceStatus").filter(has_text="Listening").wait_for()
    say(page, (ROOT / "evals/audio/en_charge.wav").read_bytes())
    page.get_by_text("priority review", exact=False).wait_for()
    assert page.locator("#call").get_attribute("aria-pressed") == "false"
    assert page.locator(".outgoing").count() == 6
    assert page.evaluate("window.micTrack.readyState") == "ended"
    if os.getenv("MANUAL_REASONER") == "local":
        page.locator("#newThread").click()
        page.locator("#timeline .outgoing").first.wait_for(state="detached")
        page.locator("#message").fill("Which rain cover fits PK-101?")
        page.locator("#send").click()
        page.get_by_text("Source · PK-101#compatibility").wait_for()
        page.locator("#call").click()
        page.locator("#voiceStatus").filter(has_text="Listening").wait_for()
        end = say(
            page, generate({"voice": "en-us", "spoken": "What size hydration bladder can I put in it?"})
        )
        page.locator("#voiceStatus").filter(has_text="Speaking").wait_for()
        timings.speech(page, "manual", end)
        reply = page.locator("#timeline .message").last.text_content()
        assert "1 L reservoir" in reply and "Cloud C12" not in reply
        assert page.get_by_text("Source · PK-101#compatibility").count() == 2
        page.locator("#call").click()
        assert page.evaluate("window.micTrack.readyState") == "ended"
    # No chat opener or browser buffer in this new thread. Measure fresh personal synthesis.
    page.locator("#newThread").click()
    page.locator("#timeline .outgoing").first.wait_for(state="detached")
    page.locator("#call").click()
    page.locator("#voiceStatus").filter(has_text="Listening").wait_for()
    end = say(page, generate({"voice": "en-us", "spoken": "Where is my jacket?"}))
    page.locator("#voiceStatus").filter(has_text="Speaking").wait_for()
    timings.speech(page, "fresh_order", end)
    assert not page.evaluate("window.reused")
    assert "rain jacket was delivered" in page.locator("#timeline .message").last.text_content()
    page.locator("#call").click()
    assert page.evaluate("window.micTrack.readyState") == "ended"
    page.evaluate("() => { navigator.mediaDevices.getUserMedia = async () => {throw Error()} }")
    page.locator("#newThread").click()
    page.locator("#timeline .outgoing").first.wait_for(state="detached")
    page.locator("#send:enabled").wait_for()
    page.locator("#call").click()
    page.locator("#voiceStatus").filter(has_text="Microphone unavailable").wait_for()
    assert page.locator("#call").get_attribute("aria-pressed") == "false"
    assert page.locator("#send").is_enabled()
    print("Chat, call, interruptions, urgent handoff, microphone shutdown and permission denial passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manual", action="store_true", help="Include the local manual model")
    parser.add_argument("--runs", type=int, default=1)
    options = parser.parse_args()
    if options.runs < 1:
        parser.error("At least one trial required")
    timings = Timings()
    with launch(options.manual) as (browser, url, password):
        for _ in range(options.runs):
            page = browser.new_page()
            page.set_default_timeout(15000)
            page.on("pageerror", lambda err: print("Page error", err))
            try:
                run(page, url, password, timings)
            except Exception:
                print("Call status", page.locator("#voiceStatus").text_content())
                raise
            finally:
                page.close()
        timings.summary()


if __name__ == "__main__":
    main()
