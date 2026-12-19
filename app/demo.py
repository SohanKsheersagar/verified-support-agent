"""Start the loopback-only application with a local queue worker."""

import subprocess
import sys
import uvicorn

from app.storage.accounts import seed


def main():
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
