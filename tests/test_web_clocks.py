"""Tests for the per-position game clocks (issue #9).

The PGN's ``[%clk]`` comments are the only source of clock data. ``analyze_game`` collects one
reading per ply; ``_build_timeline`` maps those onto every timeline node so the UI can show the
clock for the position being viewed rather than only the final one.
"""
from __future__ import annotations

import pytest

from server.core.game_analysis import _clocks_at
from server.core.session import ReviewSession, summarize_session

# A short legal game with a clock comment on every move. 180+2, so the base is 3:00.
CLOCKED_PGN = """[Event "Clock Test"]
[Site "Local"]
[White "Alice"]
[Black "Bob"]
[Result "1/2-1/2"]
[TimeControl "180+2"]

1. e4 {[%clk 0:03:00]} e5 {[%clk 0:02:58]} 2. Nf3 {[%clk 0:02:55]} Nc6 {[%clk 0:02:50]} 1/2-1/2
"""

# Same moves, no clock comments at all.
UNCLOCKED_PGN = """[Event "No Clock"]
[Site "Local"]
[White "Carol"]
[Black "Dave"]
[Result "1/2-1/2"]

1. e4 e5 2. Nf3 Nc6 1/2-1/2
"""


# --------------------------------------------------------------------------------------
# _clocks_at: the node -> (white, black) mapping
# --------------------------------------------------------------------------------------
def test_clocks_at_node_zero_is_the_time_control_base():
    """Nothing has been played yet, so both sides still hold their full base time."""
    assert _clocks_at([180.0, 178.0], 0, 180.0) == (180.0, 180.0)


def test_clocks_at_after_whites_first_move():
    """Node 1 is the position after 1.e4: White's reading is clocks[0], Black hasn't moved."""
    assert _clocks_at([180.0, 178.0], 1, 180.0) == (180.0, 180.0)


def test_clocks_at_after_blacks_first_move():
    """Node 2 is after 1...e5: Black's reading is clocks[1], White's is still clocks[0]."""
    assert _clocks_at([180.0, 178.0], 2, 180.0) == (180.0, 178.0)


def test_clocks_at_midgame_alternates_by_parity():
    """Odd nodes were White's move, even nodes Black's — the two readings must not swap."""
    clocks = [180.0, 178.0, 175.0, 170.0]
    assert _clocks_at(clocks, 3, 180.0) == (175.0, 178.0)  # after 2.Nf3 (White)
    assert _clocks_at(clocks, 4, 180.0) == (175.0, 170.0)  # after 2...Nc6 (Black)


def test_clocks_at_without_clock_data_returns_none():
    """No [%clk] anywhere => (None, None), which is what hides the UI panel."""
    assert _clocks_at([], 0, None) == (None, None)
    assert _clocks_at([], 5, None) == (None, None)


def test_clocks_at_falls_back_to_base_before_a_side_has_moved():
    """A PGN that only clocks some moves still shows a sane time for the side yet to move."""
    # Only White's first move carries a reading.
    assert _clocks_at([175.0], 1, 180.0) == (175.0, 180.0)


def test_clocks_at_ignores_out_of_range_nodes():
    """A node past the end of the clock list must not raise or wrap around."""
    assert _clocks_at([180.0, 178.0], 9, 180.0) == (None, None)


# --------------------------------------------------------------------------------------
# summarize_session: the has_clocks flag the frontend keys off
# --------------------------------------------------------------------------------------
def _session(timeline: list[dict]) -> ReviewSession:
    return ReviewSession(
        pgn="",
        player="white",
        white="Alice",
        black="Bob",
        result="1/2-1/2",
        timeline=timeline,
    )


def test_has_clocks_true_when_any_node_carries_a_reading():
    sess = _session([{"node": 0, "clock_white": 180.0, "clock_black": 180.0}])
    assert summarize_session(sess)["has_clocks"] is True


def test_has_clocks_false_when_every_node_is_none():
    sess = _session([{"node": 0, "clock_white": None, "clock_black": None}])
    assert summarize_session(sess)["has_clocks"] is False


def test_has_clocks_false_for_an_empty_timeline():
    assert summarize_session(_session([]))["has_clocks"] is False


def test_has_clocks_tolerates_nodes_without_the_keys():
    """Older cached sessions predate the fields; the summary must not KeyError on them."""
    assert summarize_session(_session([{"node": 0}]))["has_clocks"] is False


# --------------------------------------------------------------------------------------
# End to end: a real sweep puts the clocks on the timeline
# --------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def sweeps():
    """Both games analysed once, then the engine pool torn down.

    The pool's threads are non-daemon, so the process would hang without the shutdown — but it
    must happen exactly once, after every test that needs the engine, hence the single fixture.
    """
    from server.core import engine, game_analysis

    try:
        yield {
            "clocked": game_analysis.analyze_game(CLOCKED_PGN, "white", depth=6),
            "unclocked": game_analysis.analyze_game(UNCLOCKED_PGN, "white", depth=6),
        }
    finally:
        engine.shutdown()


def test_timeline_nodes_carry_both_clocks(sweeps):
    for node in sweeps["clocked"].timeline:
        assert "clock_white" in node and "clock_black" in node


def test_timeline_clocks_track_the_pgn_readings(sweeps):
    """Node k is the position after ply k, so its mover's clock is that ply's [%clk]."""
    by_node = {n["node"]: n for n in sweeps["clocked"].timeline}
    assert by_node[0]["clock_white"] == 180.0 and by_node[0]["clock_black"] == 180.0
    assert by_node[1]["clock_white"] == 180.0  # after 1.e4
    assert by_node[2]["clock_black"] == 178.0  # after 1...e5
    assert by_node[3]["clock_white"] == 175.0  # after 2.Nf3
    assert by_node[4]["clock_black"] == 170.0  # after 2...Nc6


def test_clocked_session_reports_has_clocks(sweeps):
    assert summarize_session(sweeps["clocked"])["has_clocks"] is True


def test_unclocked_pgn_yields_no_clock_data(sweeps):
    sess = sweeps["unclocked"]
    assert summarize_session(sess)["has_clocks"] is False
    assert all(n["clock_white"] is None for n in sess.timeline)
