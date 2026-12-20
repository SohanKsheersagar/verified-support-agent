import json
import os
import unittest
from unittest.mock import patch

from app.agent.engine import evaluate
from app.knowledge.catalog import catalog, version


class ProviderTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(
            os.environ,
            LLM_PROVIDER="offline",
            LLM_MODEL="custom-model",
            GEMINI_API_KEY="fake-gemini",
            LLM_API_KEY="fake-chat",
            LLM_BASE_URL="https://example.invalid/v1",
            AUTO_REPLY="true",
            USE_EMBEDDINGS="false",
            USE_PGVECTOR="false",
        )
        env.start()
        self.addCleanup(env.stop)
        item = catalog()["TRACK-1"]
        self.turn = dict(question=item["question"], tier="standard", ownership="")
        self.proposal = dict(
            answerable=True,
            draft=item["answer"],
            source="TRACK-1",
            quote=item["answer"],
            version=version(item),
        )

    @patch("httpx.post")
    def test_switch_without_changing_policy(self, post):
        post.return_value.status_code = 200
        text = json.dumps(self.proposal)
        self.assertEqual(evaluate(self.turn)["state"], "published")
        post.assert_not_called()
        os.environ["LLM_PROVIDER"] = "gemini"
        post.return_value.json.return_value = {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        gemini = evaluate(self.turn)
        self.assertIn("custom-model:generateContent", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["headers"], {"x-goog-api-key": "fake-gemini"})
        os.environ["LLM_PROVIDER"] = "openai_compatible"
        post.return_value.json.return_value = {"choices": [{"message": {"content": text}}]}
        chat = evaluate(self.turn)
        self.assertEqual(post.call_args.args[0], "https://example.invalid/v1/chat/completions")
        self.assertEqual(post.call_args.kwargs["headers"], {"Authorization": "Bearer fake-chat"})
        self.assertEqual(post.call_args.kwargs["json"]["model"], "custom-model")
        for result in (chat, gemini):
            self.assertEqual((result["state"], result["reply"]), ("published", self.proposal["draft"]))

    @patch("httpx.post")
    def test_local_endpoint_rejects_altered_answer(self, post):
        os.environ.update(
            LLM_PROVIDER="openai_compatible", LLM_BASE_URL="http://localhost:11434/v1", LLM_API_KEY=""
        )
        post.return_value.status_code = 200
        text = json.dumps(self.proposal | {"draft": "Free shipping on all orders."})
        post.return_value.json.return_value = {"choices": [{"message": {"content": text}}]}
        result = evaluate(self.turn)
        self.assertEqual(post.call_args.kwargs["headers"], {})
        self.assertEqual((result["state"], result["reply"]), ("review", ""))

    @patch("httpx.post")
    def test_bad_configuration_never_falls_back(self, post):
        for name in ["unknown", "openai_compatible"]:
            os.environ.update(LLM_PROVIDER=name, LLM_BASE_URL="http://example.invalid")
            result = evaluate(self.turn)
            self.assertEqual((result["state"], result["reason"]), ("review", "provider_configuration"))
        post.assert_not_called()

    @patch("app.llm.langchain_chat.invoke")
    def test_langchain_single_source_and_usage(self, invoke):
        os.environ.update(LLM_PROVIDER="langchain", LLM_MODEL="openai:test")
        invoke.return_value = (json.dumps(self.proposal), 117, 83)
        result = evaluate(self.turn)
        self.assertEqual(result["state"], "published")
        self.assertEqual(result["trace"]["input_tokens"], 83)
        model, prompt = invoke.call_args.args
        self.assertEqual(model, "openai:test")
        self.assertNotIn("RET-1", prompt)
        self.assertNotIn("CARE-1", prompt)
        self.assertEqual(prompt.count(self.turn["question"]), 1)
        self.assertIn(self.proposal["draft"], prompt)

    @patch("app.llm.langchain_chat.invoke")
    def test_reject_untrusted_output(self, invoke):
        os.environ.update(LLM_PROVIDER="langchain", LLM_MODEL="openai:test")
        for extra in [{"answerable": 1}, {"tool": "refund"}, {"draft": "a" * 2001}, {"quote": "\x00"}]:
            invoke.return_value = (json.dumps(self.proposal | extra), 100, 70)
            result = evaluate(self.turn)
            self.assertEqual((result["reason"], result["reply"]), ("invalid_output", ""))
