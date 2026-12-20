# Run the monitored demo

Use Docker Compose on a local machine with space for CPU model weights and images. The build and initialization need network access. The running demo uses synthetic accounts, offline answers and automatic publication for verified FAQs and eligible manual questions. It does not use the host Gemini key.

## First start

From the repository root, run these commands once. The first creates random database passwords and refuses to replace existing ones. To change ports before startup, add SUPPORT_PORT and PROMETHEUS_PORT to .local/stack.env. Defaults are 8000 and 9090.

~~~sh
python3 deploy/new_env.py
docker compose --env-file .local/stack.env up -d --build
docker compose --env-file .local/stack.env ps -a
~~~

Wait for initialization to exit successfully and the API to become healthy. Initialization prepares the pinned public BGE encoder and indexes the approved corpus in PostgreSQL with pgvector. If startup fails, inspect the initialization logs before seeding accounts.

~~~sh
umask 077
test ! -e .local/stack-logins && docker compose --env-file .local/stack.env exec -T api python -m app.storage.accounts > .local/stack-logins
~~~

Keep both files private. The login file holds one-time provisioning output. Open http://127.0.0.1:8000 and use C01 and admin in separate browser profiles. Try “What rain cover should I buy for my PK-101?” followed by “How do I clean it?” Inspect the staff trace for the change from compatibility to care.

## Optional speech

Prepare the local Whisper, Kokoro and Silero files using [setup](setup.md). Build the text image first. The override embeds those model files in the API image. Keep the image local. Repeat the build after changing the base image or models.

~~~sh
docker compose --env-file .local/stack.env -f compose.yaml -f compose.voice.yaml build api
docker compose --env-file .local/stack.env -f compose.yaml -f compose.voice.yaml up -d --no-build --no-deps api
~~~

After the first Prometheus scrape, run the [smoke test](../deploy/smoke.py) from the host Python environment with httpx installed. It creates a synthetic conversation, checks both published sources and queries monitoring. Add --voice to test a recording through transcription, answer generation and WAV playback. Use --port and --prometheus for custom ports.

~~~sh
.venv/bin/python deploy/smoke.py
~~~

## Monitoring and restart

Open http://127.0.0.1:9090/alerts. Prometheus retains aggregate metrics in a named volume with limits of 14 days and 256 MB. The [rules](../deploy/rules.yml) detect a silent worker, aging queue, expired leases and a failed scrape. There is no external paging service. If an alert fires, inspect service health and worker logs, then check queue age and heartbeat after recovery. Avoid sharing logs containing customer details.

Use the same Compose files for shutdown and restart. Omit both -f options for text only.

~~~sh
docker compose --env-file .local/stack.env -f compose.yaml -f compose.voice.yaml down
docker compose --env-file .local/stack.env -f compose.yaml -f compose.voice.yaml up -d --no-build
~~~

Named volumes persist across shutdown. Avoid down -v. Reuse the same secrets and accounts. Keep ports on loopback. Before any public rollout, complete the [release checklist](plan.md), including identity, alert delivery and restore drills.
