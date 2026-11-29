#include <stddef.h>
#include "hal.h"

#define VDP_DATA (*(volatile uint16_t *)0xC00000)
#define VDP_CTRL (*(volatile uint16_t *)0xC00004)
#define VDP_CTRL32 (*(volatile uint32_t *)0xC00004)
#define PAD_DATA (*(volatile uint8_t *)0xA10003)
#define PAD_CTRL (*(volatile uint8_t *)0xA10009)
#define PSG_WRITE(v) (*(volatile uint8_t *)0xC00011 = (v))
#include "psg.h"

uint8_t pad, pressed;
uint8_t canvas[SCREEN_H][SCREEN_W];
static uint8_t dirty[SCREEN_H];

/* address: points the video chip at a memory location (VRAM, CRAM or VSRAM) */
static void address(uint32_t kind, uint16_t at) {
    VDP_CTRL32 = kind | ((uint32_t)(at & 0x3FFF) << 16) | (at >> 14);
}

/* hal_init: configures the Mega Drive video chip, uploads tiles and silences sound */
void hal_init(const uint8_t *tiles, uint16_t count) {
    /* H40, planes at 0xC000/0xE000, 64x32 cells, sprite table at 0xD800 */
    static const uint8_t regs[19] = { 0x04, 0x44, 0x30, 0x2C, 0x07, 0x6C, 0, 0, 0, 0,
                                      0xFF, 0x00, 0x81, 0x37, 0, 0x02, 0x01, 0, 0 };
    uint16_t i;
    for (i = 0; i < 19; i++) VDP_CTRL = 0x8000 | (i << 8) | regs[i];
    address(0x40000000, 0);
    for (i = 0; i < 0x8000; i++) VDP_DATA = 0;
    address(0x40000010, 0);
    VDP_DATA = 0; VDP_DATA = 0;
    address(0x40000000, 0);
    for (i = 0; i < count * 16; i++) VDP_DATA = (tiles[2 * i] << 8) | tiles[2 * i + 1];
    PAD_CTRL = 0x40;
    for (i = 0; i < 4; i++) snd_off(i);
}

/* hal_colors: writes palette colours */
void hal_colors(uint8_t first, const uint16_t *colors, uint8_t n) {
    address(0xC0000000, first * 2);
    while (n--) VDP_DATA = *colors++;
}

/* put: changes one screen tile and marks its row as dirty */
void put(uint8_t row, uint8_t col, uint8_t tile) {
    if (canvas[row][col] != tile) { canvas[row][col] = tile; dirty[row] = 1; }
}

/* read_pad: reads the controller and detects new presses */
static void read_pad(void) {
    uint8_t high, low, now = 0;
    PAD_DATA = 0x40;
    __asm__ volatile("nop\n nop\n nop\n nop");
    high = ~PAD_DATA;                             /* C B R L D U */
    PAD_DATA = 0;
    __asm__ volatile("nop\n nop\n nop\n nop");
    low = ~PAD_DATA;                              /* Start A 0 0 D U */
    now = high & 0x0F;
    if (high & 0x20) now |= PAD_A;                /* C */
    if (high & 0x10) now |= PAD_B;                /* B */
    if (low & 0x10) now |= PAD_SELECT;            /* A */
    if (low & 0x20) now |= PAD_START;
    pressed = now & ~pad;
    pad = now;
}

/* hal_frame: waits for vblank, copies changed rows, updates sound and input */
void hal_frame(void) {
    uint8_t r, c;
    while (VDP_CTRL & 8) {}
    while (!(VDP_CTRL & 8)) {}
    for (r = 0; r < SCREEN_H; r++) {
        if (!dirty[r]) continue;
        dirty[r] = 0;
        address(0x40000000, 0xC000 + r * 128);
        for (c = 0; c < SCREEN_W; c++) VDP_DATA = canvas[r][c];
    }
    sound_tick();
    read_pad();
}

/* Minimal memset and memcpy, since there is no standard library */
void *memset(void *d, int v, size_t n) { uint8_t *p = d; while (n--) *p++ = v; return d; }
void *memcpy(void *d, const void *s, size_t n) { uint8_t *p = d; const uint8_t *q = s; while (n--) *p++ = *q++; return d; }
