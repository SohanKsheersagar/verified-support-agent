"""Exercise explicit model installation without network or a large fixture."""

import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app.llm import local


class Installation(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "cache/model.gguf"
        self.enterContext(patch.object(local, "MODEL", self.path))
        self.enterContext(patch.object(local, "DIGEST", hashlib.sha256(b"pinned").hexdigest()))
        self.download = self.enterContext(patch.object(httpx, "stream"))

    def respond(self, content):
        self.download.return_value.__enter__.return_value = httpx.Response(
            200, request=httpx.Request("GET", local.URL), content=content
        )

    def test_only_verified_file_becomes_available(self):
        self.respond(b"corrupt")
        with self.assertRaises(SystemExit):
            local.install()
        self.assertEqual(list(self.path.parent.iterdir()), [])
        self.respond(b"pinned")
        local.install()
        local.install()
        self.assertEqual(self.path.read_bytes(), b"pinned")
        self.assertEqual(self.download.call_count, 2)

    @patch("app.llm.local.subprocess.Popen")
    @patch("app.llm.local.shutil.which", return_value="llama-server")
    def test_existing_unverified_file_never_runs_or_gets_overwritten(self, which, popen):
        self.path.parent.mkdir()
        self.path.write_bytes(b"different file")
        with self.assertRaises(OSError):
            local.LocalModel().request(None)
        with self.assertRaises(SystemExit):
            local.install()
        self.assertEqual(self.path.read_bytes(), b"different file")
        self.download.assert_not_called()
        popen.assert_not_called()
