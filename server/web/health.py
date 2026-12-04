"""Health checks for the dashboard (`GET /api/health`).

Each check is a self-contained probe that returns one row: a stable `id`, a human `label`, a
`status` of ``ok`` / ``warn`` / ``fail`` / ``off``, a one-line `detail` for the UI, and optional
`meta` (path, version, counts) the dashboard renders as a sub-line.

Design rules, learned from the rest of this codebase:

* **Never raise.** A health endpoint that 500s is the least useful thing to have when the app is
  broken. Every probe is wrapped and degrades to a ``fail`` row carrying the exception text.
* **Bounded cost.** The dashboard polls, so no probe may block for long: the engine gets a depth-8
  search (tens of milliseconds) on a fixed position, and the AI probe shares the short timeouts
  already used by ``/api/ollama/models``. Network reachability reuses the cached
  ``routes_board._probe_online`` rather than adding a second HEAD per page view.
* **A check that is legitimately off is not a failure.** No AI endpoint configured is ``off``, not
  ``fail``; offline with no internet is ``warn``, not ``fail``. ``ok`` means "working as
  configured", so the overall verdict only fails on real breakage.
"""
from __future__ import annotations

import os
import shutil
import sys
import time
from typing import Any, Callable

from server import config

# Statuses, worst last. The overall verdict is the worst row that counts toward it.
OK = "ok"
WARN = "warn"
FAIL = "fail"
OFF = "off"

_RANK = {OK: 0, OFF: 0, WARN: 1, FAIL: 2}

# A fixed, quiet position (the starting board) for the engine probe. Depth 8 is enough to prove the
# process launches, speaks UCI and returns a score — and cheap enough to poll.
_PROBE_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
_PROBE_DEPTH = 8

# Process start time, so the dashboard can show uptime without touching the session lifecycle.
_STARTED_AT = time.time()


def _row(
    check_id: str,
    label: str,
    status: str,
    detail: str,
    *,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {"id": check_id, "label": label, "status": status, "detail": detail, "meta": meta or {}}


def _guarded(
    check_id: str,
    label: str,
    fn: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """Run one probe, converting any exception into a ``fail`` row instead of a 500."""
    started = time.perf_counter()
    try:
        row = fn()
    except Exception as exc:  # noqa: BLE001 - a health probe must never take the endpoint down
        row = _row(check_id, label, FAIL, f"{type(exc).__name__}: {exc}")
    row["ms"] = round((time.perf_counter() - started) * 1000, 1)
    return row


# --- individual probes ---------------------------------------------------------------------------


def _check_app() -> dict[str, Any]:
    from server.core import history as history_mod

    try:
        games = len(history_mod.load_records())
    except Exception:  # noqa: BLE001 - the count is decoration; the app itself is up
        games = 0
    uptime = int(time.time() - _STARTED_AT)
    return _row(
        "app",
        "Application",
        OK,
        f"{config.APP_NAME} v{config.APP_VERSION} · up {_fmt_uptime(uptime)}",
        meta={
            "version": config.APP_VERSION,
            "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "uptime_seconds": uptime,
            "games_analysed": games,
        },
    )


def _check_engine() -> dict[str, Any]:
    """Resolve the binary, then actually run a short search — a file on PATH can still be broken."""
    from server.core import engine

    path = config.STOCKFISH_PATH
    resolved = shutil.which(path) or (path if os.sep in path else "")
    if not resolved:
        return _row(
            "engine",
            "Stockfish engine",
            FAIL,
            "Not found — analysis is unavailable.",
            meta={"hint": config.stockfish_install_hint()},
        )
    result = engine.analyse(_PROBE_FEN, depth=_PROBE_DEPTH, multipv=1)
    line = result.best
    score = f"mate {line.mate}" if line.mate is not None else f"{line.cp} cp"
    return _row(
        "engine",
        "Stockfish engine",
        OK,
        f"Responding · best line evaluates to {score}",
        meta={
            "path": resolved,
            "depth": _PROBE_DEPTH,
            "threads": config.ENGINE_THREADS,
            "hash_mb": config.ENGINE_HASH_MB,
            "pool": config.ENGINE_POOL_SIZE,
            "sweep_workers": config.SWEEP_WORKERS,
            "score": score,
        },
    )


def _check_ai() -> dict[str, Any]:
    """Is the configured AI backend reachable? Any OpenAI-compatible server counts, not just Ollama."""
    base = (config.LOCAL_LLM_BASE_URL or "").strip().rstrip("/")
    if not base:
        if (config.ANTHROPIC_API_KEY or "").strip():
            return _row(
                "ai",
                "AI coach model",
                OK,
                f"Anthropic API · {config.ANTHROPIC_MODEL or 'default model'}",
                meta={"kind": "anthropic"},
            )
        return _row(
            "ai",
            "AI coach model",
            OFF,
            "No AI endpoint configured — the engine review still works, "
            "but the written coach summary is off. Set one in Settings.",
            meta={"kind": "none"},
        )

    import httpx

    from server.web.routes_settings import _probe_models

    paths = ["/api/tags", "/models"] if base.endswith("/v1") else ["/api/tags", "/models", "/v1/models"]
    last_error = ""
    for suffix in paths:
        try:
            resp = httpx.get(f"{base}{suffix}", timeout=httpx.Timeout(3.0, connect=1.5))
        except Exception as exc:  # noqa: BLE001 - connection refused is the answer we want to report
            last_error = f"{type(exc).__name__}: {exc}"
            break  # nothing is listening on this host:port, the other paths can't do better
        if not 200 <= resp.status_code < 300:
            last_error = f"HTTP {resp.status_code}"
            continue
        models = _probe_models(resp)
        if models is None:
            last_error = "a page with no model list"
            continue
        model = (config.LOCAL_LLM_MODEL or "").strip()
        detail = f"{len(models)} model(s) at {base}"
        if model:
            detail += f" · using {model}"
            if model not in models:
                return _row(
                    "ai",
                    "AI coach model",
                    WARN,
                    f"{model} is not offered by {base} (it serves {', '.join(models[:4]) or 'none'}). "
                    "Pick another model in Settings.",
                    meta={"base_url": base, "model": model, "models": models[:20]},
                )
        return _row(
            "ai",
            "AI coach model",
            OK,
            detail,
            meta={"base_url": base, "model": model, "models": models[:20]},
        )
    return _row(
        "ai",
        "AI coach model",
        FAIL,
        f"No model server answered at {base} (last probe: {last_error}). "
        "Is Ollama / LM Studio running?",
        meta={"base_url": base, "error": last_error},
    )


def _check_network() -> dict[str, Any]:
    from server.web import routes_board

    online = routes_board._probe_online()
    if online:
        return _row("network", "Internet", OK, "Reachable — Lichess / chess.com import works.")
    return _row(
        "network",
        "Internet",
        WARN,
        "Offline — importing games from Lichess/chess.com won't work, but analysing a PGN will.",
    )


def _check_storage() -> dict[str, Any]:
    """Data dir exists, is writable, and report what's in it. The app is useless if this fails."""
    data_dir = config.DATA_DIR
    try:
        os.makedirs(data_dir, exist_ok=True)
        probe = os.path.join(data_dir, ".health-probe")
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("ok")
        os.remove(probe)
    except OSError as exc:
        return _row(
            "storage",
            "Data folder",
            FAIL,
            f"Not writable: {exc}",
            meta={"path": data_dir},
        )

    history_dir = os.path.join(data_dir, "history")
    cache_dir = os.path.join(data_dir, "analysis-cache")
    return _row(
        "storage",
        "Data folder",
        OK,
        f"{_dir_size_mb(data_dir):.1f} MB on disk",
        meta={
            "path": data_dir,
            "history_games": _count_files(os.path.join(history_dir, "games.jsonl")),
            "cached_analyses": _count_dir(cache_dir),
        },
    )


def _check_settings() -> dict[str, Any]:
    """Warn when settings.json exists but wasn't applied — the misleading-error bug (#1)."""
    path = os.path.join(config.DATA_DIR, "settings.json")
    if not os.path.isfile(path):
        return _row("settings", "Saved settings", OFF, "None saved yet — using environment defaults.")
    from server.core import settings as settings_mod

    applied = getattr(settings_mod, "APPLIED_FROM_DISK", False)
    if applied:
        return _row("settings", "Saved settings", OK, "Loaded from disk.", meta={"path": path})
    return _row(
        "settings",
        "Saved settings",
        WARN,
        "settings.json exists but was never applied — this process wasn't started via "
        "scripts/run_web.py. Restart with `python scripts/run_web.py --serve`.",
        meta={"path": path},
    )


# --- small helpers -------------------------------------------------------------------------------


def _fmt_uptime(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    hours, rem = divmod(seconds, 3600)
    return f"{hours}h {rem // 60}m"


def _count_files(path: str) -> int:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return sum(1 for line in fh if line.strip())
    except OSError:
        return 0


def _count_dir(path: str) -> int:
    try:
        return sum(1 for name in os.listdir(path) if name.endswith(".json"))
    except OSError:
        return 0


def _dir_size_mb(path: str) -> float:
    total = 0
    for root, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                continue
    return total / (1024 * 1024)


# --- public entry point --------------------------------------------------------------------------

_CHECKS: tuple[tuple[str, str, Callable[[], dict[str, Any]]], ...] = (
    ("app", "Application", _check_app),
    ("engine", "Stockfish engine", _check_engine),
    ("ai", "AI coach model", _check_ai),
    ("storage", "Data folder", _check_storage),
    ("settings", "Saved settings", _check_settings),
    ("network", "Internet", _check_network),
)


def report() -> dict[str, Any]:
    """Run every probe and return the dashboard payload. Never raises."""
    checks = [_guarded(check_id, label, fn) for check_id, label, fn in _CHECKS]
    overall = OK
    for row in checks:
        if _RANK[row["status"]] > _RANK[overall]:
            overall = row["status"]
    counts = {status: sum(1 for r in checks if r["status"] == status) for status in (OK, WARN, FAIL, OFF)}
    return {
        "ok": overall != FAIL,
        "status": overall,
        "app": config.APP_NAME,
        "version": config.APP_VERSION,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "uptime_seconds": int(time.time() - _STARTED_AT),
        "counts": counts,
        "checks": checks,
    }