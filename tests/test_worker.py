import os
import tempfile
import unittest
from unittest.mock import patch

from app import worker
from app.storage.db import initialize, transaction


class Worker(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, SUPPORT_DB=directory.name + "/worker.db", DATABASE_URL="")
        env.start()
        self.addCleanup(env.stop)
        initialize()
        with transaction(True) as db:
            db.execute("INSERT INTO accounts VALUES ('a','Ada','customer','standard','unused')")
            db.execute("INSERT INTO threads(id,customer_id,created) VALUES ('h','a',0)")
            db.execute("""INSERT INTO turns(id,thread_id,message_id,question,channel,created)
                          VALUES ('t','h','m','Question','text',0)""")

    def row(self):
        with transaction() as db:
            return db.one("SELECT * FROM turns")

    def expire(self):
        with transaction(True) as db:
            db.execute("UPDATE turns SET due=0")

    def test_reclaim_discards_old_result(self):
        old = worker._claim()
        self.expire()
        self.assertTrue(worker.process_one(lambda turn: {"state": "escalate", "reason": "Urgent"}))
        worker._finish(old, {"state": "review", "reason": "Old"})
        self.assertEqual(self.row()["state"], "escalate")
        self.assertFalse(worker.process_one())

    def test_staff_takeover_during_evaluation(self):
        def evaluate(turn):
            with transaction(True) as db:
                db.execute("UPDATE threads SET ownership='review'")
            return {"state": "published", "reason": "", "reply": "Answer"}

        worker.process_one(evaluate)
        self.assertEqual((self.row()["state"], self.row()["reply"]), ("review", ""))

    def test_bounded_failures(self):
        def fail(turn):
            raise RuntimeError("private detail")

        for expected in ("queued", "queued", "review"):
            worker.process_one(fail)
            self.assertEqual(self.row()["state"], expected)
            self.expire()
        self.assertEqual(self.row()["attempts"], 3)
        self.assertFalse(worker.process_one())
