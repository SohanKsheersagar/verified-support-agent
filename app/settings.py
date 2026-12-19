import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL") or "BAAI/bge-small-en-v1.5"
EMBEDDING_REVISION = os.getenv("EMBEDDING_REVISION") or "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
