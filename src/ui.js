const { Game, COLS, ROWS, HIDDEN, matrix } = Blockfall;
const $ = id => document.getElementById(id);
const COLORS = { I: "#4cc9f0", O: "#ffd166", T: "#b388ff", S: "#80ed99", Z: "#ff6b6b", J: "#5c7cfa", L: "#ff9f43" };
const SIZE = 30, DAS = 160, ARR = 45, SOFT = 45;
const board = $("board").getContext("2d");
const game = new Game();
let state = "menu"; // menu | playing | paused | over
let last = 0, best = 0;
const held = new Map(); // keys being held down -> time until next repeat

try { best = Number(localStorage.getItem("best")) || 0; } catch { /* storage unavailable */ }

// cell: draws one rounded square with the given color and opacity
function cell(ctx, x, y, size, color, alpha = 1) {
  ctx.globalAlpha = alpha;
  ctx.fillStyle = color;
  ctx.beginPath();
  ctx.roundRect(x + 1, y + 1, size - 2, size - 2, size / 4);
  ctx.fill();
  ctx.globalAlpha = 1;
}

// drawPiece: draws all filled cells of a piece grid at pixel position x, y
function drawPiece(ctx, m, x, y, size, color, alpha) {
  m.forEach((row, r) => row.forEach((v, c) => {
    if (v) cell(ctx, x + c * size, y + r * size, size, color, alpha);
  }));
}

// preview: draws a list of pieces stacked in a side canvas (hold and next)
function preview(canvas, types) {
  const ctx = canvas.getContext("2d"), size = 20;
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  types.forEach((type, i) => {
    const m = matrix(type);
    drawPiece(ctx, m, (canvas.width - m.length * size) / 2, i * 64 + (type === "I" ? 0 : 10), size, COLORS[type]);
  });
}

// draw: redraws the board, ghost piece, active piece, previews and counters
function draw() {
  board.clearRect(0, 0, COLS * SIZE, ROWS * SIZE);
  for (let y = 0; y < ROWS; y++) for (let x = 0; x < COLS; x++) {
    const type = game.board[y + HIDDEN][x];
    cell(board, x * SIZE, y * SIZE, SIZE, type ? COLORS[type] : "#ffffff", type ? 1 : 0.04);
  }
  if (state !== "menu" && !game.over) {
    const { m, x, y, type } = game.piece;
    drawPiece(board, m, x * SIZE, (game.ghostY() - HIDDEN) * SIZE, SIZE, COLORS[type], 0.22);
    drawPiece(board, m, x * SIZE, (y - HIDDEN) * SIZE, SIZE, COLORS[type]);
  }
  preview($("hold"), game.held ? [game.held] : []);
  preview($("next"), state === "menu" ? [] : game.queue.slice(0, 3));
  $("score").textContent = game.score;
  $("lines").textContent = game.lines;
  $("level").textContent = game.level;
  $("best").textContent = best;
}

// label: updates the sound button text
function label() { $("mute").textContent = Sound.muted ? "Sound: Off" : "Sound: On"; }
// toggleSound: mutes or unmutes and refreshes the button
function toggleSound() { Sound.toggle(); label(); }

// plays the sound for whatever happened to the board since the last check
let seen = { locks: 0, level: 1, dropped: false };
// announce: compares with the last seen state and picks the effect to play
function announce() {
  if (game.locks !== seen.locks) {
    if (game.level > seen.level) Sound.play("level");
    else if (game.lastCleared) Sound.play(game.lastCleared === 4 ? "quad" : "clear");
    else Sound.play(seen.dropped ? "drop" : "lock");
    seen = { locks: game.locks, level: game.level, dropped: false };
  }
}

// show: switches screen state (menu, playing, paused, over) and updates the overlay
function show(next) {
  state = next;
  if (next === "paused" || next === "over") Sound.stopMusic();
  if (next === "over") Sound.play("over");
  held.clear();
  $("overlay").hidden = next === "playing";
  $("title").textContent = { menu: "BLOCKFALL", paused: "Paused", over: "Game Over", playing: "" }[next];
  $("subtitle").textContent = next === "over" ? `Final score: ${game.score}` : "";
  $("play").textContent = { menu: "Start game", paused: "Resume", over: "Play again", playing: "" }[next];
  $("restart").hidden = next !== "paused";
  // no autofocus after a game: a late Space press must not skip the "Game Over" screen
  if (next === "menu") $("play").focus();
}

// start: begins a new match (fresh = true) or resumes a paused one
function start(fresh) {
  if (fresh) {
    game.reset();
    seen = { locks: 0, level: 1, dropped: false };
  }
  Sound.startMusic(fresh);
  $("play").blur();
  show("playing");
}

// Maps each keyboard code to its game action
const ACTIONS = {
  ArrowLeft: () => sfx(game.move(-1), "move"), ArrowRight: () => sfx(game.move(1), "move"),
  ArrowDown: () => game.softDrop(),
  ArrowUp: () => sfx(game.rotate(1), "rotate"), KeyX: () => sfx(game.rotate(1), "rotate"),
  KeyZ: () => sfx(game.rotate(-1), "rotate"),
  Space: () => { seen.dropped = true; game.hardDrop(); announce(); },
  KeyC: () => sfx(game.hold(), "hold"), ShiftLeft: () => sfx(game.hold(), "hold"),
};
// sfx: plays an effect only if the action actually happened
function sfx(happened, name) { if (happened) Sound.play(name); }

// Key press: handles mute and pause, runs actions and starts auto-repeat
addEventListener("keydown", e => {
  if (e.code === "KeyM") { if (!e.repeat) toggleSound(); return; }
  if (e.code === "KeyP" || e.code === "Escape") {
    if (!e.repeat && state === "playing") show("paused");
    else if (!e.repeat && state === "paused") start(false);
    return;
  }
  if (state !== "playing" || !ACTIONS[e.code]) return;
  e.preventDefault();
  if (e.repeat) return; // repetition is handled by the game loop
  ACTIONS[e.code]();
  if (e.code === "ArrowDown") held.set(e.code, SOFT);
  if (e.code === "ArrowLeft" || e.code === "ArrowRight") {
    held.delete("ArrowLeft"); held.delete("ArrowRight");
    held.set(e.code, DAS);
  }
});
// Key release: stops auto-repeat for that key
addEventListener("keyup", e => held.delete(e.code));
// Pauses automatically when the window loses focus
addEventListener("blur", () => { if (state === "playing") show("paused"); });
$("play").onclick = () => start(state !== "paused");
$("restart").onclick = () => start(true);
$("mute").onclick = () => { toggleSound(); $("mute").blur(); };
label();

// loop: per-frame update (key repeat, gravity, best score, game over) and redraw
function loop(now) {
  const ms = Math.min(now - last, 100);
  last = now;
  if (state === "playing") {
    for (const [code, wait] of held) {
      let left = wait - ms;
      while (left <= 0) { ACTIONS[code](); left += code === "ArrowDown" ? SOFT : ARR; }
      held.set(code, left);
    }
    game.tick(ms);
    announce();
    if (game.score > best) {
      best = game.score;
      try { localStorage.setItem("best", best); } catch { /* storage unavailable */ }
    }
    if (game.over) show("over");
  }
  draw();
  requestAnimationFrame(loop);
}

show("menu");
requestAnimationFrame(now => { last = now; loop(now); });
