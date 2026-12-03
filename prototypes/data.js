/* Shared fake data for the layout prototypes.
 *
 * These files exist to answer ONE question: where should each panel live? They are deliberately
 * static — no backend, no analysis, no state. The board is a real Chessground instance so the
 * proportions are honest, but the moves, evals and coach text are hand-written.
 *
 * Delete this folder once a direction is chosen; nothing in the app imports it.
 */
window.PROTO = {
  white: "Michael142307",
  black: "chessplayer_de",
  whiteElo: 1284,
  blackElo: 1301,
  result: "0–1",
  timeControl: "15+10",
  opening: "Queen's Pawn Game: Chigorin Variation",
  accuracy: { white: 78.4, black: 88.9 },

  // A real position from the game, so the board isn't the starting array.
  fen: "r1bq1rk1/pp2bppp/2n1pn2/2pp4/3P4/2PBPN2/PP1N1PPP/R1BQ1RK1 w - - 0 9",

  // [san, label, winPercentAfter] — label drives the glyph + colour.
  moves: [
    ["d4", "book", 52], ["Nf6", "book", 51], ["c4", "book", 53], ["e6", "book", 52],
    ["Nc3", "book", 52], ["d5", "book", 51], ["Nf3", "book", 52], ["Nc6", "book", 51],
    ["e3", "good", 50], ["Be7", "good", 51], ["Bd3", "excellent", 52], ["O-O", "best", 50],
    ["O-O", "good", 49], ["dxc4", "inaccuracy", 55], ["Bxc4", "good", 54], ["a6", "book", 53],
    ["a3", "good", 52], ["b5", "mistake", 61], ["Ba2", "good", 60], ["Bb7", "best", 59],
    ["Qe2", "good", 58], ["Qd7", "good", 57], ["Rd1", "inaccuracy", 63], ["Rfd8", "best", 62],
    ["Ne5", "blunder", 79], ["Nxe5", "best", 78], ["dxe5", "good", 77], ["Nd5", "great", 76],
    ["Qh5", "mistake", 88], ["g6", "best", 87], ["Qh6", "miss", 95], ["Nxe3", "best", 94],
  ],

  // The three engine lines for the position above.
  lines: [
    { rank: 1, pv: "Ne5 Nxe5 dxe5 Nd7 f4", eval: "+0.34", win: 55, cls: "best" },
    { rank: 2, pv: "Qe2 b4 axb4 cxb4 Ne4", eval: "+0.18", win: 52, cls: "near" },
    { rank: 3, pv: "Re1 b4 cxb4 cxb4 Ne4", eval: "+0.05", win: 50, cls: "mid" },
  ],

  // The move currently under review, and the coach's take on it.
  review: {
    moveNo: 13,
    side: "white",
    san: "Ne5",
    label: "blunder",
    glyph: "??",
    drop: "−16.2% win chance",
    best: "Nd2",
    comment:
      "Ne5 looks active but the knight has no retreat square and Black can simply take it. " +
      "After Nxe5 dxe5 the e5 pawn cramps your own bishop and Black's Nd5 lands on an " +
      "outpost you cannot challenge.",
    why: "You were equal here. Nd2 keeps the tension and prepares b4.",
  },

  // The report card, both sides.
  report: {
    white: { brilliant: 0, great: 1, best: 4, excellent: 3, good: 9, book: 8, inaccuracy: 2, mistake: 2, blunder: 1, miss: 1 },
    black: { brilliant: 0, great: 2, best: 6, excellent: 4, good: 7, book: 8, inaccuracy: 1, mistake: 0, blunder: 0, miss: 0 },
  },

  // A short coach summary, as the LLM would write it.
  summary:
    "You played the opening cleanly and were equal until move 13. The game turned on two " +
    "decisions: Ne5 (a piece with no retreat) and Qh5 (chasing a tactic that wasn't there). " +
    "Both are the same habit — committing before checking what your opponent can do. Your " +
    "best stretch was moves 7–11, where you developed with purpose and didn't rush.",

  // Cross-game history, as GET /api/insights?days=N returns it. This is the real Insights panel:
  // it is about the player over many games, NOT about the game on the board. Per-game accuracy
  // lives in the shared row between the player cards, not here.
  history: {
    30: {
      games: 24,
      results: { win: 11, loss: 9, draw: 4 },
      avg_accuracy: 78.4,
      mistake_totals: { blunder: 31, mistake: 68, inaccuracy: 142 },
      top_motifs: [
        { label: "Hanging piece", count: 14 },
        { label: "Missed fork", count: 9 },
        { label: "Premature queen sortie", count: 7 },
        { label: "Back-rank weakness", count: 5 },
        { label: "Pawn-grab in the middlegame", count: 4 },
      ],
      weakest_phase: "middlegame",
      openings: [
        { opening: "Queen's Pawn: Chigorin", games: 8, avg_accuracy: 81.2 },
        { opening: "Italian Game", games: 6, avg_accuracy: 76.9 },
        { opening: "Sicilian Defence", games: 4, avg_accuracy: 72.1 },
      ],
    },
    7: {
      games: 6,
      results: { win: 3, loss: 2, draw: 1 },
      avg_accuracy: 80.1,
      mistake_totals: { blunder: 6, mistake: 15, inaccuracy: 33 },
      top_motifs: [
        { label: "Hanging piece", count: 4 },
        { label: "Missed fork", count: 2 },
        { label: "Back-rank weakness", count: 1 },
      ],
      weakest_phase: "endgame",
      openings: [
        { opening: "Queen's Pawn: Chigorin", games: 3, avg_accuracy: 83.4 },
        { opening: "Italian Game", games: 2, avg_accuracy: 78.0 },
      ],
    },
    1: {
      games: 1,
      results: { win: 1, loss: 0, draw: 0 },
      avg_accuracy: 88.9,
      mistake_totals: { blunder: 0, mistake: 0, inaccuracy: 1 },
      top_motifs: [{ label: "Hanging piece", count: 1 }],
      weakest_phase: "middlegame",
      openings: [{ opening: "Queen's Pawn: Chigorin", games: 1, avg_accuracy: 88.9 }],
    },
    0: {
      games: 24,
      results: { win: 11, loss: 9, draw: 4 },
      avg_accuracy: 78.4,
      mistake_totals: { blunder: 31, mistake: 68, inaccuracy: 142 },
      top_motifs: [
        { label: "Hanging piece", count: 14 },
        { label: "Missed fork", count: 9 },
        { label: "Premature queen sortie", count: 7 },
        { label: "Back-rank weakness", count: 5 },
        { label: "Pawn-grab in the middlegame", count: 4 },
      ],
      weakest_phase: "middlegame",
      openings: [
        { opening: "Queen's Pawn: Chigorin", games: 8, avg_accuracy: 81.2 },
        { opening: "Italian Game", games: 6, avg_accuracy: 76.9 },
        { opening: "Sicilian Defence", games: 4, avg_accuracy: 72.1 },
      ],
    },
  },

  chat: [
    { who: "you", text: "why is Ne5 bad?" },
    {
      who: "coach",
      text:
        "Because the knight has nowhere to go. Black plays Nxe5, and if you recapture with dxe5 " +
        "your own pawn blocks the bishop on c1. Nd2 was the move — it keeps the tension.",
    },
  ],
};
