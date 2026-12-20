"""Evaluate the separate challenge questions using both retrieval and the offline graph."""

import json
import os
from unittest.mock import patch

from app.settings import ROOT
from evals.benchmark import measure

if __name__ == "__main__":
    with patch.dict(
        os.environ,
        LLM_PROVIDER="offline",
        AUTO_REPLY="true",
        AUTO_MANUALS="true",
        MANUAL_READER="true",
        HF_HUB_OFFLINE="1",
        USE_PGVECTOR="false",
        MANUAL_PGVECTOR="false",
    ):
        rows = [json.loads(line) for line in (ROOT / "evals/challenge.jsonl").read_text().splitlines()]
        measure("challenge", rows)
