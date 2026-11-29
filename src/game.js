// Game rules only (no DOM), so they can be unit tested.
(function (root) {
  // Board size, hidden spawn rows, lock delay (ms) and how many times that delay can be reset
  const COLS = 10, ROWS = 20, HIDDEN = 2, LOCK_MS = 500, MAX_RESETS = 15;
  // Piece shapes: X is a filled cell
  const SHAPES = {
    I: ["....", "XXXX", "....", "...."], O: ["XX", "XX"], T: [".X.", "XXX", "..."],
    S: [".XX", "XX.", "..."], Z: ["XX.", ".XX", "..."], J: ["X..", "XXX", "..."], L: ["..X", "XXX", "..."],
  };
  // Offsets [x, y] tried in order when a rotation collides (wall kicks)
  const KICKS = [[0, 0], [-1, 0], [1, 0], [0, -1], [-1, -1], [1, -1], [-2, 0], [2, 0], [0, -2]];
  // Base points for clearing 0 to 4 lines at once
  const LINE_POINTS = [0, 100, 300, 500, 800];

  // matrix: converts a shape's text rows into a grid of 1s and 0s
  const matrix = type => SHAPES[type].map(row => [...row].map(c => (c === "X" ? 1 : 0)));
  // turn: returns a rotated copy of a grid (dir > 0 clockwise, otherwise counterclockwise)
  const turn = (m, dir) => m.map((row, y) => row.map((_, x) =>
    dir > 0 ? m[m.length - 1 - x][y] : m[x][m.length - 1 - y]));

  // Game: holds the whole match state and applies the rules
  class Game {
    // constructor: takes the random source (replaceable in tests) and starts a new match
    constructor(random = Math.random) { this.random = random; this.reset(); }

    // reset: clears the board, score, level and held piece, then spawns the first piece
    reset() {
      this.board = Array.from({ length: ROWS + HIDDEN }, () => Array(COLS).fill(null));
      this.queue = [];
      this.score = 0; this.lines = 0; this.level = 1;
      this.held = null; this.over = false;
      this.locks = 0; this.lastCleared = 0; // read by the UI to play sounds
      this.fill();
      this.spawn();
    }

    // "7-bag": every piece shows up once in each group of seven
    // fill: keeps the queue stocked by adding shuffled bags of all seven pieces
    fill() {
      while (this.queue.length < 7) {
        const bag = Object.keys(SHAPES);
        for (let i = bag.length - 1; i > 0; i--) {
          const j = Math.floor(this.random() * (i + 1));
          [bag[i], bag[j]] = [bag[j], bag[i]];
        }
        this.queue.push(...bag);
      }
    }

    // spawn: places the next piece (or the given one) at the top; the game ends if it does not fit
    spawn(type) {
      if (!type) { type = this.queue.shift(); this.fill(); this.canHold = true; }
      const m = matrix(type);
      this.piece = { type, m, x: Math.floor((COLS - m.length) / 2), y: type === "I" ? 1 : HIDDEN };
      this.fallTimer = 0; this.lockTimer = 0; this.resets = 0;
      this.lowest = this.piece.y;
      if (!this.fits(this.piece)) this.over = true;
    }

    // fits: true if every filled cell is inside the board and on an empty square
    fits({ m, x, y }) {
      return m.every((row, r) => row.every((v, c) => !v ||
        (x + c >= 0 && x + c < COLS && y + r >= 0 && y + r < ROWS + HIDDEN && !this.board[y + r][x + c])));
    }

    // grounded: true if the current piece cannot move down any further
    grounded() { return !this.fits({ ...this.piece, y: this.piece.y + 1 }); }

    // tryPlace: applies a new position or rotation if valid, and manages the lock delay
    tryPlace(next) {
      if (this.over || !this.fits(next)) return false;
      const wasGrounded = this.grounded();
      this.piece = next;
      if (next.y > this.lowest) { this.lowest = next.y; this.resets = 0; this.lockTimer = 0; }
      else if (wasGrounded && this.resets < MAX_RESETS) { this.resets++; this.lockTimer = 0; }
      return true;
    }

    // move: shifts the piece horizontally by dx
    move(dx) { return this.tryPlace({ ...this.piece, x: this.piece.x + dx }); }

    // rotate: rotates the piece, trying each wall kick until one fits
    rotate(dir = 1) {
      const m = turn(this.piece.m, dir);
      return KICKS.some(([dx, dy]) =>
        this.tryPlace({ ...this.piece, m, x: this.piece.x + dx, y: this.piece.y + dy }));
    }

    // softDrop: moves the piece down one row and awards 1 point
    softDrop() {
      const moved = this.tryPlace({ ...this.piece, y: this.piece.y + 1 });
      if (moved) { this.score += 1; this.fallTimer = 0; }
      return moved;
    }

    // ghostY: row where the piece would land (used for the ghost preview)
    ghostY() {
      let y = this.piece.y;
      while (this.fits({ ...this.piece, y: y + 1 })) y++;
      return y;
    }

    // hardDrop: drops the piece instantly, awards 2 points per row and locks it
    hardDrop() {
      if (this.over) return;
      const y = this.ghostY();
      this.score += 2 * (y - this.piece.y);
      this.piece.y = y;
      this.lock();
    }

    // hold: swaps the current piece with the held one, once per piece
    hold() {
      if (this.over || !this.canHold) return false;
      const previous = this.held;
      this.held = this.piece.type;
      this.spawn(previous);
      this.canHold = false;
      return true;
    }

    // lock: fixes the piece on the board, clears full lines, updates score and level, spawns the next
    lock() {
      const { m, x, y, type } = this.piece;
      let visible = false;
      m.forEach((row, r) => row.forEach((v, c) => {
        if (v) { this.board[y + r][x + c] = type; if (y + r >= HIDDEN) visible = true; }
      }));
      const kept = this.board.filter(row => row.some(cell => !cell));
      const cleared = this.board.length - kept.length;
      this.locks++;
      this.lastCleared = cleared;
      while (kept.length < ROWS + HIDDEN) kept.unshift(Array(COLS).fill(null));
      this.board = kept;
      this.score += LINE_POINTS[cleared] * this.level;
      this.lines += cleared;
      this.level = 1 + Math.floor(this.lines / 10);
      if (!visible && !cleared) this.over = true;
      else this.spawn();
    }

    // gravityMs: milliseconds per row of fall; gets shorter each level, minimum 50
    gravityMs() { return Math.max(50, 800 * Math.pow(0.85, this.level - 1)); }

    // tick: advances time, handling the lock delay or gravity
    tick(ms) {
      if (this.over) return;
      if (this.grounded()) {
        this.lockTimer += ms;
        if (this.lockTimer >= LOCK_MS) this.lock();
        return;
      }
      this.fallTimer += ms;
      while (this.fallTimer >= this.gravityMs() && !this.grounded()) {
        this.fallTimer -= this.gravityMs();
        this.tryPlace({ ...this.piece, y: this.piece.y + 1 });
      }
    }
  }

  const api = { Game, COLS, ROWS, HIDDEN, matrix };
  if (typeof module !== "undefined") module.exports = api; else root.Blockfall = api;
})(this);
