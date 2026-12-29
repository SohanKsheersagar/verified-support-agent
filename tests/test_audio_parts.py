"""Sentence streaming must retain owner, publication, amount and order guarantees."""

import os
import unittest
from unittest.mock import patch

from app.worker import process_one
from tests import test_portal


class Playback(unittest.TestCase):
    setUp = test_portal.Portal.setUp
    login = test_portal.Portal.login

    def test_two_parts_are_scoped_and_preserve_currency(self):
        os.environ["AUTO_REPLY"] = "true"
        key = self.client.post(self.path + "/turns", json=self.body).json()["id"]
        url = f"/voice/play/{key}?sentence="
        with patch("app.api.voice.synthesize", return_value=b"wav") as speech:
            self.assertEqual(self.client.post(url + "0").status_code, 404)
            process_one()
            first = self.client.post(url + "0")
            self.assertEqual(first.headers["X-More-Audio"], "1")
            self.assertEqual(self.client.post(url + "1").headers["X-More-Audio"], "0")
            self.assertIn("$7.95", speech.call_args.args[0])
            answer = " ".join(call.args[0] for call in speech.call_args_list)
            self.assertEqual(answer, self.client.get(self.path).json()[0]["reply"])
            self.assertEqual(self.client.post(url + "2").status_code, 404)
            self.assertEqual(self.client.post(url + "-1").status_code, 422)
            self.assertEqual(self.client.post(url + "other").status_code, 422)
            self.login("lin")
            self.assertEqual(self.client.post(url + "1").status_code, 404)
            self.assertEqual(speech.call_count, 2)

    def test_opening_requires_fresh_publication_and_same_thread(self):
        os.environ["AUTO_REPLY"] = "true"

        def submit(path, message_id):
            key = self.client.post(path + "/turns", json=dict(self.body, message_id=message_id)).json()[
                "id"
            ]
            return f"/voice/play/{key}?sentence=0"

        with patch("app.api.voice.synthesize", return_value=b"wav") as speech:
            first = submit(self.path, "1")
            process_one()
            response = self.client.post(first)
            headers = {"X-Voice-Opening": response.headers["X-Voice-Opening"]}
            second = submit(self.path, "2")
            self.assertEqual(self.client.post(second, headers=headers).status_code, 404)
            process_one()
            reused = self.client.post(second, headers=headers)
            self.assertEqual(reused.status_code, 204)
            self.assertEqual(reused.headers["X-More-Audio"], "1")
            self.assertFalse(reused.content)
            speech.assert_called_once()
            with patch.dict(os.environ, KOKORO_VOICE="another"):
                self.assertEqual(self.client.post(second, headers=headers).status_code, 200)
            other = "/threads/" + self.client.post("/threads").json()["id"]
            third = submit(other, "3")
            process_one()
            self.assertEqual(self.client.post(third, headers=headers).status_code, 200)
            self.login("lin")
            self.assertEqual(self.client.post(second, headers=headers).status_code, 404)
            self.assertEqual(speech.call_count, 3)
