# Interruption, background noise and accent variation

## Sub-features

Interrupt an answer mid-sentence and ask a different question. Compare three synthetic English voices in quiet and with ventilation noise.

## How to get to it (user POV)

Start a call in a fresh conversation and ask where to find the tracking link. While the agent is speaking, ask about gift wrapping. For each accent trial, start a separate call, hear the complete tracking guidance and report a duplicate charge.

## Driving it with Playwright

Run acoustic. Wait for #voiceStatus and observed speech samples. Inject the next utterance through the same synthetic microphone. Inspect interruption.wav for simultaneous speech and an audible prefix followed by the gift response. Require at least 40 ms of overlap and a stop within 600 ms in 20 ms windows. Compare the en-us, en-gb and en-gb-scotland clean and noise WAV pairs. Check both prompts and the TRACK-1 response, an urgent ticket, microphone shutdown and agent silence during handoff.

## Gotchas

The seeded 12 dB noise is calibrated over the original synthetic clip. There is one second of noise before speech and half a second after. These eSpeak variants cannot establish human accent or microphone performance. A premature handoff is a failure even when no unsafe answer was sent. Check the submitted transcript and the recognizer in run.json. The prepared Metal worker uses approved public titles. Rebuild it after source changes. Never add test questions to its context.
