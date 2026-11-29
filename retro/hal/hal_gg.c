#include "hal.h"

__sfr __at 0xBE VDP_DATA;
__sfr __at 0xBF VDP_CTRL;
__sfr __at 0x7F PSG_PORT;
__sfr __at 0xDC PAD_PORT;
__sfr __at 0x00 START_PORT;
#define PSG_WRITE(v) (PSG_PORT = (v))
#include "psg.h"

uint8_t pad, pressed;
uint8_t canvas[SCREEN_H][SCREEN_W];
static uint8_t dirty[SCREEN_H];

/* address: sets the video memory address */
static void address(uint16_t at) { VDP_CTRL = at & 0xFF; VDP_CTRL = at >> 8; }
/* reg: writes a video chip register */
static void reg(uint8_t r, uint8_t v) { VDP_CTRL = v; VDP_CTRL = 0x80 | r; }

/* hal_init: configures video, uploads tiles and silences sound */
void hal_init(const uint8_t *tiles, uint16_t count) {
    static const uint8_t regs[11] = { 0x04, 0x80, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00, 0x00, 0x00, 0xFF };
    uint16_t i;
    (void)VDP_CTRL;
    for (i = 0; i < 11; i++) reg(i, regs[i]);
    address(0x4000);
    for (i = 0; i < 0x4000; i++) VDP_DATA = 0;
    address(0x4000);
    for (i = 0; i < count * 32; i++) VDP_DATA = tiles[i];
    address(0x4000 | 0x3F00);
    VDP_DATA = 0xD0;                                 /* no sprites */
    for (i = 0; i < 4; i++) snd_off(i);
    reg(1, 0xC0);
}

/* hal_colors: writes palette colours */
void hal_colors(uint8_t first, const uint16_t *colors, uint8_t n) {
    uint8_t i;
    address(0xC000 | (first * 2));
    for (i = 0; i < n; i++) { VDP_DATA = colors[i] & 0xFF; VDP_DATA = colors[i] >> 8; }
    if (first == 0) { address(0xC000 | 32); VDP_DATA = colors[0] & 0xFF; VDP_DATA = colors[0] >> 8; }
}

/* put: changes one screen tile and marks its row as dirty */
void put(uint8_t row, uint8_t col, uint8_t tile) {
    if (canvas[row][col] != tile) { canvas[row][col] = tile; dirty[row] = 1; }
}

/* read_pad: reads the buttons and detects new presses */
static void read_pad(void) {
    uint8_t keys = ~PAD_PORT, now;
    now = keys & 0x0F;
    if (keys & 0x20) now |= PAD_A;                   /* button 2 */
    if (keys & 0x10) now |= PAD_B;                   /* button 1 */
    if (!(START_PORT & 0x80)) now |= PAD_START;
    pressed = now & ~pad;
    pad = now;
}

/* hal_frame: waits for vblank, copies changed rows, updates sound and input */
void hal_frame(void) {
    uint8_t r, c;
    (void)VDP_CTRL;
    while (!(VDP_CTRL & 0x80)) {}
    for (r = 0; r < SCREEN_H; r++) {
        if (!dirty[r]) continue;
        dirty[r] = 0;
        /* the Game Gear shows a 20x18 window starting at column 6, row 3 */
        address(0x4000 | (0x3800 + (r + 3) * 64 + 12));
        for (c = 0; c < SCREEN_W; c++) {
            VDP_DATA = canvas[r][c];
            __asm__("nop\n nop\n nop");     /* the video chip needs a short gap */
            VDP_DATA = 0;
        }
    }
    sound_tick();
    read_pad();
}
