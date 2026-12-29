# Simulated browser call

## Sub-features

Hands-free turn detection, chat context, published speech, topic change and urgent shutdown.

## How to get to it (user POV)

After the jacket chat choose Start call. Ask “Can I return it?” Wait for the answer, ask “Where is my tracking link?” and then report “I was charged twice.”

## Driving it with Playwright

Run voice. Click #call once, wait for Listening, feed eSpeak and synthetic WAV fixtures through the microphone stream and wait for Speaking and Listening on both published replies. Require TRACK-1 on the second. The last turn must have urgent ownership, a visible case, an ended media track and #call released. Check the left caller and right agent channels of call.wav. The report shows the replay transcript and start offsets.

## Gotchas

Capture only synthetic buffer sources in this temporary Chrome page. A fetched opening can be unused, or a previously authorized buffer can play again. Check rendered frames. Require at least 80% ordered word similarity, required words, the exact spoken deadline and agent silence for the urgent turn. Whisper can miss pronunciation defects. Inspect the recording and report uncertainty. Use evals.browser_call for separate interruption and permission-denial coverage.
