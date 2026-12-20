"""Evaluate the separate challenge questions using both retrieval and the offline graph."""

import argparse
import json
import os
from unittest.mock import patch

from app.settings import ROOT
from evals.benchmark import measure

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true")
    label = "audit" if parser.parse_args().audit else "challenge"
    with patch.dict(
        os.environ,
        LLM_PROVIDER="offline",
        AUTO_REPLY="true",
        AUTO_MANUALS="true",
        MANUAL_READER="true",
        HF_HUB_OFFLINE="1",
        USE_PGVECTOR="false",
        SUPPORT_OTEL="false",
        NLI_SHADOW="false",
        MANUAL_PGVECTOR="false",
    ):
        rows = [json.loads(line) for line in (ROOT / f"evals/{label}.jsonl").read_text().splitlines()]
        measure(label, rows)
