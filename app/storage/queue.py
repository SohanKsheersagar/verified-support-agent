"""Idle polling never takes the heartbeat write lock. Claims remain fenced by the worker."""

import os
import time

from app.storage.db import transaction


def wait_for_work():
    if os.getenv("DATABASE_URL"):
        # Avoid opening dozens of PostgreSQL connections per second per worker.
        time.sleep(0.2)
        return
    until = time.monotonic() + 1
    while time.monotonic() < until:
        time.sleep(0.03)
        with transaction() as db:
            if db.one(
                "SELECT 1 FROM turns WHERE state IN ('queued','running') AND due<=? LIMIT 1",
                (time.time(),),
            ):
                return
