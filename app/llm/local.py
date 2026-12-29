"""A single pinned offline model, reachable only on a worker-private Unix socket."""

import atexit
import hashlib
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from threading import Lock

import httpx

from app.settings import ROOT

MODEL = ROOT / ".local/manual-q4.gguf"
DIGEST = "3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597"
URL = "https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf"


def installed():
    return MODEL.is_file() and bool(shutil.which("llama-server"))


def verified(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == DIGEST


class LocalModel:
    def __init__(self):
        self.process = self.directory = self.client = None
        self.lock = Lock()

    def close(self):
        if self.client:
            self.client.close()
            self.client = None
        if self.process:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None
        if self.directory:
            self.directory.cleanup()
            self.directory = None

    def start(self):
        if self.process and self.process.poll() is None:
            return
        self.close()
        if not installed() or not verified(MODEL):
            raise OSError("Install the verified local model first")
        self.directory = tempfile.TemporaryDirectory(dir="/tmp")
        socket = self.directory.name + "/manual.sock"
        self.process = subprocess.Popen(
            [
                "llama-server",
                "-m",
                str(MODEL),
                "--host",
                socket,
                "--offline",
                "--no-ui",
                "--no-slots",
                "--log-disable",
                "--no-cache-prompt",
                "--cache-ram",
                "0",
                "--parallel",
                "1",
                "--ctx-size",
                "2048",
            ],
            env={k: os.environ[k] for k in ("HOME", "PATH", "TMPDIR") if k in os.environ},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.client = httpx.Client(
            base_url="http://localhost", transport=httpx.HTTPTransport(uds=socket), timeout=10
        )
        deadline = time.monotonic() + 40
        while self.process.poll() is None and time.monotonic() < deadline:
            try:
                if self.client.get("/health").status_code == 200:
                    return
            except httpx.ConnectError:
                pass
            time.sleep(0.1)
        raise OSError("Local inference unavailable")

    def request(self, payload):
        with self.lock:
            try:
                self.start()
                if payload is None:
                    return
                response = self.client.post("/v1/chat/completions", json=payload)
                response.raise_for_status()
                return response.json()
            except (OSError, httpx.HTTPError, ValueError):
                self.close()
                raise


server = LocalModel()
atexit.register(server.close)


def install():
    """Explicit setup only. Verify the download before making it visible to workers."""
    if MODEL.exists():
        if verified(MODEL):
            return
        raise SystemExit("Unexpected model digest. Move the existing file aside before retrying.")
    MODEL.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=MODEL.parent) as folder:
        path = Path(folder) / MODEL.name
        with httpx.stream("GET", URL, follow_redirects=True, timeout=120) as response:
            response.raise_for_status()
            with path.open("wb") as output:
                for block in response.iter_bytes(1024 * 1024):
                    output.write(block)
        if not verified(path):
            raise SystemExit("Download failed checksum verification")
        path.replace(MODEL)


if __name__ == "__main__":
    install()
    print("Verified local manual model")
