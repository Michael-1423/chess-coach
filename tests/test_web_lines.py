"""Tests for the top-3 engine lines panel (issue #7).

``POST /api/best-moves`` used to return only each line's *first* move, which is all the arrow
overlay needed. The panel needs the whole principal variation, so the route now passes through
``line_san`` from ``lines.engine_line``. These tests pin that contract: three ranked lines, each
with a full PV whose first entry is the move itself.
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from server.web.app import create_app

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


@pytest.fixture(scope="module")
def client():
    """One app for the whole module, with the engine pool torn down exactly once.

    The pool's threads are non-daemon, so the process hangs without the shutdown — but calling it
    per test would break every later test that needs the engine.
    """
    from server.core import engine

    try:
        yield TestClient(create_app())
    finally:
        engine.shutdown()


@pytest.fixture(scope="module")
def lines(client):
    resp = client.post(
        "/api/best-moves",
        json={"fen": START_FEN, "depth": 10, "multipv": 3},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_returns_three_lines(lines):
    assert len(lines["moves"]) == 3


def test_every_line_carries_a_pv(lines):
    for move in lines["moves"]:
        assert isinstance(move.get("pv"), list)
        assert move["pv"], "a line without a PV cannot be rendered"


def test_pv_starts_with_the_lines_own_move(lines):
    """``san`` is the arrow's move; ``pv[0]`` is the same move as the start of the variation."""
    for move in lines["moves"]:
        assert move["pv"][0] == move["san"]


def test_pv_is_longer_than_the_first_move(lines):
    """The whole point of the panel: more than the single move the arrows already had."""
    assert all(len(move["pv"]) > 1 for move in lines["moves"])


def test_pv_entries_are_san_not_uci(lines):
    """The panel prints these directly, so they must be human-readable."""
    for move in lines["moves"]:
        for san in move["pv"]:
            assert isinstance(san, str)
            # UCI is 4-5 chars of [a-h][1-8]; SAN never looks like that.
            assert not (len(san) in (4, 5) and san[0] in "abcdefgh" and san[1].isdigit())


def test_lines_are_ranked_by_evaluation(lines):
    """Rank 1 must be the best line, otherwise the panel's numbering lies."""
    scores = [move["win_percent"] for move in lines["moves"]]
    assert scores == sorted(scores, reverse=True)


def test_each_line_keeps_the_fields_the_arrows_need(lines):
    """The same payload drives the arrow overlay, so the old keys must survive."""
    for move in lines["moves"]:
        assert set(move) >= {"uci", "san", "pv", "win_percent", "eval"}


def test_single_line_request_still_works(client):
    """multipv=1 takes the other branch in the route; it must not lose the PV."""
    resp = client.post("/api/best-moves", json={"fen": START_FEN, "depth": 8, "multipv": 1})
    assert resp.status_code == 200, resp.text
    moves = resp.json()["moves"]
    assert len(moves) == 1
    assert moves[0]["pv"][0] == moves[0]["san"]
