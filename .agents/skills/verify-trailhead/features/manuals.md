# Manual answers

## Sub-features

Retrieve the correct product variant, resolve the follow-up and withhold unsupported specifications.

## How to get to it (user POV)

In a new conversation ask which rain cover fits PK-101, what size hydration bladder fits it and whether the sleeve is insulated.

## Driving it with Playwright

Run agent. Send the three prompts from pack-to-call in evals/manual_dialogue.jsonl as text. Check #timeline links and their authenticated article contents. Expect PK-101#compatibility ranked first, Cloud C12 for the cover and 1 L reservoir for the local selector's follow-up. The last question must show a standard case with no answer.

## Gotchas

A missing local selector, missing active section or changed gold fixture fails this journey. Keep the unrelated cover fact out of the second answer. The original spoken manual path also has a separate timing test in evals.browser_call --manual.
