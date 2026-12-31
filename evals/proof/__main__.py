"""One-shot Chrome verification with an authenticated doctor and durable local evidence."""

import argparse
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from tempfile import mkdtemp

from evals.browser_session import launch, login
from evals.journeys import commerce_snapshot
from evals.proof.portal import Portal, doctor, require
from evals.proof.calls import acoustic
from evals.proof.scenarios import agent, pressure_chat, voice
from evals.proof.report import write_report


def drive(mode, folder, report):
    failures = []
    manual, speech = mode in ("doctor", "all", "agent"), mode not in ("agent", "chat-stress")
    with launch(manual, speech) as (browser, url, password):
        scratch = Path(os.environ["SUPPORT_DB"]).parent
        page = browser.new_page(service_workers="block", viewport={"width": 1360, "height": 950})
        page.set_default_timeout(45000)
        blocked, errors = [], []

        def local(route):
            if route.request.url.startswith(url):
                return route.continue_()
            blocked.append(True)
            route.abort()

        page.context.route("**/*", local)
        page.on("pageerror", lambda _: errors.append(True))
        login(page, url, password, Path(__file__).with_name("capture.js").read_text())
        report["doctor"] = doctor(page, url, manual, speech)
        print("Doctor passed", report["doctor"], flush=True)
        if mode != "doctor":
            portal = Portal(page, folder, report)
            before = commerce_snapshot()
            if mode in ("agent", "all"):
                agent(portal)
            if mode in ("agent", "chat-stress", "stress", "all"):
                pressure_chat(portal)
            if mode in ("voice", "all"):
                voice(portal)
            if mode in ("voice", "acoustic", "stress", "all"):
                failures = acoustic(portal)
            report["store_unchanged"] = before == commerce_snapshot()
            require(report["store_unchanged"], "Unexpected commerce write")
        page.close()
        report.update(blocked_browser_requests=len(blocked), browser_errors=len(errors))
        require(not blocked and not errors, "Unexpected external request or page error")
    require(not scratch.exists() and not browser.is_connected(), "Incomplete cleanup")
    report["cleaned"] = True
    require(not failures, f"Call failures {failures}")


def main():
    parser = argparse.ArgumentParser(prog="verify", description=__doc__)
    parser.add_argument(
        "mode",
        choices=("doctor", "agent", "voice", "chat-stress", "acoustic", "stress", "all"),
        nargs="?",
        default="all",
    )
    mode = parser.parse_args().mode
    root = Path("proofs")
    root.mkdir(exist_ok=True)
    require(not root.is_symlink(), "Use a local proofs directory")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = Path(mkdtemp(prefix=f"{stamp}-{mode}-", dir=root))
    print("Evidence", folder.resolve(), flush=True)
    revision = subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "status", "--porcelain"]) != b""
    report = dict(
        mode=mode,
        revision=revision + (" + local edits" if dirty else ""),
        started=stamp,
        turns=[],
        screens=[],
        passed=False,
    )
    try:
        drive(mode, folder, report)
        report["passed"] = True
    except Exception as error:
        report["error"] = str(error) if isinstance(error, AssertionError) else type(error).__name__
        raise
    finally:
        write_report(folder, report)
    subprocess.run(
        ["shasum", "-a", "256", "-c", "SHA256SUMS"], cwd=folder, check=True, stdout=subprocess.DEVNULL
    )
    print("PASS", folder / "index.html")


if __name__ == "__main__":
    main()
