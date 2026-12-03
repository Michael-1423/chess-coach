"""The local-only Host/Origin guard: which names count as "this computer".

The board binds to loopback, but loopback is not a security boundary for a *browser* — any site the
user visits can POST to 127.0.0.1, and DNS rebinding can turn that into a same-origin read. So the
guard accepts only names that can only mean this machine. `*.localhost` is one of them: RFC 6761
reserves the TLD for loopback, so `chesscoach.localhost` reaches 127.0.0.1 with no /etc/hosts entry
and no sudo — which is how the app gets a friendly URL. No engine, no network.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from server import config
from server.web import app as app_module
from server.web.app import create_app


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", str(tmp_path))
    for attr in ("WEB_HOST", "TRUSTED_HOSTS", "TRUST_ALL_CLIENTS"):
        monkeypatch.setattr(config, attr, getattr(config, attr))
    return tmp_path


def _client(host: str) -> TestClient:
    """A loopback-bound app, with the browser claiming `host` in the Host header."""
    config.WEB_HOST = "127.0.0.1"
    return TestClient(create_app(), base_url=f"http://{host}:8765")


# --- the friendly name works -------------------------------------------------------------------

@pytest.mark.parametrize("host", [
    "localhost",
    "chesscoach.localhost",
    "foo.bar.localhost",   # any depth, not just one label
    "127.0.0.1",
])
def test_loopback_names_are_served(data_dir, host):
    assert _client(host).get("/api/app-config").status_code == 200


def test_friendly_name_serves_the_board_and_dashboard(data_dir):
    client = _client("chesscoach.localhost")
    assert client.get("/").status_code == 200
    assert client.get("/dashboard.html").status_code == 200
    assert client.get("/api/health").status_code == 200


# --- and nothing else does ---------------------------------------------------------------------

@pytest.mark.parametrize("host", [
    "evil.com",
    "127.0.0.1.evil.com",      # the classic rebinding shape: loopback-looking prefix, foreign suffix
    "localhost.evil.com",      # same trick with the literal name
    "chesscoach.test",         # a real TLD — only /etc/hosts could map it, so it isn't trusted
    "notlocalhost",
    "192.168.1.50",            # the LAN address is not loopback
])
def test_foreign_hosts_are_rejected(data_dir, host):
    assert _client(host).get("/api/app-config").status_code == 403


def test_cross_origin_post_from_a_foreign_site_is_rejected(data_dir):
    config.WEB_HOST = "127.0.0.1"
    client = TestClient(create_app(), base_url="http://localhost:8765")
    res = client.post("/api/settings", json={"player_elo": "1400"},
                      headers={"origin": "http://evil.com"})
    assert res.status_code == 403


def test_cross_origin_post_from_the_friendly_name_is_allowed(data_dir):
    config.WEB_HOST = "127.0.0.1"
    client = TestClient(create_app(), base_url="http://chesscoach.localhost:8765")
    res = client.post("/api/settings", json={"player_elo": "1400"},
                      headers={"origin": "http://chesscoach.localhost:8765"})
    assert res.status_code == 200


# --- the unit-level predicate, including the network-bind path ---------------------------------

@pytest.mark.parametrize("host,expected", [
    ("localhost", True),
    ("chesscoach.localhost", True),
    ("CHESSCOACH.LOCALHOST", True),   # Host headers are case-insensitive
    ("127.0.0.1", True),
    ("::1", True),
    ("evil.com", False),
    ("127.0.0.1.evil.com", False),
    ("localhost.evil.com", False),
])
def test_is_local_host(host, expected):
    assert app_module._is_local_host(host) is expected


def test_trusted_hosts_extends_the_network_bind_allowlist(data_dir, monkeypatch):
    """CHESS_TRUSTED_HOSTS is the opt-in for a proxy/container/tunnel name (see README)."""
    monkeypatch.setattr(config, "TRUSTED_HOSTS", {"chesscoach.example"})
    assert app_module._is_own_host("chesscoach.example") is True
    assert app_module._is_own_host("chesscoach.localhost") is True
    assert app_module._is_own_host("evil.com") is False
