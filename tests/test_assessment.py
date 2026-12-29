import os
import unittest

from app.worker import process_one
from tests import test_portal


class Assessment(unittest.TestCase):
    setUp = test_portal.Portal.setUp
    login = test_portal.Portal.login

    def test_reviewed_rating_revision(self):
        os.environ["AUTO_REPLY"] = "true"
        key = self.client.post(self.path + "/turns", json=self.body).json()["id"]
        process_one()
        link = self.path + "/turns/" + key + "/feedback"
        detail = "/admin/turns/" + key
        path = detail + "/feedback"
        self.client.post(link, json={"rating": "incorrect"}).raise_for_status()
        data = dict(rating_time=1.0, finding="retrieval")
        self.assertEqual(self.client.post(path, json=data).status_code, 403)
        self.login("staff")
        self.assertEqual(self.client.post(path, json=data).status_code, 409)
        data["rating_time"] = self.client.get(detail).json()["feedback"]["updated"]
        self.assertEqual(self.client.post(path, json=data).status_code, 200)
        self.assertEqual(self.client.post(path, json=data).status_code, 409)
        self.assertEqual(self.client.get(detail).json()["feedback"]["reviewer"], "staff")
        queue = self.client.get("/admin/queue").json()
        self.assertEqual(queue["findings"], {"retrieval": 1})
        self.assertEqual(queue["unassessed"], 0)
        self.login("ada")
        self.client.post(link, json={"rating": "incomplete"}).raise_for_status()
        row = self.client.get(self.path).json()[0]
        self.assertNotIn("reviewer", row)
        self.assertNotIn("finding", row)
        self.assertEqual(row["state"], "published")
        self.login("staff")
        self.assertEqual(self.client.post(path, json=data).status_code, 409)
        self.assertIsNone(self.client.get(detail).json()["feedback"]["finding"])
        queue = self.client.get("/admin/queue").json()
        self.assertEqual(queue["findings"], {})
        self.assertEqual(queue["unassessed"], 1)
