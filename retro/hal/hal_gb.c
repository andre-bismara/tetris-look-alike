#include "hal.h"
#include "periods.h"

#define REG(a) (*(volatile uint8_t *)(a))
#define P1 REG(0xFF00)
#define LCDC REG(0xFF40)
#define STAT REG(0xFF41)
#define SCY REG(0xFF42)
#define SCX REG(0xFF43)
#define LY REG(0xFF44)
#define BGP REG(0xFF47)
#define VRAM ((volatile uint8_t *)0x8000)
#define MAP ((volatile uint8_t *)0x9800)

uint8_t pad, pressed;
uint8_t canvas[SCREEN_H][SCREEN_W];
static uint8_t dirty[SCREEN_H];

/* hal_init: turns the screen off, loads tiles, sets up sound and turns the screen on */
void hal_init(const uint8_t *tiles, uint16_t count) {
    uint16_t i;
    uint8_t k;
    if (LCDC & 0x80) while (LY < 144) {}
    LCDC = 0;
    for (i = 0; i < 0x2000; i++) VRAM[i] = 0;
    for (i = 0; i < count * 16; i++) VRAM[i] = tiles[i];
    SCX = 0; SCY = 0; BGP = 0xE4;
    REG(0xFF26) = 0x80; REG(0xFF24) = 0x77; REG(0xFF25) = 0xFF; REG(0xFF10) = 0;
    REG(0xFF1A) = 0;
    for (k = 0; k < 16; k++)                        /* triangle wave for the bass */
        REG(0xFF30 + k) = k < 8 ? (uint8_t)((k * 2) << 4 | (k * 2 + 1)) : (uint8_t)((31 - k * 2) << 4 | (30 - k * 2));
    LCDC = 0x91;
}

/* hal_colors: does nothing, the Game Boy has no colour here */
void hal_colors(uint8_t first, const uint16_t *colors, uint8_t n) { first; colors; n; }

/* put: changes one screen tile and marks its row as dirty */
void put(uint8_t row, uint8_t col, uint8_t tile) {
    if (canvas[row][col] != tile) { canvas[row][col] = tile; dirty[row] = 1; }
}

/* snd_off: silences a channel */
void snd_off(uint8_t ch) {
    if (ch == 0) REG(0xFF17) = 0;
    else if (ch == 1) REG(0xFF1A) = 0;
    else REG(0xFF12) = 0;
}
/* snd_hold: nothing to do while a note sounds */
void snd_hold(uint8_t ch, uint8_t age) { ch; age; }      /* the hardware envelope decays */
/* snd_note: starts a note on a channel */
void snd_note(uint8_t ch, uint8_t note) {
    uint16_t f = ch == 1 ? wave_periods[note] : pulse_periods[note];
    if (ch == 1) {
        REG(0xFF1A) = 0x80; REG(0xFF1C) = 0x20;
        REG(0xFF1D) = f & 0xFF; REG(0xFF1E) = 0x80 | (f >> 8);
    } else if (ch == 0) {
        REG(0xFF16) = 0x80; REG(0xFF17) = 0x94;
        REG(0xFF18) = f & 0xFF; REG(0xFF19) = 0x80 | (f >> 8);
    } else {
        REG(0xFF11) = 0x80; REG(0xFF12) = 0xC3;
        REG(0xFF13) = f & 0xFF; REG(0xFF14) = 0x80 | (f >> 8);
    }
}

/* read_pad: reads the buttons and detects new presses */
static void read_pad(void) {
    uint8_t dirs, keys, now = 0;
    P1 = 0x20; dirs = P1; dirs = P1; dirs = ~P1;
    P1 = 0x10; keys = P1; keys = P1; keys = ~P1;
    P1 = 0x30;
    if (dirs & 1) now |= PAD_RIGHT;
    if (dirs & 2) now |= PAD_LEFT;
    if (dirs & 4) now |= PAD_UP;
    if (dirs & 8) now |= PAD_DOWN;
    if (keys & 1) now |= PAD_A;
    if (keys & 2) now |= PAD_B;
    if (keys & 4) now |= PAD_SELECT;
    if (keys & 8) now |= PAD_START;
    pressed = now & ~pad;
    pad = now;
}

/* hal_frame: waits for vblank, updates sound, screen and input */
void hal_frame(void) {
    uint8_t r, c, tile;
    volatile uint8_t *at;
    while (LY == 144) {}
    while (LY != 144) {}
    sound_tick();
    for (r = 0; r < SCREEN_H; r++) {
        if (!dirty[r]) continue;
        dirty[r] = 0;
        at = MAP + (uint16_t)r * 32;
        for (c = 0; c < SCREEN_W; c++) {
            tile = canvas[r][c];
            while (STAT & 2) {}                     /* wait until video memory is free */
            at[c] = tile;
        }
    }
    read_pad();
}
