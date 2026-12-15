# NanoPro Reel Maker v2.5.0 — NanoPro Web Studio (FastAPI + static dashboard)
# Deploy on Render / Railway / Fly.io / any Docker host.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive

# System media + font dependencies for FFmpeg encoding and Pillow text rendering.
RUN apt-get update && apt-get install -y --no-install-recommends \
        ffmpeg \
        fonts-dejavu-core \
        fonts-liberation \
        fonts-lohit-deva \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .

RUN pip install --upgrade pip && pip install -r webstudio/requirements-web.txt

EXPOSE 8510

# Render / Railway inject $PORT; fall back to 8510 for local `docker run`.
CMD ["sh", "-c", "uvicorn webstudio.server:app --host 0.0.0.0 --port ${PORT:-8510}"]
