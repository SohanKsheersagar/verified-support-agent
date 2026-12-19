"""Gate complete 16 kHz mono recordings before local Whisper inference."""

from functools import lru_cache

FRAME = 512
CONTEXT = 64


@lru_cache(maxsize=1)
def session(path):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.intra_op_num_threads = 1
    options.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def has_speech(pcm, path):
    import numpy as np

    detector = session(path)
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    padded = np.pad(samples, (CONTEXT, FRAME))
    # Silero carries context between frames, never between recordings or users.
    state = np.zeros((2, 1, 128), dtype=np.float32)
    rate = np.array(16000, dtype=np.int64)
    consecutive = 0
    for start in range(0, len(samples), FRAME):
        window = padded[None, start : start + CONTEXT + FRAME]
        probability, state = detector.run(None, {"input": window, "state": state, "sr": rate})
        consecutive = consecutive + 1 if probability.item() >= 0.5 else 0
        # Require 96 ms of speech. Keep the full clip to preserve quiet words and negation.
        if consecutive >= 3:
            return True
    return False
