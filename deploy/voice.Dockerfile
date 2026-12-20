FROM node:22-bookworm-slim AS speech
WORKDIR /speech
COPY package*.json ./
RUN npm ci --omit=dev --ignore-scripts --no-audit --no-fund

FROM trailhead-support:local
USER root
COPY requirements-vad.txt ./
RUN python -m pip install -r requirements-vad.txt
COPY --from=speech /usr/local/bin/node /usr/local/bin/node
COPY --from=speech /speech/node_modules ./node_modules
COPY models ./models
ENV VOICE_BACKEND=onnx SILERO_ONNX_MODEL=models/silero_vad.onnx
USER 10001:10001
