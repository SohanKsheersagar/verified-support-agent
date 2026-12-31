"""Long-lived offline speech workers. One private pipe per model, one request at a time."""

import atexit
import base64
import binascii
import json
import os
import subprocess
import threading
from contextlib import suppress

from app.knowledge.catalog import CONVERSATION_SOURCES, catalog, public_articles
from app.settings import ROOT


class SpeechWorker:
    def __init__(self, task, timeout):
        self.task = task
        self.timeout = timeout
        self.process = None
        self.lock = threading.Lock()

    def _close(self):
        proc, self.process = self.process, None
        if proc is None:
            return
        with suppress(BrokenPipeError):
            proc.stdin.close()
        try:
            proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        finally:
            proc.stdout.close()

    def close(self):
        with self.lock:
            self._close()

    def _start(self):
        if self.process is None or self.process.poll() is not None:
            self._close()
            args = ["node", str(ROOT / "app/speech/local_voice.cjs"), self.task]
            env = None
            if self.task == "metal":
                # Only public vocabulary goes to Whisper. Never include messages, orders or answers.
                # Conversational headings can bias the first words of an unrelated question.
                public = public_articles(catalog())
                titles = [a["title"] for key, a in public.items() if key not in CONVERSATION_SOURCES]
                context = (", ".join(titles) + ".")[:600] if titles else ""
                env = dict(os.environ, SUPPORT_PUBLIC_TITLES=context)
                args = [str(NATIVE), str(WEIGHTS)]
            self.process = subprocess.Popen(
                args,
                env=env,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        return self.process

    def request(self, payload=None, option=None):
        # Base64 framing keeps arbitrary bytes, quotes and newlines inside a single request.
        encoded = None if payload is None else base64.b64encode(payload).decode("ascii")
        line = json.dumps([option, encoded]).encode("utf-8") + b"\n"
        with self.lock:
            proc = self._start()
            # Bound both the write and read, including a hung model load.
            deadline = threading.Timer(self.timeout, proc.kill)
            deadline.start()
            try:
                proc.stdin.write(line)
                proc.stdin.flush()
                reply = proc.stdout.readline(32 * 1024 * 1024)
                if not reply.startswith(b"ok:") or not reply.endswith(b"\n"):
                    raise OSError("Speech worker failed")
                return base64.b64decode(reply[3:-1], validate=True)
            except (OSError, binascii.Error):
                # Discard the connection so a late result cannot reach the next caller.
                self._close()
                raise OSError("Local speech unavailable") from None
            finally:
                deadline.cancel()


NATIVE = ROOT / ".local/whisper-metal"
WEIGHTS = ROOT / "models/ggml-small.bin"
metal = SpeechWorker("metal", 45)
_unavailable = threading.Event()
recognizer = SpeechWorker("listen", 45)
speaker = SpeechWorker("speak", 60)


def english():
    if (
        not _unavailable.is_set()
        and os.getenv("VOICE_ASR") == "metal"
        and NATIVE.is_file()
        and WEIGHTS.is_file()
    ):
        return metal
    return recognizer


def recognize(pcm=None, language="en"):
    if language == "en" and english() is metal:
        try:
            return metal.request(pcm, language)
        except OSError:
            # Retry only recognition. Nothing has been submitted to the turn queue.
            _unavailable.set()
    return recognizer.request(pcm, language)


def shutdown():
    _unavailable.clear()
    metal.close()
    recognizer.close()
    speaker.close()


atexit.register(shutdown)
