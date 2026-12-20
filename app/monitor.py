"""Internal-only, low-cardinality Prometheus endpoint. Never return ticket data."""

import time
from fastapi import FastAPI
from fastapi.responses import PlainTextResponse
from app.storage.db import transaction

app = FastAPI(openapi_url=None, docs_url=None, redoc_url=None)
STATES = ("queued", "running", "review", "escalate", "published")


@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    now = time.time()
    with transaction() as db:
        pulse = db.one("SELECT updated FROM heartbeat WHERE id='worker'")
        totals = db.all("SELECT state,COUNT(*) AS total FROM turns GROUP BY state")
        oldest = db.one("SELECT MIN(created) AS oldest FROM turns WHERE state='queued'")["oldest"]
        expired = db.one("SELECT COUNT(*) AS n FROM turns WHERE state='running' AND due<=?", (now,))["n"]
    counts = {row["state"]: row["total"] for row in totals}
    lines = ["# TYPE support_turns gauge"]
    for state in STATES:
        lines.append(f'support_turns{{state="{state}"}} {counts.get(state,0)}')
    lines.extend(
        [
            "# TYPE support_worker_last_seen_seconds gauge",
            f"support_worker_last_seen_seconds {pulse['updated'] if pulse else 0}",
            "# TYPE support_queue_oldest_seconds gauge",
            f"support_queue_oldest_seconds {max(0,now-oldest) if oldest is not None else 0}",
            "# TYPE support_expired_leases gauge",
            f"support_expired_leases {expired}",
        ]
    )
    return "\n".join(lines) + "\n"
