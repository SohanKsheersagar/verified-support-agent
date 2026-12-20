FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 HF_HOME=/models
WORKDIR /srv
COPY requirements.txt requirements-eval.txt requirements-telemetry.txt ./
RUN python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.12.1 \
    && python -m pip install -r requirements.txt -r requirements-eval.txt -r requirements-telemetry.txt \
    && python -m pip check
RUN groupadd -g 10001 support && useradd -u 10001 -g support --home-dir /tmp --no-create-home support && mkdir -p /models /srv/.local && chown -R 10001:10001 /models /srv/.local
COPY app app
COPY data data
COPY ui ui
USER 10001:10001
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
