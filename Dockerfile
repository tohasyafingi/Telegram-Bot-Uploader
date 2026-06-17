# =============================================================================
# Multi-arch Dockerfile — optimised for ARM64 (CasaOS / Armbian)
# =============================================================================
# Build:  docker buildx build --platform linux/arm64,linux/amd64 -t telegram-video-bot .
# Run:    docker compose up -d
# =============================================================================

FROM python:3.12-slim AS base

# Prevent Python from writing .pyc files and enable unbuffered stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install minimal OS deps (curl for potential healthcheck; gcc may be needed
# by some wheels on ARM64 if pre-built binaries are unavailable)
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ---------------------------------------------------------------------------
# Application code
# ---------------------------------------------------------------------------
COPY bot/ ./bot/
COPY healthcheck.py .

# ---------------------------------------------------------------------------
# Persistent data directories (will be mounted as volumes)
# ---------------------------------------------------------------------------
RUN mkdir -p /data /storage/videos

# ---------------------------------------------------------------------------
# Healthcheck — runs every 30s, allows 10s per probe, 3 retries
# ---------------------------------------------------------------------------
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD ["python", "/app/healthcheck.py"]

# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
CMD ["python", "-m", "bot.main"]
