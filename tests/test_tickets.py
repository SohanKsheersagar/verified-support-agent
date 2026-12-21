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
