"""Offline queue stress and crash recovery with a disposable SQLite database."""

import json
import os
import tempfile
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from app import worker
from app.agent.engine import evaluate
from app.knowledge.catalog import catalog
from app.storage.db import initialize, transaction
from evals.benchmark import latency

WORKERS = 4
COUNT = 80
MANUAL = "Which cover fits PK-101 in a downpour?"
SOURCE = "PK-101#compatibility"


def enqueue(db, key, question):
    now = time.time()
    db.execute("INSERT INTO threads(id,customer_id,created) VALUES (?,'a',?)", (key, now))
    db.execute(
        """INSERT INTO turns(id,thread_id,message_id,question,channel,created)
                  VALUES (?,?,'m',?,'text',?)""",
        (key, key, question, now),
    )


def recover():
    initialize()
    with transaction(True) as db:
        db.execute("INSERT INTO accounts VALUES ('a','Ada','customer','standard','unused')")
        db.execute("CREATE TABLE publications(turn_id TEXT)")
        if db.postgres:
            db.execute("""CREATE FUNCTION record_publication() RETURNS trigger LANGUAGE plpgsql AS $$
                     BEGIN INSERT INTO publications VALUES (NEW.id); RETURN NEW; END $$""")
            db.execute(
                """CREATE TRIGGER count_publication AFTER UPDATE OF state ON turns
                        FOR EACH ROW WHEN (NEW.state='published') EXECUTE FUNCTION record_publication()"""
            )
        else:
            db.execute("""CREATE TRIGGER count_publication AFTER UPDATE OF state ON turns
                      WHEN NEW.state='published' BEGIN
                      INSERT INTO publications VALUES (NEW.id); END""")
        enqueue(db, "lost", MANUAL)

    old = worker._claim()
    assert old["attempts"] == 1 and worker._claim() is None
    with transaction(True) as db:
        db.execute("UPDATE turns SET due=0 WHERE id='lost'")

    def recovered(turn):
        assert turn["lease"] != old["lease"] and turn["attempts"] == 2
        worker._finish(old, dict(state="review", reason="stale while running"))
        return evaluate(turn)

    assert worker.process_one(recovered)
    worker._finish(old, dict(state="review", reason="stale after commit"))
    with transaction() as db:
        row = db.one("SELECT * FROM turns WHERE id='lost'")
        assert row["state"] == "published" and row["source"] == SOURCE
        assert row["attempts"] == 2 and row["revision"] == 1 and row["lease"] is None
        assert db.one("SELECT ownership FROM threads WHERE id='lost'")["ownership"] == ""
        assert len(db.all("SELECT * FROM publications")) == 1
    print("Expired lease reclaimed, two stale completions discarded, one publication.")


def burst():
    faq = catalog()["RET-1"]["question"]
    expected = {str(i): SOURCE if i % 2 else "RET-1" for i in range(COUNT)}
    barrier = threading.Barrier(WORKERS, timeout=30)

    def drain():
        seen = []

        def track(turn):
            seen.append(turn["id"])
            if len(seen) == 1:
                barrier.wait()
            return evaluate(turn)

        while worker.process_one(track):
            pass
        return seen

    with transaction(True) as db:
        for key, source in expected.items():
            enqueue(db, key, MANUAL if source == SOURCE else faq)
    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = [pool.submit(drain) for _ in range(WORKERS)]
        claims = [f.result() for f in futures]
    elapsed = time.perf_counter() - start
    assert all(claims)
    assert Counter(key for batch in claims for key in batch) == Counter(expected.keys())
    with transaction() as db:
        rows = db.all("SELECT * FROM turns WHERE id!='lost'")
        events = db.all("SELECT turn_id FROM publications WHERE turn_id!='lost'")
    assert len(rows) == COUNT and Counter(e["turn_id"] for e in events) == Counter(expected.keys())
    for row in rows:
        assert row["source"] == expected[row["id"]] and row["reply"] and row["state"] == "published"
        assert row["attempts"] == row["revision"] == 1 and row["lease"] is None
        assert json.loads(row["trace"])["workflow"] == "langgraph"
    assert not worker.process_one()
    print(f"{WORKERS} workers processed {[len(c) for c in claims]} turns.")
    print(f"{COUNT} unique publications in {elapsed:.3f} s ({COUNT/elapsed:.1f} turns/s).")
    print(
        "Queue-to-decision p50 / p95 ms",
        latency([(row["finished"] - row["created"]) * 1000 for row in rows]),
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions for this benchmark")
    with tempfile.TemporaryDirectory() as folder, patch.dict(
        os.environ,
        SUPPORT_DB=folder + "/load.db",
        DATABASE_URL="",
        LLM_PROVIDER="offline",
        HF_HUB_OFFLINE="1",
        SUPPORT_OTEL="false",
        AUTO_REPLY="true",
        AUTO_MANUALS="true",
        USE_PGVECTOR="false",
        USE_EMBEDDINGS="false",
        MANUAL_PGVECTOR="false",
        NLI_SHADOW="false",
    ):
        recover()
        burst()
