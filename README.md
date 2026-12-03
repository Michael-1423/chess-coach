# ChessCoach

A fork of [tintins-chess-analysis](https://github.com/Chess-analysis-mcp/tintins-chess-analysis)
that adds the full **chess.com move taxonomy** and a **Game Report** card.

> **Most of this codebase is not mine.** It is Dmitri Demler's project, MIT licensed. This fork
> adds the two features below on top. For everything else — the puzzle trainer, the Lichess and
> Chess.com integration, the MCP server, the whole review board — see
> [the original repo](https://github.com/Chess-analysis-mcp/tintins-chess-analysis).

## What this fork adds

**1. Full 10-label move taxonomy.** Upstream graded moves on 5 labels. This fork implements the
complete chess.com set, with colours and glyphs to match:

| Label | Glyph | Meaning |
|---|---|---|
| Brilliant | `!!` | Best move that sacrifices material and still wins |
| Great | `!` | The only move that holds the advantage |
| Best | `★` | Engine's top choice |
| Excellent | `✓` | Nearly as good as best |
| Good | `✓` | Solid, no real loss |
| Book | `📖` | Known opening theory |
| Inaccuracy | `?!` | Small concession |
| Mistake | `?` | Clear error |
| Blunder | `??` | Game-changing error |
| Miss | `✗` | Failed to punish the opponent's error |

**2. Game Report card.** Both sides, all ten labels, accuracy per side. Click any count to jump to
that move. Upstream only counted the reviewed player's flagged moves; this covers the whole game.

**3. Game clocks.** Chess.com-style clock boxes beside the board, showing each side's remaining
time *for the position you're looking at* — scrub the move list and the clocks follow. Read from
the PGN's `[%clk]` comments, which both chess.com and Lichess exports include. The panel hides
itself entirely when a PGN has no clock data, and a side under a minute is highlighted.

**4. Top-3 engine lines.** Under the win graph, the three best continuations for the position on
the board, each with its full principal variation and evaluation. Click a line to play it out on
the board; click again to advance a move, or pick another line to switch. The panel re-searches as
you scrub, deepening in the background (depth 14 → 18 → 22) so it never blocks the UI.

### How classification works

Move quality is judged on **win-probability loss**, not raw centipawns — a 100cp swing matters
enormously at move 10 and barely at all when you're already lost.

```
win% = 50 + 50 * (2 / (1 + exp(-0.00368208 * cp)) - 1)
```

Special labels layer on top, in this precedence order:

1. **Book** — resulting position is in the opening book. Does *not* override a real error: a book
   move that loses genuine win% is still graded as one.
2. **Brilliant** — best move, sacrifices ≥2 points of material, still leaves you winning.
3. **Great** — best move, and the engine's second choice loses ≥9 win%.
4. **Best** — played the engine's top move.
5. **Excellent** — win% drop under 2.
6. **Miss** — opponent just erred, you were winning, and you let ≥5 win% slip.
7. **Blunder / Mistake / Inaccuracy** — descending win%-drop thresholds, scaled to your rating.
8. **Good** — everything else.

The "great" test needs a second engine line, so analysis runs with `multipv=2`. That costs roughly
1.3–1.5× the engine time and is what makes "only move" detection possible.

## Setup

Requires **Python 3.11+** and **Stockfish**.

```bash
git clone https://github.com/Michael-1423/chess-coach.git
cd chess-coach

# Engine
brew install stockfish          # macOS
sudo apt install stockfish      # Debian/Ubuntu

# Python deps
curl -LsSf https://astral.sh/uv/install.sh | sh
uv venv && uv pip install -r requirements.txt
```

Or run the bundled installer, which does all of the above:

```bash
./install.sh
```

### Local LLM (optional)

The engine review works with no LLM at all. For the AI coach and chat, install
[Ollama](https://ollama.com) and pull a model:

```bash
ollama pull gemma3:12b
```

Point the app at it in the in-app **Settings** panel, or via env:

```bash
export CHESS_LOCAL_LLM_BASE_URL=http://localhost:11434
export CHESS_LOCAL_LLM_MODEL=gemma3:12b
```

Any OpenAI-compatible endpoint works (Ollama, LM Studio, vLLM, a hosted provider with an API key).

> **Reasoning models:** models that emit chain-of-thought (Gemma, DeepSeek-R1, QwQ) write to a
> separate `reasoning` field. The app doesn't cap `max_tokens`, so they work — but if you set a low
> limit yourself you'll get empty responses.

### Run

```bash
.venv/bin/python scripts/run_web.py --serve
```

Open <http://127.0.0.1:8765>. Paste a PGN, or enter your Lichess/Chess.com username.

**Health dashboard:** <http://127.0.0.1:8765/dashboard.html> (also the **Health** button in the
header). It live-probes every moving part and shows a green/amber/red row for each — app + version,
Stockfish (it runs a real depth-8 search, not just a file check), the AI endpoint (and whether your
configured model is actually offered by it), the data folder's writability, whether `settings.json`
was loaded, and internet reachability. Auto-refreshes every 15s. The raw JSON is at
`GET /api/health` — point an uptime monitor at it if you want to know the *engine* is healthy too.
(The Docker `HEALTHCHECK` deliberately stays on the cheap `/api/app-config` liveness probe instead,
so it doesn't queue a Stockfish search every 30 seconds.)

To analyse a file up front (optional third arg is your Elo, which tunes mistake thresholds):

```bash
.venv/bin/python scripts/run_web.py game.pgn white
```

> **Start it this way, not with bare `uvicorn`.** Saved settings are only loaded by
> `scripts/run_web.py` and `server/mcp_server.py`. Starting via `create_app()` skips
> `settings.apply_saved()`, so your LLM config is ignored and you'll get a misleading
> "install the Claude CLI" error. Tracked in
> [#1](https://github.com/Michael-1423/chess-coach/issues/1).

### A friendlier URL than `127.0.0.1`

`127.0.0.1:8765` is hard to remember, so the app also answers to **<http://chesscoach.localhost:8765>**
— no `/etc/hosts` edit, no sudo, nothing to install. RFC 6761 reserves the `.localhost` TLD to mean
loopback, and macOS, Windows and Linux resolvers all honour it natively, so `chesscoach.localhost`
reaches 127.0.0.1 on its own. Any name under it works (`board.localhost`, `a.b.localhost`), and the
dashboard is at <http://chesscoach.localhost:8765/dashboard.html>.

A bare `http://chesscoach:8765` (no `.localhost`) needs a hosts entry, because `chesscoach` is not a
real TLD and nothing resolves it. If you want the short name, add one line:

```bash
echo '127.0.0.1 chesscoach' | sudo tee -a /etc/hosts     # macOS / Linux
```

```powershell
# Windows (elevated PowerShell)
Add-Content C:\Windows\System32\drivers\etc\hosts "127.0.0.1 chesscoach"
```

The Host/Origin guard accepts `localhost`, anything under `.localhost`, loopback IPs, this machine's
LAN address and hostname, and whatever you list in `CHESS_TRUSTED_HOSTS`. A bare `chesscoach` from
`/etc/hosts` is **not** in that list — add it explicitly if you go that route:

```bash
CHESS_TRUSTED_HOSTS=chesscoach .venv/bin/python scripts/run_web.py --serve
```

### Keep it running across reboots (macOS)

By default the board only lives as long as the terminal you started it in. To have it start at
login and restart itself if it crashes, install it as a **LaunchAgent**:

```bash
./scripts/install_launchagent.sh            # install + start
./scripts/install_launchagent.sh --status   # loaded? board answering?
./scripts/install_launchagent.sh --remove   # stop + uninstall
```

It writes `~/Library/LaunchAgents/com.chesscoach.board.plist` from the committed template in
`scripts/launchagent/`, filling in this checkout's absolute paths, then loads it and waits for the
board to answer before reporting success. Logs go to `~/Library/Logs/ChessCoach.log`.

Two deliberate differences from the double-click launcher: the agent does **not** set
`CHESS_APP_MODE=1`, so closing the browser tab leaves the board up, and it does **not** open a
browser at login. It runs the venv's interpreter directly rather than `uv run`, because launchd has
no interactive shell.

> The generated plist is git-ignored (`scripts/launchagent/*.plist`) — it contains machine-specific
> absolute paths. Only the template is committed. Re-run the script after moving the checkout.

## Docker

The image bundles the board, Stockfish and the Python deps, so the only thing left to supply is an
AI endpoint (and even that is optional — engine review works without one).

```bash
docker compose up --build      # or: docker build -t chess-coach .
```

Open <http://127.0.0.1:8765>. History, the analysis cache and `settings.json` live on the
`chess-data` volume, so they survive `docker compose down`.

Without compose, the equivalent single command:

```bash
docker build -t chess-coach .
docker run --rm -p 127.0.0.1:8765:8765 \
  -v chess-data:/data \
  --add-host host.docker.internal:host-gateway \
  chess-coach
```

`--add-host` is what makes `host.docker.internal` resolve on Linux (Docker Desktop provides it
already); without it the container can't reach a model server on your machine.

### Bind-mounting the data directory

The image runs as uid **1000** (`chess`), and a fresh named volume inherits that ownership. A bind
mount does not — it keeps the host directory's owner, so the app can't write `settings.json` and
you'll see permission errors on save. Either keep the named volume, or hand the directory to 1000:

```bash
mkdir -p ./chess-data && sudo chown -R 1000:1000 ./chess-data
docker run --rm -p 127.0.0.1:8765:8765 -v "$PWD/chess-data:/data" chess-coach
```

On macOS/Colima the VM usually maps ownership for you, so this bites Linux hosts first.

### Pointing the container at an AI

The AI layer is **plug-and-play**: it speaks the OpenAI-compatible
`POST /v1/chat/completions` API, so any of these work with no code change —

| Server | Base URL to enter in Settings |
|---|---|
| Ollama on your machine | `http://host.docker.internal:11434` |
| LM Studio on your machine | `http://host.docker.internal:1234` |
| llama.cpp `server` | `http://host.docker.internal:8080` |
| LiteLLM proxy | `http://host.docker.internal:4000` |
| OpenRouter / Groq / Together | `https://openrouter.ai/api/v1` + your API key |

A bare host, a `/v1` base, or a full `.../chat/completions` URL are all accepted, and the key can be
sent as `Authorization: Bearer`, Azure's `api-key`, or any header name you choose. Set it in the
**Settings** panel, or pre-seed it with `CHESS_LOCAL_LLM_BASE_URL` / `CHESS_LOCAL_LLM_MODEL` /
`CHESS_LOCAL_LLM_API_KEY` (see `docker-compose.yml`).

> **`localhost` inside the container is the container, not your Mac.** A model server running on
> your machine is reachable at **`host.docker.internal`** — that is the one thing to change from the
> non-Docker setup. `docker-compose.yml` already adds the `host-gateway` mapping so this also works
> on Linux. If your model server runs in its own container, put both on one Docker network and use
> the service name instead.

### Why the port is published to `127.0.0.1`

The image sets `CHESS_TRUST_ALL_CLIENTS=1`, because a browser on your machine reaches the container
through the Docker bridge — its peer address is the gateway, never loopback, so the app would
otherwise demand a pairing scan on every launch. That flag turns off the pairing key and the
Host/Origin guard, so **only publish the port to loopback** (as both commands above do). Publishing
to `0.0.0.0` would hand the board, your game history and your saved API keys to anyone on your
network. If you do want LAN access, drop the flag and use the app's own 📱 Phone pairing instead.

## Tests

```bash
.venv/bin/python -m pytest tests
```

## Licence

MIT — see [LICENSE](LICENSE). Original copyright (c) 2026 Dmitri Demler is retained, as the
licence requires.

Stockfish is invoked as a separate binary and is not linked or redistributed here. `python-chess`
is GPL-3.0.
