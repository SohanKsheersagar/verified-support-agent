"""OpenAI-compatible Chat Completions, including local endpoints."""

import os
from urllib.parse import urlsplit

import httpx


def request(model, prompt):
    base = os.environ["LLM_BASE_URL"].strip().rstrip("/")
    url = urlsplit(base)
    local = url.hostname in {"localhost", "127.0.0.1", "::1"}
    if not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("Invalid endpoint")
    if url.scheme != "https" and not (local and url.scheme == "http"):
        raise ValueError("Use HTTPS for remote endpoints")
    key = os.getenv("LLM_API_KEY", "").strip()
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    return httpx.post(
        base + "/chat/completions",
        headers=headers,
        timeout=12,
        json={"model": model, "messages": [{"role": "user", "content": prompt}]},
    )


def parse(body):
    usage = body.get("usage") or {}
    return (
        body["choices"][0]["message"]["content"],
        usage.get("total_tokens"),
        usage.get("prompt_tokens"),
    )
