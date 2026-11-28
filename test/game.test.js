const test = require("node:test");
const assert = require("node:assert");
const { Game, COLS, ROWS, HIDDEN, matrix } = require("../src/game.js");
const put = (g, type, x, y) => { g.piece = { type, m: matrix(type), x, y }; g.lowest = y; };

test("bag deals all seven pieces", () => {
  const g = new Game();
  assert.strictEqual(new Set([g.piece.type, ...g.queue.slice(0, 6)]).size, 7);
});
test("walls stop movement", () => {
  const g = new Game();
  for (let i = 0; i < 20; i++) g.move(-1);
  assert.strictEqual(g.move(-1), false);
  assert.ok(g.fits(g.piece));
});
test("rotation kicks off the wall", () => {
  const g = new Game();
  put(g, "I", 0, 5); g.rotate(1);
  while (g.move(-1));
  assert.ok(g.rotate(1));
  assert.ok(g.fits(g.piece));
});
test("full line is cleared and scored", () => {
  const g = new Game();
  const bottom = ROWS + HIDDEN - 1;
  g.board[bottom] = g.board[bottom].map((_, x) => (x < COLS - 4 ? "O" : null));
  put(g, "I", COLS - 4, 2);
  g.hardDrop();
  assert.strictEqual(g.lines, 1);
  assert.ok(g.score >= 100);
  assert.ok(g.board[bottom].every(c => !c));
});
test("hold works once per piece", () => {
  const g = new Game(), first = g.piece.type;
  assert.ok(g.hold());
  assert.strictEqual(g.held, first);
  assert.strictEqual(g.hold(), false);
});
test("piece falls, then locks", () => {
  const g = new Game();
  for (let i = 0; i < 400 && g.board.flat().every(c => !c); i++) g.tick(100);
  assert.strictEqual(g.board.flat().filter(Boolean).length, 4);
});
test("game ends when the stack reaches the top", () => {
  const g = new Game();
  for (let i = 0; i < 100 && !g.over; i++) g.hardDrop();
  assert.ok(g.over);
});
