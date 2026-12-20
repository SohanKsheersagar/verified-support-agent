"""Trusted, section-level passages. Approval binds the complete UTF-8 source file."""

import hashlib
import json
from functools import lru_cache

from app.knowledge.catalog import version
from app.settings import ROOT

SOURCE = ROOT / "data/knowledge.jsonl"
APPROVED = "87c4e655c17adb169c587fb512663d7e9bc70ddef50af13450eeb9e4a12078d8"


def passages():
    try:
        raw = SOURCE.read_bytes()
    except OSError:
        return {}
    if hashlib.sha256(raw).hexdigest() != APPROVED:
        return {}
    return _split(raw)


@lru_cache(maxsize=1)
def _split(raw):
    sections = {}
    for line in raw.splitlines():
        doc = json.loads(line)
        if doc["visibility"] != "public" or doc["status"] != "active":
            continue
        for section, text in doc["sections"].items():
            key = f'{doc["id"]}#{section}'
            if key in sections or not text.strip() or len(text) > 1800:
                raise ValueError("Invalid knowledge section")
            item = {"title": doc["title"], "answer": text}
            sections[key] = dict(item, version=version(item))
    return sections


def article(key):
    item = passages().get(key)
    return item.copy() if item else None
