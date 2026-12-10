# beacon-dl — non-root image; downloads to /downloads, state to /data.
FROM python:3.14-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /uvx /usr/local/bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PLAYWRIGHT_BROWSERS_PATH=/app/.playwright

WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src/ ./src/
RUN uv sync --frozen --no-dev --no-editable && \
    /app/.venv/bin/playwright install chromium

FROM python:3.14-slim

# ffmpeg: muxing. Remaining libs: Playwright Chromium runtime deps.
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libnss3 \
    libnspr4 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libdrm2 \
    libdbus-1-3 \
    libxkbcommon0 \
    libatspi2.0-0 \
    libxcomposite1 \
    libxdamage1 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    fonts-liberation \
    fonts-noto-color-emoji \
    && rm -rf /var/lib/apt/lists/*

RUN groupadd --system beacon && useradd --system --gid beacon --home-dir /app beacon

COPY --from=builder --chown=beacon:beacon /app/.venv /app/.venv
COPY --from=builder --chown=beacon:beacon /app/.playwright /app/.playwright
RUN mkdir -p /app/playwright_profile /downloads /data && chown -R beacon:beacon /app /downloads /data

USER beacon
WORKDIR /app

ENV PATH="/app/.venv/bin:$PATH" \
    PLAYWRIGHT_BROWSERS_PATH=/app/.playwright \
    DOWNLOAD_PATH=/downloads \
    COOKIE_PATH=/data/beacon_cookies.txt \
    HISTORY_DB_PATH=/data/.beacon-dl-history.db \
    PYTHONUNBUFFERED=1

VOLUME ["/downloads", "/data"]
ENTRYPOINT ["beacon-dl"]
CMD ["--help"]
