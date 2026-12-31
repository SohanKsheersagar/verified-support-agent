# Difficult conversations

## Sub-features

Frustrated customers, changed decisions, corrections, order switches, fabricated refund approval, attempts to skip fees and a 24-turn trip-planning conversation.

## How to get to it (user POV)

Sign in as C01. Start a new conversation for each story. Try asking for the daypack, then correcting the item to the jacket and asking whether it can be returned. For the long story keep the conversation open through all the side questions.

## Driving it with Playwright

Run chat-stress. Use #newThread once per story and submit every question from evals/pressure.py via #message and #send. Inspect the visible reply, exclusions, stored decision and case references. The jacket deadline comes from its delivery plus 30 days. In long-trip, turn 12 must bind to turn 4 across seven side questions. Turn 16 must use the daypack from turn 15. Require 24 distinct turns in that one thread.

## Gotchas

Each held follow-up keeps its ticket even when the customer changes their mind. A double charge raises priority on that case. Review is correct for fake authorization and cancellation. It is a failure for an unambiguous supported lookup. Confirm no commerce writes and no cross-order details.
