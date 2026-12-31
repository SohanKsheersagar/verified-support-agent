# Local setup

The [quick start](../README.md) uses the prepared Python 3.12 workspace. For a fresh checkout run these commands in the project directory.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp -n .env.example .env
```

The demo starts a worker and Uvicorn on 127.0.0.1 port 8000. Run it in a local terminal without redirecting the first-run credentials to logs. SQLite stores accounts and tickets in `.local/support.sqlite3`. To preserve an existing demo and start fresh, set `SUPPORT_DB=.local/another.sqlite3` before launch with DATABASE_URL empty. No staff self-registration.

The prepared local .env enables **AUTO_REPLY=true** for fourteen approved fictional articles and **USE_EMBEDDINGS=true**. The portable template defaults both to false. With FAQ vector retrieval off the worker selects the matching approved FAQ directly. Manual retrieval always uses local vectors and BM25. The semantic intent classifier separately requires the local BGE model. If it is unavailable, unrecognized messages go to staff and urgent classification is degraded. With automatic publication off, substantive replies go to staff. Restart the app after configuration changes.

Run `.venv/bin/python -m app.demo --showcase` for the offline profile picker. It selects .local/showcase.sqlite3 and enables scoped store replies and manual answers. Normal mode requires both AUTO_REPLY=true and AUTO_MANUALS=true for automatic manual replies. Normal mode uses password login and the configured database. Never run demo provisioning against production. See the [store walkthrough](commerce.md).

## Required local model for intent and hybrid retrieval

Install these packages and cache the pinned BGE weights once while online.

```sh
.venv/bin/python -m pip install -r requirements-eval.txt
.venv/bin/python -c 'from huggingface_hub import snapshot_download; from app.knowledge.retrieval import MODEL, REVISION; snapshot_download(MODEL, revision=REVISION, allow_patterns=["*.json","*.txt","model.safetensors"])'
for split in dev validation test; do
  HF_HUB_OFFLINE=1 .venv/bin/python -m evals.run "$split" --embeddings || break
done
.venv/bin/python -m unittest
.venv/bin/python -m app.demo
```

Set USE_EMBEDDINGS=true. The baseline keeps fourteen approved FAQ vectors in local inference. The full evaluation includes a fifteenth, staff-only article. Approval hashes in data/approved.json bind exact wording to each article. Review any edit and rerun negative tests before changing a hash.

For PostgreSQL, use a dedicated empty database and set DATABASE_URL. Run `.venv/bin/python -m app.storage.accounts` once for schema and passwords. For database vector lookup, enable the vector extension in that database, run `.venv/bin/python -m app.knowledge.index`, then set USE_PGVECTOR=true. Reindex after approved article changes and when upgrading from before v8. The new index includes the canonical question. Run schema initialization before starting upgraded workers to create reply_feedback and feedback_reviews. The app never migrates sibling databases. The separate [manual pgvector setup](operations.md) was exercised on disposable PostgreSQL 16.

## Optional local interpretation for manual questions

The prepared Mac has llama.cpp and a verified Qwen3-4B-Instruct-2507 Q4_K_M file. For a new Mac install llama.cpp with `brew install llama.cpp`. Use a build with Unix socket support. The demo was tested with build 12359. Download the pinned file once while online, then run the local evaluation.

```sh
.venv/bin/python -m app.llm.local
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.manual_quality
.venv/bin/python -m app.demo --showcase
```

The [installer](../app/llm/local.py) verifies SHA-256 before installing about 2.5 GB at `.local/manual-q4.gguf`. Model startup rechecks the file. The showcase enables local interpretation when the file and llama-server are present. Set `MANUAL_REASONER=off` to skip it. In normal mode opt in with `MANUAL_REASONER=local` and `LLM_PROVIDER=offline`. Both automatic reply switches still apply. If unavailable, reviewed forms remain eligible and other questions go to staff. No automatic download or hosted fallback runs at startup. When using the prepared workspace cache outside the launcher, first run `export HF_HOME="$PWD/.local/hf"`.

## Prepared local ONNX voice backend

The prepared workspace uses VOICE_BACKEND=onnx. The portable option uses two persistent Node workers for multilingual Whisper Small and Kokoro-82M. The prepared Apple Silicon showcase uses Metal for English Whisper and keeps Kokoro on CPU. All three workers load locally. Open the portal on localhost or HTTPS, select English and choose **Start call**. Allow microphone access. The browser detects pauses and sends final questions automatically. Silero suppresses clips without sustained speech. Speak over playback to interrupt. Use **End call** to stop. Hindi / Hinglish is experimental and output is English. Use chat if device permissions or speech models are unavailable.

For a new checkout, install the detector from the [Silero model repository](https://github.com/snakers4/silero-vad/tree/master/src/silero_vad/data) and set SILERO_ONNX_MODEL=models/silero_vad.onnx in .env. The commands below check the exact version tested in this workspace.

```sh
.venv/bin/python -m pip install -r requirements-vad.txt
mkdir -p models
curl -fL https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx -o models/silero_vad.onnx.part &&
echo "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31  models/silero_vad.onnx.part" | shasum -a 256 -c - &&
mv models/silero_vad.onnx.part models/silero_vad.onnx
.venv/bin/python -m unittest tests.test_vad
```

The detector uses [Silero's 16 kHz frame and context sizes](https://github.com/snakers4/silero-vad/blob/master/src/silero_vad/utils_vad.py). This app requires three successive 32 ms frames at probability 0.5 or above and resets state for each recording.

For a fresh installation with network access run `npm ci` and install huggingface_hub. Download [Whisper Small](https://huggingface.co/onnx-community/whisper-small_timestamped) and [Kokoro](https://huggingface.co/onnx-community/Kokoro-82M-v1.0-ONNX) using these commands in support.

```sh
.venv/bin/python - <<'PY'
from huggingface_hub import snapshot_download
for repo, weights in [
    ('onnx-community/whisper-small_timestamped', ['onnx/encoder_model_quantized.onnx', 'onnx/decoder_model_merged_quantized.onnx']),
    ('onnx-community/Kokoro-82M-v1.0-ONNX', ['onnx/model.onnx']),
]:
    snapshot_download(repo, local_dir='models/' + repo, allow_patterns=['*.json', *weights])
PY
VOICE_BACKEND=onnx AUTO_REPLY=true LLM_PROVIDER=offline .venv/bin/python -m evals.voice
```

Both English clips were exact. The four Hindi and mixed clips had transcript errors. With the new intent model, five of six reached the expected queue or reply. The Hindi refund was escalated unnecessarily. This is not a reliable multilingual evaluation.

## Apple Silicon acceleration for the ONNX profile

Keep VOICE_BACKEND=onnx and the Silero and ONNX files above. On the prepared Mac the optional native worker is already built. A new installation needs Homebrew, Xcode command line tools and a whisper.cpp installation. Run these commands from the repository root.

```sh
brew install whisper.cpp
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin -o models/ggml-small.bin.part &&
echo "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b  models/ggml-small.bin.part" | shasum -a 256 -c - &&
mv models/ggml-small.bin.part models/ggml-small.bin
sh app/speech/build_metal.sh
.venv/bin/python -m app.demo --showcase
```

The [build script](../app/speech/build_metal.sh) checks the 465 MiB model digest and compiles a local executable in `.local`. Rebuild after a Homebrew library upgrade or a change to whisper.mm. The current Metal worker receives up to 600 characters of approved public FAQ titles at process start for English recognition. It excludes greetings, introductions and thanks to avoid biasing the first words of a question. Restart it after catalog changes. The ONNX fallback uses its existing decoder. Tested on an M4 with whisper.cpp 1.9.5 and ggml 1.0.0. The installed libraries reported a newer macOS deployment target at link time. The executable worked on this machine.

The showcase defaults to `VOICE_ASR=metal` and `VOICE_PRELOAD=true`. Set `VOICE_ASR=onnx` and `VOICE_PRELOAD=false` to disable these optimizations. Normal deployments opt in explicitly. With missing files or a failed native process the worker uses local ONNX. A process failure disables Metal until restart. The first launch loads the models, compiles GPU kernels and prepares approved public openings in the background. Allow warmup before a demo. The [browser evaluation](evaluations.md) reports which English recognizer is running. No phone network, external speech service or model download is needed at call time.

## Alternative whisper.cpp and Python Kokoro backend

Set VOICE_BACKEND=cpp to select this path.

Install whisper.cpp, eSpeak NG and FFmpeg if absent. Browser calls discard utterances that exceed 29 seconds. Raw voice samples are processed locally. Use [multilingual small](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-small.bin) with the published checksum.

```sh
mkdir -p models
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.bin -o models/ggml-small.bin.part &&
echo "1be3a9b2063867b937e64e2ec7483364a79917e157fa98c5d94b5c1fffea987b  models/ggml-small.bin.part" | shasum -a 256 -c - &&
mv models/ggml-small.bin.part models/ggml-small.bin
.venv/bin/python -m pip install -r requirements-voice.txt
.venv/bin/python -c 'from app.speech.voice import synthesize; print(len(synthesize("Welcome to Trailhead.")))'
AUTO_REPLY=true LLM_PROVIDER=offline .venv/bin/python -m evals.voice
```

[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) downloads model data at first initialization. Use the English af_heart voice for output. Set WHISPER_VAD_MODEL to a local [Silero ggml model](https://huggingface.co/ggml-org/whisper-vad/tree/main) to enable silence detection during Whisper processing. This does not end microphone capture automatically.

The six synthetic WAV files cover English, Hindi and mixed speech. Regenerate with `.venv/bin/python -m evals.voice --generate`. The voice evaluation reports actual transcript and expected text and checks routing. Review transcript quality separately, especially numbers and negation. Hindi and Hinglish do not have full automatic reply coverage.

## Optional drafting

See [provider configuration and tradeoffs](choices.md). The local .env selects LLM_PROVIDER=offline. The original GEMINI_ENABLED and GEMINI_MODEL settings are recognized as legacy fallbacks when the new provider or model is unspecified. Use only synthetic input and verify billing settings before enabling a hosted provider. The provider receives the approved question and evidence, which may include a final transcript. Raw microphone audio stays local.

The worker stores the latest decision trace per turn. The console shows counts, queue state, first-decision latency, worker heartbeat and review history. Keep the demo on loopback.

## Optional OpenTelemetry export

Local staff traces require no external service. For a separate collector install `.venv/bin/python -m pip install -r requirements-telemetry.txt`, configure OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS privately, then set SUPPORT_OTEL=true and restart the worker. Use a trusted endpoint. Follow the [collector and Langfuse references](integration.md). Check for a support.turn span and child node durations. The adapter intentionally omits question text, drafts and customer IDs. Delivery was verified against an isolated self-hosted instance. See the [probe and production settings](operations.md).

## Optional local diagnostics and expanded evaluation

Cache the QA reader once for the benchmark. Set MANUAL_READER=true to record advisory span margins. The showcase enables it automatically. If unavailable, uncovered questions stay with staff. Use the [neural comparison](neural.md) and [NLI setup](grounding.md) for their separate model downloads. Set NLI_SHADOW=true to enable claim diagnostics in the worker. These optional models do not send customer data to an API.

~~~sh
.venv/bin/python -c 'from huggingface_hub import snapshot_download; from app.agent.answerability import MODEL, REVISION; snapshot_download(MODEL, revision=REVISION, allow_patterns=["*.json","*.txt","model.safetensors"])'
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.benchmark
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.challenge
HF_HUB_OFFLINE=1 .venv/bin/python -m evals.challenge --audit
~~~

For external bearer authentication, database provisioning, cache strategy and readiness see the [operating guide](operations.md). Use the demo launcher only with AUTH_MODE=demo.
