"""Revalidate one in-memory browser audio buffer without storing personal audio on the server."""

import hashlib
import hmac
import json
import os
import secrets

_KEY = secrets.token_bytes(32)


def token(owner, thread, text):
    voice = os.getenv("KOKORO_VOICE", "af_heart")
    fields = [owner, thread, os.getenv("VOICE_BACKEND"), voice, text]
    return hmac.new(_KEY, json.dumps(fields).encode(), hashlib.sha256).hexdigest()


def matches(previous, current):
    return bool(previous and previous.isascii() and hmac.compare_digest(previous, current))
