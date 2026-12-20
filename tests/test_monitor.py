import os
import tempfile
import time
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient

from app.monitor import app
from app.storage.db import initialize, transaction
from app.main import app as portal


class MonitorTests(unittest.TestCase):
    def test_only_aggregate_metrics_on_private_service(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, DATABASE_URL="", SUPPORT_DB=directory + "/db"))
        initialize()
        with transaction(True) as db:
            db.execute(
                "INSERT INTO accounts VALUES ('owner','Sensitive','customer','standard','disabled')"
            )
            db.execute("INSERT INTO threads(id,customer_id,created) VALUES ('h','owner',0)")
            db.execute(
                """INSERT INTO turns(id,thread_id,message_id,question,channel,created)
                       VALUES ('turn','h','m','private text','text',?)""",
                (time.time() - 5,),
            )
        with TestClient(app) as client:
            response = client.get("/metrics")
            self.assertEqual(response.status_code, 200)
            self.assertIn('support_turns{state="queued"} 1', response.text)
            self.assertNotIn("private text", response.text)
            self.assertNotIn("owner", response.text)
        with TestClient(portal) as client:
            self.assertEqual(client.get("/metrics").status_code, 404)
