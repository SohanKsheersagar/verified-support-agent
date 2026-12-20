"""Run the same worker test inside a dedicated, unique schema on a disposable PG server."""

import os
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg.conninfo import make_conninfo

from evals.load import recover, burst


def run():
    url = os.environ["BENCHMARK_DATABASE_URL"]
    schema = "bench_" + uuid4().hex
    with psycopg.connect(url, autocommit=True) as db:
        db.execute("CREATE SCHEMA " + schema)
        try:
            with patch.dict(
                os.environ,
                DATABASE_URL=make_conninfo(url, options=f"-c search_path={schema},public"),
                LLM_PROVIDER="offline",
                SUPPORT_OTEL="false",
                HF_HUB_OFFLINE="1",
                AUTO_REPLY="true",
                AUTO_MANUALS="true",
                USE_PGVECTOR="false",
                USE_EMBEDDINGS="false",
                MANUAL_PGVECTOR="true",
                NLI_SHADOW="false",
            ):
                recover()
                burst()
        finally:
            db.execute("DROP SCHEMA " + schema + " CASCADE")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    run()
