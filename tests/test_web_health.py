"""Tests for GET /api/health and the dashboard's health probes (server/web/health.py)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from server import config
from server.web import health
from server.web.app import create_app


@pytest.fixture()
def client():
    return TestClient(create_app())


def _row(report: dict, check_id: str) -> dict:
    return next(c for c in report["checks"] if c["id"] == check_id)


def test_report_shape(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    # The contract the dashboard relies on.
    assert set(body) >= {"ok", "status", "app", "version", "checked_at", "counts", "checks"}
    assert body["app"] == config.APP_NAME
    assert body["version"] == config.APP_VERSION
    assert isinstance(body["checks"], list) and body["checks"]
    for row in body["checks"]:
        assert set(row) >= {"id", "label", "status", "detail", "meta", "ms"}
        assert row["status"] in (health.OK, health.WARN, health.FAIL, health.OFF)


def test_report_never_raises_when_a_probe_explodes(monkeypatch):
    """A health endpoint that 500s when something is broken is useless — it must degrade instead."""

    def boom():
        raise RuntimeError("engine on fire")

    monkeypatch.setattr(health, "_CHECKS", (("engine", "Stockfish engine", boom),))
    report = health.report()
    assert report["status"] == health.FAIL
    assert report["ok"] is False
    row = _row(report, "engine")
    assert row["status"] == health.FAIL
    assert "engine on fire" in row["detail"]


def test_off_does_not_fail_the_overall_verdict(monkeypatch):
    """An unconfigured optional feature is "off", not broken."""
    monkeypatch.setattr(health, "_CHECKS", (("ai", "AI coach model", lambda: health._row(
        "ai", "AI coach model", health.OFF, "not configured")),))
    report = health.report()
    assert report["status"] == health.OK
    assert report["ok"] is True
    assert report["counts"][health.OFF] == 1


def test_warn_does_not_fail_the_overall_verdict(monkeypatch):
    monkeypatch.setattr(health, "_CHECKS", (("network", "Internet", lambda: health._row(
        "network", "Internet", health.WARN, "offline")),))
    report = health.report()
    assert report["status"] == health.WARN
    assert report["ok"] is True


def test_ai_check_off_without_a_configured_endpoint(monkeypatch):
    monkeypatch.setattr(config, "LOCAL_LLM_BASE_URL", "")
    monkeypatch.setattr(config, "ANTHROPIC_API_KEY", "")
    row = health._check_ai()
    assert row["status"] == health.OFF
    assert row["meta"]["kind"] == "none"


def test_ai_check_reports_unreachable_server(monkeypatch):
    monkeypatch.setattr(config, "LOCAL_LLM_BASE_URL", "http://127.0.0.1:1")
    row = health._check_ai()
    assert row["status"] == health.FAIL
    assert "127.0.0.1:1" in row["detail"]


def test_ai_check_warns_when_model_is_not_offered(monkeypatch):
    """A reachable server that doesn't have the configured model is a warning, not a pass."""
    import httpx

    class FakeResp:
        status_code = 200

        def json(self):
            return {"models": [{"name": "other-model"}]}

    monkeypatch.setattr(config, "LOCAL_LLM_BASE_URL", "http://127.0.0.1:9999")
    monkeypatch.setattr(config, "LOCAL_LLM_MODEL", "missing-model")
    monkeypatch.setattr(httpx, "get", lambda *a, **k: FakeResp())
    row = health._check_ai()
    assert row["status"] == health.WARN
    assert "missing-model" in row["detail"]


def test_settings_check_warns_when_never_applied(monkeypatch, tmp_path):
    """The bug behind the misleading "claude CLI isn't on PATH" error (issue #1)."""
    from server.core import settings as settings_mod

    (tmp_path / "settings.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings_mod, "APPLIED_FROM_DISK", False)
    row = health._check_settings()
    assert row["status"] == health.WARN
    assert "run_web.py" in row["detail"]


def test_settings_check_ok_once_applied(monkeypatch, tmp_path):
    from server.core import settings as settings_mod

    (tmp_path / "settings.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(settings_mod, "APPLIED_FROM_DISK", True)
    assert health._check_settings()["status"] == health.OK


def test_storage_check_reports_a_failed_directory(monkeypatch, tmp_path):
    blocker = tmp_path / "not-a-dir"
    blocker.write_text("x", encoding="utf-8")
    monkeypatch.setattr(config, "DATA_DIR", str(blocker / "data"))
    row = health._check_storage()
    assert row["status"] == health.FAIL


def test_storage_check_ok_on_a_writable_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    row = health._check_storage()
    assert row["status"] == health.OK
    assert row["meta"]["path"] == str(tmp_path)
    assert not (tmp_path / ".health-probe").exists()  # probe file cleaned up


def test_engine_check_fails_when_binary_missing(monkeypatch):
    monkeypatch.setattr(config, "STOCKFISH_PATH", "definitely-not-stockfish-xyz")
    row = health._check_engine()
    assert row["status"] == health.FAIL
    assert row["meta"]["hint"]


def test_dashboard_is_served(client):
    resp = client.get("/dashboard.html")
    assert resp.status_code == 200
    assert "ChessCoach" in resp.text
    assert "/api/health" in resp.text


def test_data_dir_falls_back_to_the_legacy_folder(monkeypatch, tmp_path):
    """A rename must not orphan an existing install's history/cache/settings."""
    monkeypatch.setattr(config.sys, "platform", "darwin")
    monkeypatch.setenv("HOME", str(tmp_path))
    legacy = tmp_path / "Library" / "Application Support" / config.UPSTREAM_NAME / "data"
    legacy.mkdir(parents=True)
    assert config._default_data_dir() == str(legacy)

    # Once the new folder exists it wins, so a fresh install uses the new name.
    current = tmp_path / "Library" / "Application Support" / config.APP_NAME / "data"
    current.mkdir(parents=True)
    assert config._default_data_dir() == str(current)