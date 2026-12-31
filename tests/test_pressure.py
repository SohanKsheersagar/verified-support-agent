"""Regression gates for correction safety, long conversations and audible interruptions."""

import unittest

import numpy as np

from app.agent.engine import evaluate
from app.agent.policy import split_requests
from app.storage.db import transaction
from evals.pressure import cases
from evals.proof.audio import RATE, interruption
from evals.proof.sound import SNR_DB, mix
from tests import test_memory


class PressureTests(unittest.TestCase):
    setUp = test_memory.MemoryTests.setUp
    ask = test_memory.MemoryTests.ask

    def test_emphatic_punctuation_keeps_risk_clauses(self):
        self.assertEqual(
            split_requests("Where is it?! I was charged twice!!!"),
            ["Where is it?!", "I was charged twice!!!"],
        )
        result = self.ask("Where is my order TH-1001?! My bank card was stolen!!!")
        self.assertEqual((result["state"], result["reply"]), ("escalate", ""))

    def test_correction_requires_a_prior_read_and_one_owned_item(self):
        self.assertFalse(self.ask("My mistake, I meant the poles.")["reply"])
        self.ask("Where is my daypack?", thread="two")
        self.assertFalse(self.ask("I meant the jacket and the poles.", thread="two")["reply"])

    def test_correction_cannot_approve_or_override_a_hold(self):
        self.ask("Where is my daypack?")
        held = self.ask("Sorry, I meant the jacket. Refund it immediately.")
        self.assertEqual((held["state"], held["reply"]), ("review", ""))
        self.assertFalse(self.ask("Actually I meant the jacket.")["reply"])

    def test_recheck_prior_read_at_commit(self):
        parent = self.ask("Where is my daypack?")
        proposed = []

        def dispute(turn):
            result = evaluate(turn)
            proposed.append(result)
            with transaction(True) as db:
                db.execute("INSERT INTO reply_feedback VALUES (?, 'incorrect', 1)", (parent["id"],))
            return result

        row = self.ask("My mistake, I meant the jacket.", engine=dispute)
        self.assertIn("rain jacket", proposed[0]["reply"])
        self.assertEqual((row["state"], row["reply"]), ("review", ""))

    def test_long_trip_has_distant_references_without_padding(self):
        steps = next(case["turns"] for case in cases() if case["id"] == "long-trip")
        self.assertEqual(len(steps), 24)
        self.assertEqual(len({s["ask"] for s in steps}), 24)
        self.assertTrue(any(i - s["remember"] >= 8 for i, s in enumerate(steps, 1) if s.get("remember")))


class AudioChallengeTests(unittest.TestCase):
    def test_noise_is_repeatable_at_the_requested_power(self):
        x = np.full(RATE, 1800, dtype="<i2")
        samples = mix(x, 42)
        np.testing.assert_array_equal(samples, mix(x, 42))
        self.assertTrue(np.any(samples[:RATE]))
        noise = samples[RATE : 2 * RATE].astype(float) - x
        self.assertAlmostEqual(20 * np.log10(np.linalg.norm(x) / np.linalg.norm(noise)), SNR_DB, places=2)
        with self.assertRaises(ValueError):
            mix(x * 18, 42)

    def test_overlap_must_be_real_and_end_promptly(self):
        audio = np.zeros((RATE * 2, 2))
        audio[:RATE, 0] = 2000
        for stop in (0, RATE // 50, RATE):
            audio[:, 1] = 0
            audio[:stop, 1] = 2000
            with self.assertRaises(AssertionError):
                interruption(audio, 0)
        audio[RATE // 5 :, 1] = 0
        end, proof = interruption(audio, 0)
        self.assertEqual(end, RATE // 5)
        self.assertEqual(proof, dict(stop_ms=200, overlap_ms=200))
