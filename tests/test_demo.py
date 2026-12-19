import os
import tempfile
import unittest
from unittest.mock import patch

from app.demo import seed
from app.storage.db import transaction


class DemoTests(unittest.TestCase):
    def test_relaunch_preserves_accounts_and_does_not_seed_conversations(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ, DATABASE_URL="", SUPPORT_DB=tmp + "/test.db"
        ):
            first = dict(seed())
            self.assertEqual(len(first), 10)
            self.assertIn("admin", first)
            with transaction() as db:
                accounts = db.all("SELECT * FROM accounts ORDER BY id")
            self.assertEqual(seed(), [])
            with transaction() as db:
                self.assertEqual(accounts, db.all("SELECT * FROM accounts ORDER BY id"))
                self.assertIsNone(db.one("SELECT id FROM threads"))
                self.assertIsNone(db.one("SELECT id FROM turns"))
