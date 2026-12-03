# Chess Coach in a container: the board, the Stockfish engine, and the AI coach in one image.
#
#   docker build -t chess-coach .
#   docker run --rm -p 127.0.0.1:8765:8765 -v chess-data:/data chess-coach
#
# Then open http://127.0.0.1:8765. The AI is plug-and-play: point Settings -> AI at any
# OpenAI-compatible endpoint (Ollama, LM Studio, llama.cpp, LiteLLM, OpenRouter, ...). See the
# README's "Docker" section for the host.docker.internal caveat when the model server runs on
# your machine rather than in a container.
FROM python:3.12-slim

# Stockfish is a separate GPL-3.0 program invoked as a subprocess (not linked into this app), so
# installing it here does not change this project's MIT licence. Debian's package is a generic
# x86-64 build; on Apple Silicon it runs under emulation, which is fine for analysis but slower
# than a native engine. Set STOCKFISH_PATH to a native binary to override.
RUN apt-get update \
    && apt-get install -y --no-install-recommends stockfish ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    # Keep history, the analysis cache and settings.json on a volume, not in the image layer.
    CHESS_DATA_DIR=/data \
    # Bind every interface INSIDE the container; the published port decides who can reach it.
    CHESS_WEB_HOST=0.0.0.0 \
    CHESS_WEB_PORT=8765 \
    # No browser to open, and no self-exit when a tab closes (there is no launcher window here).
    CHESS_WEB_OPEN=0 \
    CHESS_APP_MODE=0 \
    # The host's browser arrives through the Docker bridge, so its peer address is never loopback.
    # Without this the app would demand a pairing scan for a single-user local container. Safe only
    # because the port is published to 127.0.0.1 (see the run command above) — do not publish it to
    # 0.0.0.0 with this set, or anyone on your network gets the board and your saved API keys.
    CHESS_TRUST_ALL_CLIENTS=1

WORKDIR /app

# Dependencies first, so a source edit doesn't re-run pip.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY server/ ./server/
COPY frontend/ ./frontend/
COPY scripts/ ./scripts/
COPY pyproject.toml LICENSE ./

# Run as a non-root user that owns the data volume. Created before the volume is mounted, so a
# fresh named volume inherits this ownership; a bind mount needs the same uid (see README).
RUN useradd --create-home --uid 1000 chess \
    && mkdir -p /data \
    && chown -R chess:chess /data /app
USER chess

VOLUME ["/data"]
EXPOSE 8765

# The board is up when /api/app-config answers. start-period covers the first Stockfish launch.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8765/api/app-config', timeout=4).status == 200 else 1)"

# run_web.py is the entry point that applies settings.json (see issue #1) — never a bare uvicorn.
CMD ["python", "scripts/run_web.py", "--serve"]
