#!/usr/bin/env bash
#
# ChessCoach — run the board as a macOS LaunchAgent so it survives reboots.
#
# Installs ~/Library/LaunchAgents/com.chesscoach.board.plist pointing at THIS checkout, then loads
# it. The board then starts at login, restarts itself if it crashes, and keeps serving after you
# close the browser tab (unlike the double-click launcher, which sets CHESS_APP_MODE=1 and quits
# with the tab).
#
# Usage:
#   scripts/install_launchagent.sh            # install + start
#   scripts/install_launchagent.sh --remove   # stop + uninstall
#   scripts/install_launchagent.sh --status   # is it loaded, and is the board answering?
#
# The template is committed; the installed copy is not (see .gitignore).
set -euo pipefail

LABEL="com.chesscoach.board"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/ChessCoach.log"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEMPLATE="$REPO/scripts/launchagent/$LABEL.plist.template"
PORT="${CHESS_WEB_PORT:-8765}"

die() { printf 'error: %s\n' "$1" >&2; exit 1; }

[ "$(uname -s)" = "Darwin" ] || die "LaunchAgents are macOS-only. On Linux use a systemd user unit."

case "${1:-}" in
    --remove)
        launchctl unload "$PLIST" 2>/dev/null || true
        rm -f "$PLIST"
        echo "Removed $LABEL. The board will no longer start at login."
        exit 0
        ;;
    --status)
        if launchctl list | grep -q "$LABEL"; then
            echo "loaded:   yes ($(launchctl list | awk -v l="$LABEL" '$3 == l {print "pid " $1 ", last exit " $2}'))"
        else
            echo "loaded:   no"
        fi
        printf 'board:    '
        code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 \
            "http://chesscoach.localhost:$PORT/" 2>/dev/null || echo 000)"
        if [ "$code" = "200" ]; then
            echo "http://chesscoach.localhost:$PORT (200 OK)"
        else
            echo "http://chesscoach.localhost:$PORT (HTTP $code)"
        fi
        echo "log:      $LOG"
        exit 0
        ;;
    "") ;;
    *) die "unknown option '$1' (try --status or --remove)" ;;
esac

# --- preconditions -----------------------------------------------------------------------------

[ -f "$TEMPLATE" ] || die "template missing: $TEMPLATE"
PY="$REPO/.venv/bin/python"
[ -x "$PY" ] || die "no venv at $PY — run ./install.sh first"

# A stale manual `run_web.py --serve` on the same port would make the agent fail to bind, and
# KeepAlive would then retry it every 10s forever. Clear it out first.
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "Stopping the instance already holding port $PORT..."
    launchctl unload "$PLIST" 2>/dev/null || true
    pids="$(lsof -nP -tiTCP:"$PORT" -sTCP:LISTEN)"
    for pid in $pids; do kill "$pid" 2>/dev/null || true; done
    sleep 2
    # `if` rather than `cmd && die`: under `set -e` a bare failing `lsof` would abort the script.
    if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
        die "port $PORT is still in use — stop it and re-run"
    fi
fi

# --- install -----------------------------------------------------------------------------------

mkdir -p "$(dirname "$PLIST")" "$(dirname "$LOG")"

# Fill in this checkout's absolute paths. `|` as the sed delimiter so paths with spaces are fine;
# ampersands in a path would still break it, which is vanishingly unlikely and fails loudly.
sed -e "s|__REPO__|$REPO|g" \
    -e "s|__PYTHON__|$PY|g" \
    -e "s|__LOG__|$LOG|g" \
    "$TEMPLATE" > "$PLIST"

plutil -lint "$PLIST" >/dev/null || die "generated plist is invalid: $PLIST"

# Reload so an existing install picks up the new paths/settings.
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"

# --- verify ------------------------------------------------------------------------------------

printf 'Waiting for the board to answer'
for _ in $(seq 1 20); do
    if curl -sf -o /dev/null --max-time 2 "http://127.0.0.1:$PORT/api/app-config" 2>/dev/null; then
        echo
        echo "Installed and running."
        echo "  Board:     http://chesscoach.localhost:$PORT"
        echo "  Dashboard: http://chesscoach.localhost:$PORT/dashboard.html"
        echo "  Plist:     $PLIST"
        echo "  Log:       $LOG"
        echo
        echo "Starts at login; restarts itself if it crashes. Manage with:"
        echo "  $0 --status"
        echo "  $0 --remove"
        exit 0
    fi
    printf '.'
    sleep 1
done

echo
die "the agent loaded but the board never answered — check $LOG"