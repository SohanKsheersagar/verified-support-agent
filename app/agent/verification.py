"""Verify a full answer block against one of the current approved passages."""


def check(proposal, evidence, expected, trace):
    source = proposal.get("source")
    draft = proposal.get("draft")
    if not isinstance(source, str) or not isinstance(draft, str):
        return "invalid_output"
    article = evidence.get(source)
    if article:
        trace["evidence"] = {"id": source, "version": article["version"], "answer": article["answer"]}
    valid = bool(
        article
        and proposal.get("answerable") is True
        and proposal.get("version") == article["version"]
        and proposal.get("quote") == draft == article["answer"]
        and draft.strip()
    )
    trace["verified"] = valid and source == expected
    if not valid:
        if (
            article
            and source == expected
            and "#" in source
            and proposal.get("answerable") is True
            and proposal.get("version") == article["version"]
            and proposal.get("quote") == article["answer"]
        ):
            return "paraphrase_review"
        return "unsupported"
    if source != expected:
        return "relevance_review"
    trace["version"] = article["version"]
    return None
