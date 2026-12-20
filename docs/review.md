# Human review of synthetic manual questions

The project owner supplied two decisions on 20 December 2026. For the first, the question “Does the sleeve keep water cold?” appeared alongside PK-101. The stored question includes the product ID to carry that context into a single-turn replay. The owner chose review because reservoir size establishes nothing about insulation. For the second, the owner authorized sending the verified compatibility passage for the rain-cover question. These are two development examples from one reviewer. They cannot estimate general accuracy.

## Replay

After [local setup](setup.md), run the following command.

~~~sh
.venv/bin/python -m evals.reviewed check
~~~

The command validates IDs, provenance fields and current public evidence hashes. It passes only the question and a standard unowned context to the offline graph. A send must publish the exact approved passage with the expected ID, version and verification flag. A review must withhold reply and source. A mismatch or stale passage exits nonzero. This checks graph decisions before SQL publication.

## Add a reviewed example

Use synthetic questions only. Choose a current manual section from [the corpus](../data/knowledge.jsonl). Evaluate the actual question against that section before looking at the agent's output. Use a stable pseudonym, a unique case ID and an explanation without personal data.

~~~sh
.venv/bin/python -m evals.reviewed add --id example-care --reviewer reviewer01 \
  --source 'PK-101#care' --question 'How should I dry the PK-101?'
~~~

The command displays the evidence and asks for an explicit **send** or **review** decision and a rationale. Send authorizes the full passage only when it directly answers the question. Select review for missing details, conflicting evidence or unsafe requests. The resulting record goes into [reviewed.jsonl](../evals/reviewed.jsonl). Review the diff and rerun the check. A failing decision is useful evidence for improving routing. Do not change a label simply to make the test pass.

Reviewer names are self-attested. Use code review to confirm provenance. When a source changes, have a human read the replacement and decide again. Archive stale rows in version history and replace them with newly reviewed rows before extending the file. Never refresh hashes automatically. Keep the evaluation file outside the runtime index and prompts.
