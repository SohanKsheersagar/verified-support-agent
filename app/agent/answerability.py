"""Local extractive QA for second-stage evidence sufficiency. Never render extracted text."""

from functools import lru_cache

MODEL = "deepset/minilm-uncased-squad2"
REVISION = "934656cdda79824eabf503ed56e15c01ddbdbe3f"


@lru_cache(maxsize=1)
def reader():
    from transformers import AutoTokenizer, AutoModelForQuestionAnswering

    config = dict(revision=REVISION, local_files_only=True, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, **config)
    model = AutoModelForQuestionAnswering.from_pretrained(MODEL, use_safetensors=True, **config)
    return tokenizer, model.eval()


def inspect_span(question, answer):
    import torch

    tokenizer, model = reader()
    encoded = tokenizer(question, answer, return_tensors="pt")
    if encoded.input_ids.shape[1] > model.config.max_position_embeddings:
        return {"status": "too_long", "suggested": False}
    indices = [i for i, segment in enumerate(encoded.sequence_ids()) if segment == 1]
    if not indices:
        return {"status": "empty", "suggested": False}
    with torch.inference_mode():
        output = model(**encoded)
    start, end = output.start_logits[0], output.end_logits[0]
    null_score = start[0] + end[0]
    scores = start[indices, None] + end[indices][None, :]
    distance = torch.arange(len(indices))[None, :] - torch.arange(len(indices))[:, None]
    best = scores.masked_fill((distance < 0) | (distance >= 48), -torch.inf).max()
    margin = float(best - null_score)
    if not torch.isfinite(best - null_score):
        raise ValueError("Invalid QA score")
    return {"status": "scored", "margin": round(margin, 3), "suggested": margin >= 8.0}
