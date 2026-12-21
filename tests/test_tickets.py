"""Handoff runs through the same lease, identity and review checks as other turns."""

import unittest

from app.worker import process_one
from tests import test_graph


class Tickets(unittest.TestCase):
    setUp = test_graph.GraphIntegration.setUp
    post = test_graph.GraphIntegration.post
    login = test_graph.GraphIntegration.login

    def submit(self, message, text, state="review"):
        body = dict(message_id=message, text=text)
        url = self.thread + "/turns"
        key = self.post(url, body, 202)["id"]
        trace = {"investigation": {"order_id": "TH-1001", "issues": {"missing": "daypack"}}}
        self.assertTrue(process_one(lambda _: dict(state=state, reason="missing", trace=trace)))
        self.assertEqual(self.post(url, body, 202)["id"], key)
        return "/admin/turns/" + key

    def test_carry_forward_and_release(self):
        first = self.submit("a", "Check TH-1001 and TH-5001")
        second = self.submit("b", "Another report", "escalate")
        history = self.client.get(self.thread).json()
        ticket = history[0]["ticket_id"]
        self.assertTrue(ticket.startswith("SUP-"))
        self.assertEqual(ticket, history[1]["ticket_id"])
        self.assertNotIn("ticket", history[1])
        self.assertEqual(self.client.get(first).status_code, 403)
        self.login("C02")
        self.assertEqual(self.client.get(self.thread).status_code, 404)
        self.login("admin")
        brief = self.client.get(first).json()["ticket"]
        self.assertEqual(brief["priority"], "urgent")
        self.assertEqual(brief["id"], ticket)
        self.assertEqual(len(brief["steps"]), 2)
        self.assertEqual({r["order_id"] for r in brief["records"]}, {"TH-1001"})
        data = dict(revision=1, reply="I checked.", reason="Checked records", release=True)
        self.post(first + "/review", data, 409)
        self.post(first + "/review", dict(data, release=False))
        self.assertIsNone(self.client.get(second).json()["ticket"]["closed"])
        self.post(second + "/review", data)
        self.assertEqual(self.client.get(first).json()["ticket"]["closed_by"], "admin")
        self.login("C01")
        next_case = self.submit("c", "Another request")
        self.login("admin")
        new = self.client.get(next_case).json()["ticket"]
        self.assertNotEqual(new["id"], ticket)
        self.assertEqual(len(new["steps"]), 1)

    def test_delivery_evidence_and_voice_follow_up(self):
        from tests.test_investigation import START

        for index, question in enumerate([START, "The daypack", "The jacket", "The zipper is stuck"]):
            data = dict(message_id=str(index), text=question, channel="voice" if index == 1 else "text")
            key = self.post(self.thread + "/turns", data, 202)["id"]
            self.assertTrue(process_one())
        self.assertEqual(self.post(self.thread + "/turns", data, 202)["id"], key)
        self.assertFalse(process_one())
        history = self.client.get(self.thread).json()
        self.assertEqual(len(history), 4)
        self.assertNotIn("RET-v1", str(history))
        self.login("admin")
        detail = self.client.get("/admin/turns/" + key).json()
        ticket = detail["ticket"]
        self.assertEqual(ticket["id"], history[-1]["ticket_id"])
        self.assertEqual(ticket["steps"][1]["channel"], "voice")
        info = ticket["investigation"]
        self.assertEqual(info["issues"], {"missing": "Trail daypack", "damaged": "Alpine rain jacket"})
        self.assertIn("RET-v1", str(info["findings"]))
        self.assertEqual(info["notes"][-1], "The zipper is stuck")
        self.assertEqual(len(ticket["records"]), 2)
        self.assertTrue(detail["trace"]["interrupted"])

    def test_action_investigation_in_brief(self):
        key = self.post(
            self.thread + "/turns",
            dict(message_id="replace", text="Can I get a replacement for my order TH-1001?"),
            202,
        )["id"]
        self.assertTrue(process_one())
        self.assertNotIn("checks", self.client.get(self.thread).text)
        self.login("admin")
        ticket = self.client.get("/admin/turns/" + key).json()["ticket"]
        self.assertEqual(ticket["actions"], ["replacement"])
        checks = ticket["steps"][0]["checks"]
        self.assertEqual([c["intent"] for c in checks], ["order_status", "return_check"])
        self.assertEqual(checks[1]["policy_version"], "RET-v1")
