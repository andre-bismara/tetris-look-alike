/* Blockfall for the Mega Drive, Game Boy, Game Gear and PlayStation
   (the PlayStation build uses the Mega Drive screen layout: PLAT_MD + PLAT_PS1) */
#include "hal.h"
#include "data.h"

#ifdef PLAT_MD
#define ROWS 20
#define TOP 4                 /* screen row of the first visible board row */
#define LEFT 15               /* screen column of the first board column */
#else
#define ROWS 18               /* the small screens are 18 tiles tall */
#define TOP 0
#define LEFT 1
#endif
#define FIRST_ROW 4
#define FLOOR_ROW (FIRST_ROW + ROWS)
/* Game states */
enum { TITLE, PLAY, PAUSE, OVER };

uint8_t board[28 * 16];       /* 0 empty, 1..7 piece, 8 wall */
uint8_t state, ptype, prot, level, held, lines10;
int16_t ppos;
uint16_t lines;
uint32_t score, best;
static uint8_t queue[16], qlen, can_hold, fall, lock_timer, resets, lowest, das, soft;
static uint8_t redraw, moved, renumber, rescore;
static uint16_t seed;

/* rnd: advances the pseudo-random generator (shift register) */
static void rnd(void) { seed = (seed << 1) ^ ((seed & 0x8000) ? 0x2D : 0); }

/* fits: true if the current piece, at this position and rotation, touches nothing */
static uint8_t fits(int16_t pos, uint8_t rot) {
    const int16_t *s = &shapes[(ptype << 4) + (rot << 2)];
    uint8_t i;
    for (i = 0; i < 4; i++)
        if (board[pos + s[i]]) return 0;
    return 1;
}
/* grounded: true if the piece cannot move down */
static uint8_t grounded(void) { return !fits(ppos + 16, prot); }

/* add_score: adds points and updates the best score */
static void add_score(uint16_t points) {
    score += points;
    if (score > best) best = score;
    rescore = 1;
}

/* game_over: ends the match, stops the music and plays the closing effect */
static void game_over(void) {
    state = OVER;
    redraw = renumber = 1;
    music(0, 0);
    effect(sfx_over, 0);
}

/* fill_queue: refills the next-piece queue with shuffled bags of all seven pieces */
static void fill_queue(void) {
    uint8_t bag[7], i, j, k, t;
    while (qlen < 7) {
        for (i = 0; i < 7; i++) bag[i] = i;
        for (i = 6; i > 0; i--) {
            for (k = 0; k < 8; k++) rnd();
            j = seed >> 8;
            while (j > i) j -= i + 1;
            t = bag[i]; bag[i] = bag[j]; bag[j] = t;
        }
        for (i = 0; i < 7; i++) queue[qlen++] = bag[i];
    }
}

/* spawn_piece: puts the current piece at the top; game over if it does not fit */
static void spawn_piece(void) {
    ppos = spawn[ptype];
    prot = 0;
    fall = lock_timer = resets = 0;
    lowest = ppos >> 4;
    redraw = 1;
    if (!fits(ppos, 0)) game_over();
}

/* next_piece: takes the first queued piece and spawns it */
static void next_piece(void) {
    uint8_t i;
    ptype = queue[0];
    for (i = 0; i < 15; i++) queue[i] = queue[i + 1];
    qlen--;
    fill_queue();
    can_hold = 1;
    spawn_piece();
}

/* new_game: builds the walled board and resets all counters */
static void new_game(void) {
    uint16_t i;
    uint8_t c, r;
    for (i = 0; i < 28 * 16; i++) {
        c = i & 15; r = i >> 4;
        board[i] = (c < 3 || c >= 13 || r < 2 || r >= FLOOR_ROW) ? 8 : 0;
    }
    score = 0; lines = 0; lines10 = 0; level = 1; held = 0xFF; qlen = 0;
    renumber = 1;
    fill_queue();
    next_piece();
}

/* try_place: applies a move if valid and manages the lock delay */
static uint8_t try_place(int16_t pos, uint8_t rot) {
    uint8_t was;
    if (!fits(pos, rot)) return 0;
    was = grounded();
    ppos = pos; prot = rot;
    moved = 1;
    if ((uint8_t)(pos >> 4) > lowest) { lowest = pos >> 4; resets = 0; lock_timer = 0; }
    else if (was && resets < 15) { resets++; lock_timer = 0; }
    return 1;
}

/* shift: moves the piece sideways */
static void shift(int8_t dx) { if (try_place(ppos + dx, prot)) effect(sfx_move, 1); }

/* rotate: rotates the piece, trying wall kicks (dir 1 clockwise, 3 counterclockwise) */
static void rotate(uint8_t dir) {
    uint8_t rot = (prot + dir) & 3, k;
    for (k = 0; k < 9; k++)
        if (try_place(ppos + kicks[k], rot)) { effect(sfx_rotate, 0); return; }
}

/* ghost: position where the piece would land */
static int16_t ghost(void) {
    int16_t pos = ppos;
    while (fits(pos + 16, prot)) pos += 16;
    return pos;
}

/* clear_lines: removes full rows and returns how many */
static uint8_t clear_lines(void) {
    uint8_t cleared = 0, r, y, x;
    for (r = FLOOR_ROW - 1; r >= 2; r--) {
        for (x = 3; x < 13; x++)
            if (!board[(r << 4) + x]) break;
        if (x < 13) continue;
        cleared++;
        for (y = r; y >= 3; y--)
            for (x = 3; x < 13; x++) board[(y << 4) + x] = board[((y - 1) << 4) + x];
        for (x = 3; x < 13; x++) board[(2 << 4) + x] = 0;
        r++;                                   /* check the same row again */
    }
    return cleared;
}

/* lock_piece: fixes the piece, scores cleared lines, raises the level and spawns the next */
static void lock_piece(uint8_t dropped) {
    static const uint16_t points[5] = { 0, 100, 300, 500, 800 };
    const int16_t *s = &shapes[(ptype << 4) + (prot << 2)];
    uint8_t visible = 0, i, n, up = 0;
    int16_t at;
    for (i = 0; i < 4; i++) {
        at = ppos + s[i];
        board[at] = ptype + 1;
        if (at >= FIRST_ROW * 16) visible = 1;
    }
    redraw = 1;
    n = clear_lines();
    if (!n) {
        if (!visible) { game_over(); return; }
        if (!dropped) effect(sfx_lock, 0);
    } else {
        for (i = 0; i < level; i++) add_score(points[n]);
        for (i = 0; i < n; i++) {
            lines++;
            if (++lines10 == 10) { lines10 = 0; level++; up = 1; }
        }
        renumber = 1;
        effect(up ? sfx_level : n == 4 ? sfx_quad : sfx_clear, 0);
    }
    next_piece();
}

/* hard_drop: drops the piece to the bottom and locks it */
static void hard_drop(void) {
    int16_t to = ghost(), p;
    for (p = ppos; p < to; p += 16) add_score(2);
    ppos = to;
    effect(sfx_drop, 0);
    lock_piece(1);
}

/* hold: swaps with the held piece, once per piece */
static void hold(void) {
    uint8_t previous = held;
    if (!can_hold) return;
    effect(sfx_hold, 0);
    held = ptype;
    if (previous == 0xFF) next_piece();
    else { ptype = previous; spawn_piece(); }
    can_hold = 0;
}

/* wants_hold: true if the player pressed the hold command */
static uint8_t wants_hold(void) {
#ifdef PLAT_GG
    /* two buttons only: hold = both together */
    return (pressed & (PAD_A | PAD_B)) && (pad & (PAD_A | PAD_B)) == (PAD_A | PAD_B);
#else
    return pressed & PAD_SELECT;
#endif
}

/* play: handles one frame of input, soft drop, gravity and lock delay */
static void play(void) {
    if (pressed & PAD_UP) { hard_drop(); return; }
    if (wants_hold()) { hold(); if (state != PLAY) return; }
    else {
        if (pressed & PAD_A) rotate(1);
        if (pressed & PAD_B) rotate(3);
    }
    if (pressed & (PAD_LEFT | PAD_RIGHT)) { das = 10; shift(pressed & PAD_LEFT ? -1 : 1); }
    else if ((pad & (PAD_LEFT | PAD_RIGHT)) && --das == 0) { das = 3; shift(pad & PAD_LEFT ? -1 : 1); }
    if (!(pad & PAD_DOWN)) soft = 0;
    else if (soft) soft--;
    else { soft = 2; if (!grounded()) { ppos += 16; fall = 0; moved = 1; add_score(1); } }

    if (grounded()) {
        if (++lock_timer >= 30) lock_piece(0);
    } else if (++fall >= gravity[level > 20 ? 19 : level - 1]) {
        fall = 0;
        try_place(ppos + 16, prot);
    }
}

/* ---------------- drawing ---------------- */
/* text: writes a string with the font tiles */
static void text(uint8_t row, uint8_t col, const char *s) {
    uint8_t i;
    char ch;
    for (; (ch = *s) != 0; s++, col++) {
        if (ch == ' ') i = 0;
        else if (ch >= '0' && ch <= '9') i = ch - '0' + DIGIT0;
        else if (ch >= 'A' && ch <= 'Z') i = ch - 'A' + LETTER_A;
        else for (i = 0; CHARS[i] && CHARS[i] != ch; i++) {}
        put(row, col, FONT + i);
    }
}

/* number: writes an 8-digit number without using division */
static void number(uint8_t row, uint8_t col, uint32_t value) {
    static const uint32_t tens[8] = { 10000000, 1000000, 100000, 10000, 1000, 100, 10, 1 };
    char s[9];
    uint8_t i;
    for (i = 0; i < 8; i++) {
        s[i] = '0';
        while (value >= tens[i]) { value -= tens[i]; s[i]++; }
    }
    s[8] = 0;
    text(row, col, s);
}

/* screen cells covered by the falling piece and its ghost, so that a move only touches them */
static uint8_t used_row[8], used_col[8], used;

/* cells: draws the four cells of the current piece at a position and remembers them */
static void cells(int16_t pos, uint8_t tile) {
    const int16_t *s = &shapes[(ptype << 4) + (prot << 2)];
    uint8_t i, r, c;
    int16_t at;
    for (i = 0; i < 4; i++) {
        at = pos + s[i];
        if (at < FIRST_ROW * 16) continue;
        r = (uint8_t)(at >> 4) - FIRST_ROW; c = ((uint8_t)at & 15) - 3;
        put(TOP + r, LEFT + c, tile);
        used_row[used] = r; used_col[used] = c; used++;
    }
}

/* draw_piece: erases the previous cells and draws the ghost and the piece */
static void draw_piece(void) {
    uint8_t i;
    int16_t g = ghost();
    for (i = 0; i < used; i++) put(TOP + used_row[i], LEFT + used_col[i], 1);
    used = 0;
    cells(g, 10 + ptype);
    cells(ppos, 3 + ptype);
}

/* preview: draws a piece in a small side box (0xFF = empty) */
static void preview(uint8_t row, uint8_t col, uint8_t type) {
    uint8_t i, o, r, c;
    for (r = 0; r < 2; r++)
        for (c = 0; c < 4; c++) put(row + r, col + c, 0);
    if (type == 0xFF) return;
    for (i = 0; i < 4; i++) {
        o = shapes[(type << 4) + i];
        r = o >> 4; c = o & 15;
        put(row + r, col + c, 3 + type);
    }
}

#ifdef PLAT_MD
#define PANEL 4
#else
#define PANEL 12
#endif

/* draw_score: updates the score fields */
static void draw_score(void) {
#ifdef PLAT_MD
    number(11, PANEL, score); number(14, PANEL, best);
#else
    number(1, PANEL, score);
#endif
}

/* draw_numbers: updates score, level and lines */
static void draw_numbers(void) {
    draw_score();
#ifdef PLAT_MD
    number(17, PANEL, level); number(20, PANEL, lines);
#else
    number(4, PANEL, level); number(7, PANEL, lines);
#endif
}

/* draw_frame: draws the fixed labels and board borders */
static void draw_frame(void) {
    uint8_t r;
#ifdef PLAT_MD
    text(1, 15, "BLOCKFALL");
    text(3, PANEL, "HOLD");   text(10, PANEL, "SCORE"); text(13, PANEL, "BEST");
    text(16, PANEL, "LEVEL"); text(19, PANEL, "LINES"); text(3, 29, "NEXT");
    text(17, 28, "DPAD MOVE"); text(19, 28, "DOWN SOFT"); text(21, 28, "UP DROP");
    #ifdef PLAT_PS1
    text(23, 28, "O/X ROTATE"); text(25, 28, "SQUARE HOLD");
#else
    text(23, 28, "B/C ROTATE"); text(25, 28, "A HOLD");
#endif
#else
    text(0, PANEL, "SCORE"); text(3, PANEL, "LEVEL"); text(6, PANEL, "LINES");
    text(9, PANEL, "NEXT");  text(13, PANEL, "HOLD");
#endif
    for (r = 0; r < ROWS; r++) { put(TOP + r, LEFT - 1, 2); put(TOP + r, LEFT + 10, 2); }
}

/* draw: full redraw of the board, message box and previews */
static void draw(void) {
    uint8_t r, c, v, i;
    const uint8_t *row = &board[FIRST_ROW * 16 + 3];
    used = 0;
    for (r = 0; r < ROWS; r++, row += 16) {
        /* the message box covers the middle of the board */
        if (state != PLAY && r >= 5 && r <= 11) continue;
        for (c = 0; c < 10; c++) { v = row[c]; put(TOP + r, LEFT + c, v ? 2 + v : 1); }
    }
    if (state == PLAY) draw_piece();
    else {
        for (r = 5; r <= 11; r++) text(TOP + r, LEFT, "          ");
        if (state == TITLE) { text(TOP + 6, LEFT, "BLOCKFALL"); text(TOP + 9, LEFT + 2, "PRESS"); text(TOP + 10, LEFT + 2, "START"); }
        else if (state == PAUSE) { text(TOP + 7, LEFT + 2, "PAUSED"); text(TOP + 9, LEFT + 2, "PRESS"); text(TOP + 10, LEFT + 2, "START"); }
        else {
            text(TOP + 5, LEFT, "GAME OVER");
            text(TOP + 7, LEFT + 3, "BEST"); number(TOP + 8, LEFT + 1, best);
            text(TOP + 10, LEFT + 2, "PRESS"); text(TOP + 11, LEFT + 2, "START");
        }
    }
#ifdef PLAT_MD
    preview(5, PANEL, state == TITLE ? 0xFF : held);
    for (i = 0; i < 3; i++) preview(5 + 3 * i, 29, state == TITLE ? 0xFF : queue[i]);
#else
    i = state == TITLE;
    preview(10, PANEL + 1, i ? 0xFF : queue[0]);
    preview(14, PANEL + 1, i ? 0xFF : held);
#endif
}

/* main: initialises the hardware and runs the game loop, one pass per frame */
void main(void) {
    hal_init(tiles, TILE_COUNT);
    hal_colors(0, palette, 16);
    seed = 0xACE1;
    new_game();
    state = TITLE;
    draw_frame();
    redraw = renumber = 1;
    for (;;) {
        if (redraw) { redraw = moved = 0; draw(); }
        else if (moved) { moved = 0; draw_piece(); }
        if (renumber) { renumber = rescore = 0; draw_numbers(); }
        else if (rescore) { rescore = 0; draw_score(); }
        hal_frame();
        if (++seed == 0) seed = 1;             /* the player's timing adds randomness */
        if (state == PLAY) {
            if (pressed & PAD_START) { state = PAUSE; redraw = 1; music(0, 0); }
            else play();
        } else if (pressed & PAD_START) {
            if (state != PAUSE) new_game();
            state = PLAY;
            redraw = 1;
            music(mus_melody, mus_bass);
        }
    }
}
