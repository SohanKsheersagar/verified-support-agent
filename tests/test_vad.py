import os
import unittest
import wave
from unittest.mock import patch

from fastapi import HTTPException

from app.settings import ROOT
from app.speech.vad import has_speech
from app.speech.voice import transcribe

MODEL = ROOT / "models/silero_vad.onnx"


class VoiceDetection(unittest.TestCase):
    @patch.dict(os.environ, VOICE_BACKEND="onnx", SILERO_ONNX_MODEL="missing.onnx")
    def test_detector_failure_stops_whisper(self):
        with patch("app.speech.voice.has_speech", side_effect=OSError), patch(
            "app.speech.worker.recognizer.request"
        ) as whisper:
            with self.assertRaises(HTTPException) as failure:
                transcribe(b"x" * 16000)
            self.assertEqual(failure.exception.status_code, 503)
            whisper.assert_not_called()

    @patch.dict(os.environ, VOICE_BACKEND="onnx", SILERO_ONNX_MODEL="models/silero_vad.onnx")
    def test_no_speech_stops_whisper(self):
        with patch("app.speech.voice.has_speech", return_value=False), patch(
            "app.speech.worker.recognizer.request"
        ) as whisper:
            with self.assertRaises(HTTPException) as failure:
                transcribe(b"x" * 16000)
            self.assertEqual(failure.exception.status_code, 422)
            whisper.assert_not_called()

    @unittest.skipUnless(MODEL.is_file(), "Requires the local Silero model")
    def test_real_voice_and_noise(self):
        import numpy as np

        noise = np.random.default_rng(100).integers(-96, 97, 16000, dtype="<i2").tobytes()
        self.assertFalse(has_speech(noise, MODEL))
        files = list((ROOT / "evals/audio").glob("*.wav"))
        self.assertGreaterEqual(len(files), 6)
        for path in files:
            with wave.open(str(path)) as audio:
                pcm = audio.readframes(audio.getnframes())
            self.assertTrue(has_speech(pcm, MODEL), path.name)
            self.assertFalse(has_speech(bytes(32000), MODEL))
