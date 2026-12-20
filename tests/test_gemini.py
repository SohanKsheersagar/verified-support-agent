import os
import unittest
from unittest.mock import patch

from app.llm.gateway import generate


class GatewayTests(unittest.TestCase):
    @patch.dict(
        os.environ, LLM_PROVIDER="gemini", GEMINI_API_KEY="fake", GEMINI_MODEL="gemini-3.5-flash-lite"
    )
    @patch("app.llm.gemini.httpx.post")
    def test_quota_and_invalid_json(self, post):
        response = post.return_value
        response.status_code = 429
        self.assertEqual(
            generate("Question", {"FAQ": {"version": "v1", "answer": "Example"}}, "FAQ")[1]["error"],
            "quota",
        )
        response.status_code = 200
        response.json.return_value = {"candidates": [{"content": {"parts": [{"text": "bad"}]}}]}
        self.assertEqual(
            generate("Question", {"FAQ": {"version": "v1", "answer": "Example"}}, "FAQ")[1]["error"],
            "invalid_output",
        )

    @patch.dict(os.environ, LLM_PROVIDER="gemini", GEMINI_API_KEY="")
    @patch("app.llm.gemini.httpx.post")
    def test_no_key(self, post):
        self.assertEqual(
            generate("Question", {"FAQ": {"version": "v1", "answer": "Example"}}, "FAQ")[1]["error"],
            "provider_configuration",
        )
        post.assert_not_called()
