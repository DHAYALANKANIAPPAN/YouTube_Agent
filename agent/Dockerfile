# syntax=docker/dockerfile:1
FROM python:3.11-slim
WORKDIR /srv/agent
COPY requirements.txt .
RUN --mount=from=ghcr.io/astral-sh/uv:0.13.12,source=/uv,target=/bin/uv \
    uv pip install --system --no-cache -r requirements.txt
COPY app ./app
USER 65534
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
