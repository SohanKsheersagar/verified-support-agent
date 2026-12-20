"""Gemini generateContent transport."""

import os
from urllib.parse import quote

import httpx


def request(model, prompt):
    key = os.environ["GEMINI_API_KEY"].strip()
    if not key:
        raise ValueError("Missing Gemini API key")
    return httpx.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model,safe='')}:generateContent",
        headers={"x-goog-api-key": key},
        timeout=12,
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        },
    )


def parse(body):
    return (
        body["candidates"][0]["content"]["parts"][0]["text"],
        body.get("usageMetadata", {}).get("totalTokenCount"),
        body.get("usageMetadata", {}).get("promptTokenCount"),
    )
