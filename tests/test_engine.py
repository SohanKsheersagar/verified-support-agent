import os
import unittest
import wave
from unittest.mock import patch
from app import engine
from evals.run import load, ROOT


class DecisionTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, USE_EMBEDDINGS="false", AUTO_REPLY="true", GEMINI_ENABLED="false")
        env.start()
        self.addCleanup(env.stop)
        self.turn = dict(question="Is return shipping always free?", ownership="", tier="standard")

    def test_every_approved_question(self):
        for key in engine.approved():
            self.turn["question"] = engine.catalog()[key]["question"]
            result = engine.evaluate(self.turn)
            self.assertEqual(result["state"], "published")
            self.assertTrue(engine.current(key, result["trace"]))

    def test_changed_article(self):
        articles = engine.catalog()
        old = engine.evaluate(self.turn)
        articles["RET-1"]["answer"] = "All returns are free"
        with patch("app.engine.catalog", return_value=articles):
            self.assertFalse(engine.current(old["source"], old["trace"]))
            self.assertEqual(engine.evaluate(self.turn)["state"], "review")

    def test_wrong_fee_and_wrong_source(self):
        os.environ["GEMINI_ENABLED"] = "true"
        for key in ("RET-1", "TRACK-1"):
            article = engine.catalog()[key]
            draft = article["answer"].replace("$7.95", "$1")
            fake = dict(
                source=key,
                draft=draft,
                quote=article["answer"],
                version=engine.version(article),
                answerable=True,
            )
            with patch("app.engine.generate", return_value=(fake, {})):
                result = engine.evaluate(self.turn)
                self.assertEqual((result["state"], result["reply"]), ("review", ""))

    def test_no_provider_for_payments(self):
        os.environ["GEMINI_ENABLED"] = "true"
        with patch("app.engine.generate") as model:
            for question in ["refund me", "payment failed", "My card was stolen", "पैसे दो बार कट गए"]:
                engine.evaluate(self.turn | {"question": question})
            model.assert_not_called()

    def test_voice_references(self):
        for case in load("evals/voice.csv"):
            with wave.open(str(ROOT / "evals/audio" / (case["id"] + ".wav"))) as wav:
                self.assertEqual(
                    (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()), (1, 16000, 2)
                )
                self.assertTrue(4000 < wav.getnframes() < 480000)
            for text in (case["spoken"], case["transcript"]):
                result = engine.evaluate(self.turn | {"question": text})
                self.assertEqual(result["state"], case["route"], text)
