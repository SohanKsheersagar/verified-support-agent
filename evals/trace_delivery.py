"""Send one synthetic turn to a configured Langfuse project and check trace readback."""

import os
import time
from base64 import b64encode
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import quote, urlsplit

import httpx


def run():
    base = os.environ["LANGFUSE_BASE_URL"].rstrip("/")
    address = urlsplit(base)
    if address.scheme != "https" and address.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("Use HTTPS for remote collectors")
    auth = (os.environ["LANGFUSE_PUBLIC_KEY"], os.environ["LANGFUSE_SECRET_KEY"])
    header = quote("Basic " + b64encode(":".join(auth).encode()).decode(), safe="")
    with TemporaryDirectory() as tmp, patch.dict(
        os.environ,
        SUPPORT_OTEL="true",
        DATABASE_URL="",
        SUPPORT_DB=tmp + "/smoke.sqlite3",
        LLM_PROVIDER="offline",
        AUTO_REPLY="true",
        USE_PGVECTOR="false",
        USE_EMBEDDINGS="false",
        OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=base + "/api/public/otel/v1/traces",
        OTEL_EXPORTER_OTLP_TRACES_HEADERS="Authorization=" + header,
    ):
        from app.agent.telemetry import tracer, span
        from app.storage.db import initialize, transaction
        from app.worker import process_one
        from opentelemetry import trace

        initialize()
        with transaction(True) as db:
            db.execute("INSERT INTO accounts VALUES ('smoke','Smoke','customer','standard','disabled')")
            db.execute("INSERT INTO threads(id,customer_id,created) VALUES ('h','smoke',0)")
            db.execute(
                """INSERT INTO turns(id,thread_id,message_id,question,channel,created)
                VALUES ('turn','h','msg','Is return shipping always free?','text',?)""",
                (time.time(),),
            )
        with span("probe") as root:
            if root is None or not process_one():
                raise RuntimeError("No trace or worker")
            key = trace.format_trace_id(root.get_span_context().trace_id)
        with transaction() as db:
            if db.one("SELECT state FROM turns")["state"] != "published":
                raise RuntimeError("Synthetic FAQ did not publish")
        tracer().span_processor.force_flush()
        for _ in range(30):
            response = httpx.get(
                base + "/api/public/v2/observations", params={"traceId": key}, auth=auth, timeout=5
            )
            if response.status_code == 200:
                data = response.json()
                names = {o["name"] for o in data["data"] if o["traceId"] == key}
                if {
                    "support.turn",
                    "support.route",
                    "support.faq",
                    "support.verify",
                    "support.draft",
                } <= names:
                    if "Is return shipping always free?" in response.text:
                        raise ValueError("Unexpected question text in trace")
                    print("Verified Langfuse trace", key, sorted(names))
                    return
            elif response.status_code != 404:
                raise RuntimeError(f"Langfuse readback returned {response.status_code}")
            time.sleep(2)
        raise TimeoutError("Trace delivery incomplete")


if __name__ == "__main__":
    run()
