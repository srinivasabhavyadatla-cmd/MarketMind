# syntax=docker/dockerfile:1

ARG PYTHON_VERSION=3.14
FROM python:${PYTHON_VERSION}-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt


FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    HOST=0.0.0.0 \
    PORT=8000 \
    FASTAPI_PORT=8001 \
    DATABASE_PATH=/app/data/marketmind.db \
    CHROMA_PERSIST_DIR=/app/data/chroma_db

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv

# Create non-root runtime user and mount directories for persisted host volumes
RUN groupadd --gid 1000 appgroup \
    && useradd --uid 1000 --gid appgroup --shell /bin/bash --create-home appuser \
    && mkdir -p /app/data /app/mlruns /app/models_artifacts /app/.cache/huggingface \
    && chown -R appuser:appgroup /app

# Copy only backend application source (secrets/data excluded via .dockerignore)
COPY --chown=appuser:appgroup . /app/

ENV HF_HOME=/app/.cache/huggingface

USER appuser

EXPOSE 8000 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, urllib.request; p = os.getenv('HEALTHCHECK_PORT', os.getenv('PORT', '8000')); urllib.request.urlopen(f'http://127.0.0.1:{p}/api/health', timeout=4)"

# Default entrypoint runs the existing WSGI backend on port 8000;
# docker-compose overrides command cleanly for FastAPI (port 8001).
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "120", "main:app"]
