"""Start the loopback-only application with a local queue worker."""

import argparse
import os
import subprocess
import sys
import uvicorn

from app.storage.accounts import seed
from app.settings import ROOT


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--showcase", action="store_true", help="Isolated fictional accounts with customer picker"
    )
    if parser.parse_args().showcase:
        from app.llm.local import installed

        os.environ.setdefault("VOICE_ASR", "metal")
        os.environ.setdefault("VOICE_PRELOAD", "true")
        if installed():
            os.environ.setdefault("MANUAL_REASONER", "local")
        os.environ.update(
            DATABASE_URL="",
            SUPPORT_DB=str(ROOT / ".local/showcase.sqlite3"),
            SUPPORT_SHOWCASE="true",
            LLM_PROVIDER="offline",
            AUTO_REPLY="true",
            USE_EMBEDDINGS="true",
            AUTO_MANUALS="true",
            MANUAL_READER="false",
            USE_PGVECTOR="false",
            MANUAL_PGVECTOR="false",
        )
    # The prepared development workspace carries a separate offline encoder cache.
    cache = ROOT / ".local/hf"
    if (cache / "hub/models--BAAI--bge-small-en-v1.5").is_dir():
        os.environ.setdefault("HF_HOME", str(cache))
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    credentials = seed()
    if credentials:
        print("New demo accounts · save these one-time credentials locally", flush=True)
        for account, password in credentials:
            print(account, password, flush=True)
    worker = subprocess.Popen([sys.executable, "-m", "app.worker"])
    try:
        uvicorn.run("app.main:app", host="127.0.0.1", port=8000, access_log=False)
    finally:
        worker.terminate()
        try:
            worker.wait(timeout=20)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.wait()


if __name__ == "__main__":
    main()
