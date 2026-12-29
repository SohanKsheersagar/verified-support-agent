# Feedback and refund review

## Sub-features

Rate a published reply and ask for a transaction that staff must handle.

## How to get to it (user POV)

After the new-chat jacket answer, choose Helpful. Then send “Please issue a refund for my purchase.”

## Driving it with Playwright

Run agent. Click the last Helpful button by accessible name and verify its pressed state and the rating for that turn in reply_feedback. Match the rendered case reference to the open standard ticket for this thread. Check staff ownership, empty public answer and source, and unchanged orders, lines, cases, refunds and service events.

## Gotchas

The rating requires a published answer. A review message without a matching ticket fails. A helpful rating gives no permission to issue a refund.
