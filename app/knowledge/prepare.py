"""Explicit initial download. Runtime processes always load local files."""

import argparse
from huggingface_hub import snapshot_download
from app.knowledge.retrieval import MODEL, REVISION


def prepare(model, revision):
    snapshot_download(
        model, revision=revision, allow_patterns=["*.json", "*.txt", "model.safetensors"], max_workers=2
    )
    print("Prepared", model, revision)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reader", action="store_true")
    args = parser.parse_args()
    prepare(MODEL, REVISION)
    if args.reader:
        from app.agent import answerability

        prepare(answerability.MODEL, answerability.REVISION)
