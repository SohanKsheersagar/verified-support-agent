"""Shared, isolated app and synthetic microphone for Chrome evaluations."""

import base64
import os
import socket
import tempfile
import time
from contextlib import contextmanager
from threading import Thread
from unittest.mock import patch

import uvicorn

from app.agent.warmup import prepare
from app.llm.local import server as selector
from app.main import app
from app.speech.voice import shutdown, warmup
from app.speech.worker import english
from app.storage.accounts import seed
from app.storage.queue import wait_for_work
from app.worker import process_one
from evals.call_timing import MIC
from evals.ci import OFFLINE


def login(page, url, password, instrument=""):
    page.add_init_script(MIC + instrument)
    page.goto(url)
    page.locator("[name=account]").fill("C01")
    page.locator("[name=password]").fill(password)
    page.locator("#login button.primary").click()
    page.locator("#newThread").wait_for()


def say(page, data):
    return page.evaluate("encoded => window.say(encoded)", base64.b64encode(data).decode())


@contextmanager
def launch(manual, voice=True):
    from playwright.sync_api import sync_playwright

    with tempfile.TemporaryDirectory() as tmp, patch.dict(
        os.environ,
        OFFLINE,
        MANUAL_REASONER="local" if manual else "off",
        DATABASE_URL="",
        SUPPORT_DB=tmp + "/browser.db",
        VOICE_BACKEND="onnx" if voice else "off",
        VOICE_ASR=os.getenv("VOICE_ASR", "metal"),
        VOICE_PRELOAD=os.getenv("VOICE_PRELOAD", "true"),
        SILERO_ONNX_MODEL="models/silero_vad.onnx",
        AUTH_MODE="demo",
    ), sync_playwright() as playwright:
        keys = dict(seed())
        try:
            prepare()
            if voice:
                if not warmup():
                    raise RuntimeError("Install local ONNX weights first")
                print("English recognition", english().task, "FAQ preload", os.getenv("VOICE_PRELOAD"))
            browser = playwright.chromium.launch(
                channel="chrome", headless=True, args=["--use-fake-device-for-media-stream"]
            )
            try:
                with serve() as url:
                    yield browser, url, keys["C01"]
            finally:
                browser.close()
        finally:
            shutdown()
            selector.close()


@contextmanager
def serve():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, access_log=False, log_level="warning"))

        def worker():
            while not server.should_exit:
                if not process_one():
                    wait_for_work()

        api = Thread(target=server.run, kwargs={"sockets": [sock]})
        processor = Thread(target=worker)
        api.start()
        processor.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            else:
                raise RuntimeError("Local API startup failed")
            yield f"http://127.0.0.1:{sock.getsockname()[1]}/"
        finally:
            server.should_exit = True
            api.join()
            processor.join()
