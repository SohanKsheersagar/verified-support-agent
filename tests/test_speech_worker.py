"""Exercise real stdio framing and process recovery without model downloads."""

import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from fastapi import HTTPException

from app.knowledge.catalog import catalog
from app.speech import voice, worker
from app.speech.worker import SpeechWorker

ECHO = """
import json, sys, time
for line in sys.stdin:
    option, data = json.loads(line)
    if option == "hang":
        time.sleep(30)
    if option == "crash":
        sys.exit(1)
    print("ok:" + (data or ""), flush=True)
"""


class WorkerTests(unittest.TestCase):
    def setUp(self):
        launch = subprocess.Popen
        self.launch = self.enterContext(
            patch(
                "app.speech.worker.subprocess.Popen",
                side_effect=lambda args, **opts: launch([sys.executable, "-u", "-c", ECHO], **opts),
            )
        )
        self.worker = SpeechWorker("listen", 3)
        self.addCleanup(self.worker.close)

    def test_reuse_and_shutdown(self):
        self.assertEqual(self.worker.request(), b"")
        child = self.worker.process
        for data in (b"a\nb", bytes(range(256)) * 3750):
            self.assertEqual(self.worker.request(data), data)
        self.assertEqual(self.launch.call_count, 1)
        self.worker.close()
        self.assertIsNotNone(child.poll())
        self.assertIsNone(self.worker.process)

    def test_timeout_and_crash_recover_without_replay(self):
        for mode in ("crash", "hang"):
            self.worker.timeout = 0.2 if mode == "hang" else 3
            with self.assertRaises(OSError):
                self.worker.request(b"old", mode)
            self.assertIsNone(self.worker.process)
            self.worker.timeout = 3
            self.assertEqual(self.worker.request(b"new"), b"new")


@patch.dict(os.environ, VOICE_BACKEND="onnx", VOICE_ASR="onnx", SILERO_ONNX_MODEL="")
class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(voice.shutdown)
        voice.shutdown()

    def test_dates_are_spoken_without_altering_identifiers_or_invalid_dates(self):
        with patch.object(voice.speaker, "request", return_value=b"xx") as speak:
            voice.synthesize("By 2028-02-29. TRK-2026-01-01, 2027-02-29 and 2027-03-05.")
            self.assertEqual(
                speak.call_args.args[0],
                b"By February 29, 2028. TRK-2026-01-01, 2027-02-29 and March 5, 2027.",
            )

    def test_cache_only_current_public_answers(self):
        answer = catalog()["RET-1"]["answer"]
        opening = answer.split(". ")[0] + "."
        with patch.object(voice.speaker, "request", return_value=b"xx") as speak:
            for _ in range(2):
                for text in (answer, opening, "Your order TH-1001 is processing"):
                    self.assertTrue(voice.synthesize(text).startswith(b"RIFF"))
            self.assertEqual(speak.call_count, 4)
            with patch("app.speech.voice.public_articles", return_value={}):
                voice.synthesize(answer)
            self.assertEqual(speak.call_count, 5)
            with patch.dict(os.environ, KOKORO_VOICE="af_other"):
                voice.synthesize(answer)
            self.assertEqual(speak.call_count, 6)

    def test_recognition_failures_release_capacity(self):
        with patch.object(worker.recognizer, "request", side_effect=[OSError(), b"Hello"]):
            with self.assertRaises(HTTPException) as failure:
                voice.transcribe(b"xx")
            self.assertEqual(failure.exception.status_code, 503)
            with voice.inference:
                self.assertEqual(voice.transcribe(b"yy"), "Hello")

    def test_native_context_uses_only_approved_titles(self):
        entries = catalog()
        entries["RET-1"]["title"] = "Unapproved new heading"
        with patch.object(worker, "catalog", return_value=entries), patch("subprocess.Popen") as launch:
            native = SpeechWorker("metal", 1)
            native._start()
            context = launch.call_args.kwargs["env"]["SUPPORT_PUBLIC_TITLES"]
            self.assertIn(entries["TRACK-1"]["title"], context)
            for excluded in (
                entries["RET-1"]["title"],
                entries["PAY-1"]["title"],
                entries["SCOPE"]["title"],
                entries["WELCOME"]["title"],
                entries["THANKS"]["title"],
                entries["TRACK-1"]["answer"],
                entries["TRACK-1"]["question"],
            ):
                self.assertNotIn(excluded, context)
            native.close()

    def test_failed_warmup_is_optional(self):
        with patch.object(worker.recognizer, "request", side_effect=OSError()):
            self.assertFalse(voice.warmup())

    @patch.dict(os.environ, VOICE_ASR="metal")
    def test_metal_english_only(self):
        with (
            patch.object(worker, "NATIVE") as binary,
            patch.object(worker, "WEIGHTS"),
            patch.object(worker.metal, "request", return_value=b"Native") as native,
            patch.object(worker.recognizer, "request", return_value=b"Portable"),
        ):
            self.assertEqual(voice.transcribe(b"test", "en"), "Native")
            self.assertEqual(voice.transcribe(b"test", "hi"), "Portable")
            binary.is_file.return_value = False
            self.assertEqual(voice.transcribe(b"test", "en"), "Portable")
            native.assert_called_once()

    def test_preload_requires_live_approval(self):
        with patch.object(voice.speaker, "request", return_value=b"xx") as speak:
            with patch("app.speech.voice.current", return_value=False):
                voice.prime_public()
            speak.assert_not_called()
            voice.prime_public()
            count = speak.call_count
            self.assertGreater(count, 0)
            self.assertTrue(voice.synthesize(catalog()["TRACK-1"]["answer"]))
            self.assertEqual(count, speak.call_count)

    def test_long_opening_uses_clause_boundary(self):
        text = (
            "After you have inspected the entire delivery, please keep the receipt for $7.95 and "
            "the reference TH-1001 until your return is complete."
        )
        parts = voice.sentences(text)
        self.assertEqual(len(parts), 2)
        self.assertTrue(parts[0].endswith(","))
        self.assertIn("$7.95", parts[1])
        self.assertEqual(" ".join(parts), text)

    @patch.dict(os.environ, VOICE_ASR="metal")
    def test_native_failure_retries_locally_once(self):
        with (
            patch.object(worker, "NATIVE"),
            patch.object(worker, "WEIGHTS"),
            patch.object(worker.metal, "request", side_effect=OSError()) as native,
            patch.object(worker.recognizer, "request", return_value=b"Portable") as portable,
        ):
            for _ in range(2):
                self.assertEqual(voice.transcribe(b"test"), "Portable")
            native.assert_called_once()
            self.assertEqual(portable.call_count, 2)

    def test_live_audio_stops_preload(self):
        with patch.object(voice, "synthesize", side_effect=lambda _: voice.live_audio.set()) as render:
            voice.prime_public()
            render.assert_called_once()
