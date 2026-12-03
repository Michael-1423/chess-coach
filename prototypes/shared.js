/* Shared chrome for the three layout prototypes: the board, the eval bar, the clocks, the move
 * list, the engine lines and the report card. Each prototype file only decides WHERE these go.
 *
 * Everything here is presentation. There is no analysis, no fetching, no state beyond "which move
 * is highlighted" — the point is to judge the layout, not the behaviour.
 */
(function () {
  const P = window.PROTO;

  const LABEL = {
    brilliant: { glyph: "!!", name: "Brilliant" },
    great: { glyph: "!", name: "Great" },
    best: { glyph: "★", name: "Best" },
    excellent: { glyph: "✓", name: "Excellent" },
    good: { glyph: "✓", name: "Good" },
    book: { glyph: "📖", name: "Book" },
    inaccuracy: { glyph: "?!", name: "Inaccuracy" },
    mistake: { glyph: "?", name: "Mistake" },
    blunder: { glyph: "??", name: "Blunder" },
    miss: { glyph: "✗", name: "Miss" },
  };
  const ORDER = ["brilliant", "great", "best", "excellent", "good", "book", "inaccuracy", "mistake", "blunder", "miss"];

  // --- board -------------------------------------------------------------------------------
  // A real Chessground so the board's proportions and piece rendering are honest. It is inert:
  // no movable config, no events.
  function mountBoard(el, size) {
    if (!el || !window.Chessground) return;
    el.style.width = size + "px";
    el.style.height = size + "px";
    return window.Chessground(el, {
      fen: P.fen,
      orientation: "white",
      coordinates: true,
      viewOnly: true,
      drawable: { enabled: true },
    });
  }

  // --- eval bar ----------------------------------------------------------------------------
  // `variant` picks the presentation: "bar" is the thin vertical strip beside the board,
  // "number" is the same strip with the score printed on it.
  function evalBar(variant) {
    const win = 55; // White's win% for the position in P.fen
    const wrap = document.createElement("div");
    wrap.className = "p-eval p-eval--" + variant;
    wrap.innerHTML =
      '<div class="p-eval-fill" style="height:' + win + '%"></div>' +
      (variant === "number" ? '<div class="p-eval-num">+0.34</div>' : "");
    return wrap;
  }

  // --- clocks ------------------------------------------------------------------------------
  function clocks() {
    const wrap = document.createElement("div");
    wrap.className = "p-clocks";
    wrap.innerHTML =
      '<div class="p-clock"><span class="p-clock-name">' + P.black + "</span>" +
      '<span class="p-clock-time">12:04</span></div>' +
      '<div class="p-clock p-clock--run"><span class="p-clock-name">' + P.white + "</span>" +
      '<span class="p-clock-time">11:38</span></div>';
    return wrap;
  }

  // --- player card -------------------------------------------------------------------------
  // One side's name, rating and clock, for the vertical player pane. `running` marks the side to
  // move; `low` flags under a minute so the clock turns red.
  //
  // Accuracy is deliberately NOT here. It is a per-GAME number, not a per-side widget, so it lives
  // in the shared row between the two cards alongside the result and time control — the same place
  // chess.com puts the game-level facts. Putting it under each clock made the two cards different
  // heights and implied it was live state like the clock.
  function playerCard(opts) {
    opts = opts || {};
    const wrap = document.createElement("div");
    wrap.className = "d-player" + (opts.running ? " d-player--run" : "");
    wrap.innerHTML =
      '<div class="d-player-top">' +
      '<span class="d-avatar">' + opts.name.slice(0, 1).toUpperCase() + "</span>" +
      '<span class="d-pinfo">' +
      '<span class="d-pname">' + opts.name + "</span>" +
      '<span class="d-pelo">' + opts.elo + "</span>" +
      "</span>" +
      "</div>" +
      '<div class="d-pclock' + (opts.low ? " d-pclock--low" : "") + '">' + opts.clock + "</div>" +
      (opts.captured ? '<div class="d-captured">' + opts.captured + "</div>" : "");
    return wrap;
  }

  // --- shared row --------------------------------------------------------------------------
  // The game-level facts that belong to neither player: result, time control, and both accuracies.
  // Sits between the two player cards, where it reads as the seam of the game rather than as
  // another widget.
  function sharedRow() {
    const wrap = document.createElement("div");
    wrap.className = "d-shared";
    wrap.innerHTML =
      '<div class="d-shared-line">' + P.result + " · " + P.timeControl + "</div>" +
      '<div class="d-shared-acc">' +
      '<span class="d-shared-acc-v">' + P.accuracy.white + "%</span>" +
      '<span class="d-shared-acc-k">accuracy</span>' +
      '<span class="d-shared-acc-v d-shared-acc-v--b">' + P.accuracy.black + "%</span>" +
      "</div>";
    return wrap;
  }

  // --- move list ---------------------------------------------------------------------------
  // `compact` shows a window around the current move; `full` shows everything.
  function moveList(opts) {
    opts = opts || {};
    const wrap = document.createElement("div");
    wrap.className = "p-moves" + (opts.compact ? " p-moves--compact" : "");
    const ol = document.createElement("ol");
    ol.className = "p-move-grid";
    for (let i = 0; i < P.moves.length; i += 2) {
      const no = i / 2 + 1;
      const row = document.createElement("li");
      row.className = "p-move-row";
      row.innerHTML = '<span class="p-move-no">' + no + "</span>";
      for (const j of [i, i + 1]) {
        const m = P.moves[j];
        if (!m) break;
        const [san, label] = m;
        const cell = document.createElement("span");
        cell.className = "p-move p-move--" + label + (j === 24 ? " p-move--cur" : "");
        cell.innerHTML =
          '<span class="p-move-san">' + san + "</span>" +
          '<span class="p-move-glyph">' + LABEL[label].glyph + "</span>";
        row.appendChild(cell);
      }
      ol.appendChild(row);
    }
    wrap.appendChild(ol);
    return wrap;
  }

  // --- engine lines ------------------------------------------------------------------------
  function engineLines(opts) {
    opts = opts || {};
    const wrap = document.createElement("div");
    wrap.className = "p-lines" + (opts.inline ? " p-lines--inline" : "");
    let html = '<div class="p-lines-head"><span>Engine lines</span><span class="p-dim">depth 22</span></div>';
    for (const ln of P.lines) {
      const [first, ...rest] = ln.pv.split(" ");
      html +=
        '<div class="p-line p-line--' + ln.cls + '">' +
        '<span class="p-line-rank">' + ln.rank + "</span>" +
        '<span class="p-line-pv"><b>' + first + "</b> " + rest.join(" ") + "</span>" +
        '<span class="p-line-eval">' + ln.eval + "</span>" +
        "</div>";
    }
    wrap.innerHTML = html;
    return wrap;
  }

  // --- report card -------------------------------------------------------------------------
  function reportCard() {
    const wrap = document.createElement("div");
    wrap.className = "p-report";
    let html = '<div class="p-report-head"><span></span><span>' + P.white + "</span><span>" + P.black + "</span></div>";
    for (const key of ORDER) {
      const w = P.report.white[key];
      const b = P.report.black[key];
      if (!w && !b) continue;
      html +=
        '<div class="p-report-row">' +
        '<span class="p-report-label p-move--' + key + '">' + LABEL[key].glyph + " " + LABEL[key].name + "</span>" +
        '<span class="p-report-n">' + (w || "–") + "</span>" +
        '<span class="p-report-n">' + (b || "–") + "</span>" +
        "</div>";
    }
    html +=
      '<div class="p-report-row p-report-acc">' +
      '<span class="p-report-label">Accuracy</span>' +
      '<span class="p-report-n">' + P.accuracy.white + "%</span>" +
      '<span class="p-report-n">' + P.accuracy.black + "%</span>" +
      "</div>";
    wrap.innerHTML = html;
    return wrap;
  }

  // --- coach -------------------------------------------------------------------------------
  function coachBlock() {
    const r = P.review;
    const wrap = document.createElement("div");
    wrap.className = "p-coach";
    wrap.innerHTML =
      '<div class="p-coach-verdict p-move--' + r.label + '">' +
      '<span class="p-coach-glyph">' + r.glyph + "</span>" +
      "<span><b>Move " + r.moveNo + " (" + r.side + "): " + r.san + "</b> — " + r.label +
      ' <span class="p-dim">' + r.drop + "</span></span>" +
      "</div>" +
      '<p class="p-coach-text">' + r.comment + "</p>" +
      '<p class="p-coach-why"><b>Better was ' + r.best + ".</b> " + r.why + "</p>";
    return wrap;
  }

  function summaryBlock() {
    const wrap = document.createElement("div");
    wrap.className = "p-summary";
    wrap.innerHTML =
      '<div class="p-summary-head">✨ Coach summary</div>' +
      '<p class="p-coach-text">' + P.summary + "</p>";
    return wrap;
  }

  function chatBlock() {
    const wrap = document.createElement("div");
    wrap.className = "p-chat";
    let html = '<div class="p-chat-head">Ask your coach</div><div class="p-chat-log">';
    for (const m of P.chat) {
      html += '<div class="p-chat-msg p-chat-msg--' + m.who + '">' + m.text + "</div>";
    }
    html +=
      "</div>" +
      '<div class="p-chat-form"><input placeholder="why is this bad?" disabled />' +
      '<button disabled>→</button></div>';
    wrap.innerHTML = html;
    return wrap;
  }

  // --- collapsible bar ---------------------------------------------------------------------
  // The app-level chrome that is NOT about the current position: Settings, My games, the
  // Lichess/Chess.com/Paste PGN source switch, and the game list. Collapsed to a single 34px row
  // above the tabs, because none of it is needed while you are reading a game — it is needed
  // between games.
  //
  // This is the real app's .history-col, demoted from a permanent 280px column to a drawer. The
  // column cost the board 280px of width on every screen, for a list you touch once per game.
  function collapsibleBar() {
    const wrap = document.createElement("div");
    wrap.className = "d-bar";
    wrap.innerHTML =
      '<button type="button" class="d-bar-head" id="d-bar-head" aria-expanded="false">' +
      '<span class="d-bar-ico">☰</span>' +
      '<span class="d-bar-title">Games</span>' +
      '<span class="d-bar-sub">' + P.white + " vs " + P.black + "</span>" +
      '<span class="d-bar-chev">▾</span>' +
      "</button>" +
      '<div class="d-bar-body" id="d-bar-body" hidden>' +
      '<div class="d-bar-seg" role="tablist">' +
      '<button type="button" class="d-bar-tab d-bar-tab--on">My games</button>' +
      '<button type="button" class="d-bar-tab">Lichess</button>' +
      '<button type="button" class="d-bar-tab">Chess.com</button>' +
      '<button type="button" class="d-bar-tab">Paste PGN</button>' +
      "</div>" +
      '<ol class="d-bar-list">' +
      [
        { o: P.white, d: P.black, r: P.result, me: true },
        { o: "hikaru_fan_99", d: P.white, r: "1–0", me: true },
        { o: P.white, d: "petrosian_jr", r: "½–½", me: true },
        { o: "tal_wannabe", d: P.white, r: "0–1", me: true },
        { o: P.white, d: "endgame_andy", r: "1–0", me: true },
      ]
        .map(
          (g, i) =>
            '<li class="d-bar-game' + (i === 0 ? " d-bar-game--on" : "") + '">' +
            '<span class="d-bar-game-res">' + g.r + "</span>" +
            '<span class="d-bar-game-who">' + g.o + " vs " + g.d + "</span>" +
            "</li>"
        )
        .join("") +
      "</ol>" +
      '<div class="d-bar-foot">' +
      '<button type="button" class="d-bar-settings">⚙ Settings</button>' +
      '<button type="button" class="d-bar-sync">⟳ Sync new games</button>' +
      "</div>" +
      "</div>";
    const head = wrap.querySelector("#d-bar-head");
    const body = wrap.querySelector("#d-bar-body");
    head.onclick = () => {
      body.hidden = !body.hidden;
      head.setAttribute("aria-expanded", String(!body.hidden));
      wrap.classList.toggle("d-bar--open", !body.hidden);
    };
    return wrap;
  }

  // --- insights + AI summary ---------------------------------------------------------------
  // ONE pinned block at the bottom of the right pane, in two layers:
  //
  //   collapsed  the numbers. Always visible, costs ~90px, never in the way.
  //   expanded   Snowie's prose summary of the whole game, on demand.
  //
  // They belong together because they answer the same question at two depths — the numbers say
  // WHAT happened, the summary says WHY. The real app already pairs them this way (#coach is the
  // templated quick summary, #coach-ai the LLM one, and the quick one collapses behind a toggle
  // once the AI one lands). This is that pattern, relocated to a fixed strip.
  //
  // Deliberately NOT a tab: the summary is game-scoped, so it must survive scrubbing. A tab would
  // hide it the moment you clicked into Moves to check a line.
  // The real Insights panel: cross-game patterns for the configured player over a time window,
  // mirroring renderInsights() in main.js. Deliberately NOT about the game on the board — per-game
  // accuracy moved to sharedRow() between the player cards, because a single game's accuracy is a
  // property of the game, not of the player pane.
  let insightsDays = 30;

  function insightsBlock() {
    const wrap = document.createElement("div");
    wrap.className = "d-insights";
    wrap.innerHTML =
      '<div class="d-insights-head">' +
      "<span>Insights</span>" +
      '<select class="d-ins-period" id="d-ins-period" title="Time window">' +
      '<option value="1">Today</option>' +
      '<option value="7">Last 7 days</option>' +
      '<option value="30" selected>Last 30 days</option>' +
      '<option value="0">All time</option>' +
      "</select>" +
      '<button type="button" class="d-ins-toggle" id="d-ins-toggle" ' +
      'title="Have Snowie write a fuller coaching summary of this game">' +
      "✨ AI summary</button>" +
      "</div>" +
      '<div class="d-ins-body" id="d-ins-body"></div>' +
      '<div class="d-ins-ai" id="d-ins-ai" hidden>' +
      '<div class="d-ins-ai-head">✨ Coach summary</div>' +
      "<p>" + P.summary + "</p>" +
      "</div>";

    const body = wrap.querySelector("#d-ins-body");
    const sel = wrap.querySelector("#d-ins-period");
    const btn = wrap.querySelector("#d-ins-toggle");
    const ai = wrap.querySelector("#d-ins-ai");

    function render() {
      const d = P.history[insightsDays];
      if (!d) {
        body.innerHTML = '<p class="d-ins-empty">No analyzed games in this period yet.</p>';
        return;
      }
      const r = d.results || {};
      const mt = d.mistake_totals || {};
      const parts = [];
      parts.push(
        '<div class="d-ins-stat"><b>' + d.games + "</b> game" + (d.games === 1 ? "" : "s") +
          " · " + (r.win || 0) + "W–" + (r.loss || 0) + "L–" + (r.draw || 0) + "D" +
          (d.avg_accuracy != null ? " · <b>" + d.avg_accuracy + "%</b> avg accuracy" : "") +
          "</div>"
      );
      parts.push(
        '<div class="d-ins-stat d-ins-stat--dim">' + (mt.blunder || 0) + " blunders · " +
          (mt.mistake || 0) + " mistakes · " + (mt.inaccuracy || 0) + " inaccuracies</div>"
      );
      const motifs = (d.top_motifs || []).slice(0, 5);
      if (motifs.length) {
        parts.push(
          '<h3 class="d-ins-h">Recurring themes</h3><ul class="d-ins-list">' +
            motifs
              .map(
                (m) =>
                  "<li>" + (m.label || m.motif) +
                  ' <span class="d-ins-dim">×' + m.count + "</span></li>"
              )
              .join("") +
            "</ul>"
        );
      }
      if (d.weakest_phase) {
        parts.push(
          '<div class="d-ins-stat">Weakest phase: <b>' + d.weakest_phase + "</b></div>"
        );
      }
      const ops = (d.openings || []).slice(0, 3);
      if (ops.length) {
        parts.push(
          '<h3 class="d-ins-h">Most played openings</h3><ul class="d-ins-list">' +
            ops
              .map(
                (o) =>
                  "<li>" + o.opening + ' <span class="d-ins-dim">×' + o.games +
                  (o.avg_accuracy != null ? " · " + o.avg_accuracy + "%" : "") +
                  "</span></li>"
              )
              .join("") +
            "</ul>"
        );
      }
      body.innerHTML = parts.join("");
    }

    sel.onchange = () => {
      insightsDays = Number(sel.value);
      render();
    };
    btn.onclick = () => {
      ai.hidden = !ai.hidden;
      btn.classList.toggle("d-ins-toggle--on", !ai.hidden);
      btn.textContent = ai.hidden ? "✨ AI summary" : "✨ AI summary ▴";
    };
    render();
    return wrap;
  }

  function gameMeta() {
    const wrap = document.createElement("div");
    wrap.className = "p-meta";
    wrap.innerHTML =
      "<b>" + P.white + "</b> <span class=\"p-dim\">(" + P.whiteElo + ")</span> vs " +
      "<b>" + P.black + "</b> <span class=\"p-dim\">(" + P.blackElo + ")</span>" +
      ' <span class="p-dim">· ' + P.result + " · " + P.timeControl + " · " + P.opening + "</span>";
    return wrap;
  }

  // --- tabs --------------------------------------------------------------------------------
  // A tiny tab strip. Panels are plain elements; only one is visible at a time.
  function tabs(items) {
    const wrap = document.createElement("div");
    wrap.className = "p-tabs";
    const strip = document.createElement("div");
    strip.className = "p-tabstrip";
    const body = document.createElement("div");
    body.className = "p-tabbody";
    items.forEach((it, i) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "p-tab" + (i === 0 ? " p-tab--on" : "");
      btn.textContent = it.label;
      btn.onclick = () => {
        [...strip.children].forEach((b) => b.classList.remove("p-tab--on"));
        btn.classList.add("p-tab--on");
        [...body.children].forEach((c, k) => (c.hidden = k !== i));
      };
      strip.appendChild(btn);
      const pane = document.createElement("div");
      pane.className = "p-pane";
      pane.hidden = i !== 0;
      pane.appendChild(it.el);
      body.appendChild(pane);
    });
    wrap.appendChild(strip);
    wrap.appendChild(body);
    return wrap;
  }

  window.PROTO_UI = {
    LABEL, ORDER, mountBoard, evalBar, clocks, playerCard, moveList, engineLines,
    reportCard, coachBlock, summaryBlock, chatBlock, insightsBlock, collapsibleBar,
    sharedRow, gameMeta, tabs,
  };
})();
