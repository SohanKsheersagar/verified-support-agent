"""A plausible but unsafe recording or an empty capture cannot pass as proof."""

import base64
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from evals.proof.audio import compare, listen, save
from evals.proof.report import write_report


class ProofTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "call.wav"

    def test_spoken_facts(self):
        reply = "Order TH-1001. Your jacket must be unused. Return by 2027-01-20."
        spoken = "Order TH1001. Your jacket must be unused. Return by January 20th, 2027."
        self.assertEqual(compare(reply, spoken, ["unused"]), 1)
        for old, new in (
            ("20th", "21st"),
            ("January 20th, 2027", "2027 to 01 to 20"),
            ("TH1001", "TH1002"),
            ("unused", "used"),
            ("must", "must not"),
        ):
            with self.subTest(old=old), self.assertRaises(AssertionError):
                compare(reply, spoken.replace(old, new), ["unused"])

    @patch("evals.proof.audio.transcribe", return_value="Charged twice")
    def test_silent_handoff_requires_audible_caller_and_no_agent_audio(self, transcribe):
        samples = np.full(16000, 4000, dtype="<i2")
        signal = [0, base64.b64encode(samples.tobytes())]
        silence = [0, base64.b64encode(bytes(samples.nbytes))]
        step = dict(ask="Charged twice", reply="", start_ms=0)
        save(self.path, [signal, silence])
        self.assertEqual(listen(self.path, [step]), 1)
        transcribe.assert_called_once_with(samples.tobytes())
        for tracks in ([silence, silence], [signal, signal]):
            save(self.path, tracks)
            with self.assertRaises(AssertionError):
                listen(self.path, [step])

    def test_partial_report_retains_and_escapes_failed_evidence(self):
        report = dict(
            mode="voice",
            passed=False,
            revision="test",
            started="today",
            error="failed",
            screens=[],
            turns=[dict(ask="<script>", channel="voice")],
        )
        write_report(self.folder, report)
        html = (self.folder / "index.html").read_text()
        self.assertIn("Failed", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        sums = (self.folder / "SHA256SUMS").read_text()
        self.assertIn(hashlib.sha256(html.encode()).hexdigest() + "  index.html", sums)
