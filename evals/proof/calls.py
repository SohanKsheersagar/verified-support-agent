"""Record each synthetic browser call separately, including failures."""

from contextlib import contextmanager

from evals.pressure import hold, send
from evals.proof.audio import listen, save
from evals.proof.portal import require
from evals.proof.sound import ACCENTS, CHARGE, SNR_DB, TRACKING, clip


@contextmanager
def record(portal, name, opening=None):
    page = portal.page
    playback = {}
    start = len(portal.report["turns"])
    case = dict(file=name + ".wav", playback_http=playback, passed=False)
    portal.report.setdefault("calls", []).append(case)

    def observed(response):
        if response.url.startswith(page.url + "voice/play/") and response.ok:
            key = response.url.split("/")[-1].split("?")[0]
            playback.setdefault(key, []).append(response.status)

    page.on("response", observed)
    page.locator("#call").click()
    page.locator("#voiceStatus").filter(has_text="Listening").wait_for()
    require(page.evaluate("window.micTrack?.readyState === 'live' && !!window.say"), "No synthetic mic")
    portal.shot(name + "-listening")
    page.evaluate("beginCallProof()")
    try:
        yield case
    finally:
        page.remove_listener("response", observed)
        turns = portal.report["turns"][start:]
        for turn in turns:
            turn["recording"] = case["file"]
        active = page.locator("#call").get_attribute("aria-pressed") == "true"
        if active:
            page.locator("#call").click()
        case["mic_stopped"] = page.evaluate("window.micTrack.readyState") == "ended"
        path = portal.folder / case["file"]
        save(path, page.evaluate("endCallProof()"))
    require(case["mic_stopped"], "Microphone still live")
    require(active == (turns[-1]["state"] == "published"), "Unexpected call termination")
    released = {t["id"] for t in turns if t["state"] == "published"}
    require(released <= set(playback) <= released | {opening}, "Unexpected playback authorization")
    case["duration_s"] = listen(path, turns)
    case["passed"] = True
    if name == "call":
        portal.report.update({k: case[k] for k in ("duration_s", "mic_stopped", "playback_http")})


def tracking(portal, name, audio, interrupt=False):
    step = send(
        TRACKING,
        "After dispatch, open Orders and select the order to see its tracking link.",
        source="TRACK-1",
    )
    step["interrupt"] = interrupt
    return portal.turn(name, step, audio, ["dispatch", "orders", "tracking", "link"])


def interrupt(portal):
    first = clip(TRACKING, "en-us")
    question = "Do you offer gift wrapping?"
    second = clip(question, "en-us")
    portal.new()
    with record(portal, "interruption"):
        tracking(portal, "interrupt-tracking", first, interrupt=True)
        portal.turn(
            "switch-to-gift",
            send(question, "eligible products at checkout", source="GIFT-1"),
            second,
            ["gift", "eligible", "checkout"],
        )


def accented(portal, accent, noisy):
    seed = 42 if noisy else None
    name = accent + ("-noise" if noisy else "-clean")
    first = clip(TRACKING, accent, seed)
    second = clip(CHARGE, accent, 43 if noisy else None)
    portal.new()
    with record(portal, name) as case:
        case.update(accent=accent, snr_db=SNR_DB if noisy else None)
        tracking(portal, name + "-tracking", first)
        portal.turn(name + "-charge", hold(CHARGE, urgent=True), second)


def acoustic(portal):
    failures = []
    runs = [(interrupt, ())]
    runs.extend((accented, (accent, noisy)) for accent in ACCENTS for noisy in (False, True))
    for run, args in runs:
        try:
            run(portal, *args)
        except AssertionError as error:
            case = portal.report["calls"][-1]
            case["error"] = str(error)
            failures.append(case["file"])
    return failures
