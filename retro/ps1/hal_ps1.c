/* PlayStation layer (PSn00bSDK): 40x28 tiles as 8x8 sprites, effects on one SPU
   voice, and the background music played from audio track 2 of the disc. */
#include <stdint.h>
#include <psxgpu.h>
#include <psxapi.h>
#include <psxetc.h>
#include <psxpad.h>
#include <psxspu.h>
#include <psxcd.h>
#include <hwregs_c.h>

/* the SDK uses some of the names defined by hal.h, so keep its values first */
enum {
    K_UP = PAD_UP, K_DOWN = PAD_DOWN, K_LEFT = PAD_LEFT, K_RIGHT = PAD_RIGHT, K_START = PAD_START,
    K_CW = PAD_CIRCLE, K_CCW = PAD_CROSS,
    K_HOLD = PAD_SQUARE | PAD_TRIANGLE | PAD_L1 | PAD_R1 | PAD_SELECT
};
#include "hal.h"
#include "periods.h"

extern uint8_t state;                       /* game state, from game.c */
#define STATE_PAUSE 2

#define TEX_X  640
#define CLUT_Y 480
#define TOP_Y  8                            /* centres 28 rows on a 240 line screen */
#define SQUARE_ADDR 0x1010

typedef struct {
    DISPENV disp; DRAWENV draw;
    uint32_t ot[1];
    DR_TPAGE page;
    SPRT_8 sprite[SCREEN_W * SCREEN_H];
} Buffer;

static Buffer buf[2];
static int cur;
static uint8_t screen[SCREEN_H][SCREEN_W];
static uint8_t padbuf[2][34];
static uint16_t clut[16] __attribute__((aligned(4)));
uint8_t pad, pressed;

/* ---------------- music (CD audio) ---------------- */
static volatile uint8_t track_ended;
static uint8_t music_on, music_paused;

/* track_end: called by the CD drive when the music track finishes */
static void track_end(CdlIntrResult result, uint8_t *data) { track_ended = 1; }

/* cd_command: waits for the drive, then sends a command */
static void cd_command(CdlCommand command, const void *param) {
    CdSync(0, 0);
    CdControl(command, param, 0);
}

/* play_track: plays the music track from the start */
static void play_track(void) {
    static const uint8_t track = 2;         /* BCD */
    track_ended = 0;
    cd_command(CdlPlay, &track);
}

/* music: starts, pauses or resumes the CD music */
void music(const uint8_t *melody, const uint8_t *bass) {
    if (melody) {
        if (music_paused) cd_command(CdlPlay, 0);   /* resumes where it stopped */
        else play_track();
        music_on = 1;
        music_paused = 0;
    } else if (music_on) {
        cd_command(CdlPause, 0);
        music_on = 0;
        music_paused = state == STATE_PAUSE;        /* game over starts it again */
    }
}

/* ---------------- effects ---------------- */
static const uint8_t *fx;
static uint8_t fx_timer;

/* effect: starts a sound effect */
void effect(const uint8_t *stream, uint8_t low_priority) {
    if (low_priority && fx) return;
    fx = stream;
    fx_timer = 1;
}

/* effect_tick: advances the current effect by one frame */
static void effect_tick(void) {
    uint8_t note;
    if (!fx || --fx_timer) return;
    if (*fx == 0xFF) { SpuSetKey(0, 1); fx = 0; return; }
    note = fx[0];
    fx_timer = fx[1];
    fx += 2;
    if (note) {
        SPU_CH_FREQ(0) = spu_pitches[note];
        SpuSetKey(1, 1);
    } else SpuSetKey(0, 1);
}

/* audio_init: sets up the sound chip and CD audio */
static void audio_init(void) {
    /* one looping ADPCM block with a square wave, 28 samples per period */
    static const uint32_t square[4] = { 0x77770702, 0x77777777, 0x99999977, 0x99999999 };
    uint8_t mode = CdlModeDA | CdlModeAP;
    SpuInit();
    SpuSetTransferMode(SPU_TRANSFER_BY_DMA);
    SpuSetTransferStartAddr(SQUARE_ADDR);
    SpuWrite(square, sizeof(square));
    SpuIsTransferCompleted(SPU_TRANSFER_WAIT);
    SPU_CH_VOL_L(0) = SPU_CH_VOL_R(0) = 0x0c00;
    SPU_CH_ADDR(0) = getSPUAddr(SQUARE_ADDR);
    SPU_CH_LOOP_ADDR(0) = getSPUAddr(SQUARE_ADDR);
    SPU_CH_ADSR1(0) = 0x00ff;
    SPU_CH_ADSR2(0) = 0x0000;
    SPU_CH_FREQ(0) = 0;                     /* silent until the first effect */
    SpuSetKey(0, 1);

    CdInit();
    SpuSetCommonMasterVolume(0x3fff, 0x3fff);
    SpuSetCommonCDVolume(0x5000, 0x5000);
    SPU_CTRL |= 0x0001;                     /* mix CD audio */
    CdAutoPauseCallback(track_end);         /* loop the track */
    cd_command(CdlSetmode, &mode);
    cd_command(CdlDemute, 0);
}

/* ---------------- screen and pad ---------------- */
/* put: changes one screen tile */
void put(uint8_t row, uint8_t col, uint8_t tile) { screen[row][col] = tile; }

/* hal_colors: stores the palette and uploads it to video memory */
void hal_colors(uint8_t first, const uint16_t *colors, uint8_t n) {
    RECT r;
    uint8_t i;
    for (i = 0; i < n; i++) clut[first + i] = colors[i];
    for (i = 0; i < 2; i++)                 /* colour 0 is the background */
        setRGB0(&buf[i].draw, (clut[0] & 31) << 3, (clut[0] >> 5 & 31) << 3, (clut[0] >> 10 & 31) << 3);
    {
        static uint16_t upload[16] __attribute__((aligned(4)));
        for (i = 0; i < 16; i++) upload[i] = i ? clut[i] : 0;    /* 0 = transparent */
        setRECT(&r, TEX_X, CLUT_Y, 16, 1);
        LoadImage(&r, (const uint32_t *)upload);
        DrawSync(0);
    }
}

/* hal_init: sets up video, tiles, sound and controller */
void hal_init(const uint8_t *tiles, uint16_t count) {
    static uint32_t sheet[256 * 8];         /* 32 tiles per row in a 256 pixel wide page */
    uint8_t *bytes = (uint8_t *)sheet;
    RECT r;
    int i, y, x;
    ResetGraph(0);
    SetVideoMode(MODE_NTSC);
    for (i = 0; i < 2; i++) {
        SetDefDrawEnv(&buf[i].draw, 0, i * 240, 320, 240);
        SetDefDispEnv(&buf[i].disp, 0, (i ^ 1) * 240, 320, 240);
        buf[i].draw.isbg = 1;
    }
    for (i = 0; i < count; i++)
        for (y = 0; y < 8; y++)
            for (x = 0; x < 4; x++)
                bytes[((i / 32) * 8 + y) * 128 + (i % 32) * 4 + x] = tiles[i * 32 + y * 4 + x];
    setRECT(&r, TEX_X, 0, 64, ((count + 31) / 32) * 8);
    LoadImage(&r, sheet);
    DrawSync(0);
    audio_init();
    InitPAD(padbuf[0], 34, padbuf[1], 34);
    padbuf[0][0] = padbuf[1][0] = 0xff;
    StartPAD();
    ChangeClearPAD(0);
    SetDispMask(1);
}

/* read_pad: converts controller buttons to the game's flags */
static uint8_t read_pad(void) {
    const PADTYPE *p = (const PADTYPE *)padbuf[0];
    uint16_t k;
    uint8_t b = 0;
    if (p->stat != 0) return 0;
    k = ~p->btn;
    if (k & K_UP) b |= PAD_UP;
    if (k & K_DOWN) b |= PAD_DOWN;
    if (k & K_LEFT) b |= PAD_LEFT;
    if (k & K_RIGHT) b |= PAD_RIGHT;
    if (k & K_CW) b |= PAD_A;
    if (k & K_CCW) b |= PAD_B;
    if (k & K_HOLD) b |= PAD_SELECT;
    if (k & K_START) b |= PAD_START;
    return b;
}

/* hal_frame: draws the screen, loops music, updates effects and input */
void hal_frame(void) {
    Buffer *b = &buf[cur];
    SPRT_8 *s = b->sprite;
    uint8_t row, col, t, now;
    ClearOTagR(b->ot, 1);
    for (row = 0; row < SCREEN_H; row++)
        for (col = 0; col < SCREEN_W; col++) {
            if (!(t = screen[row][col])) continue;
            setSprt8(s);
            setXY0(s, col * 8, TOP_Y + row * 8);
            setUV0(s, (t % 32) * 8, (t / 32) * 8);
            setClut(s, TEX_X, CLUT_Y);
            setRGB0(s, 128, 128, 128);
            addPrim(b->ot, s);
            s++;
        }
    setDrawTPage(&b->page, 0, 0, getTPage(0, 0, TEX_X, 0));
    addPrim(b->ot, &b->page);               /* added last, so drawn first */

    DrawSync(0);
    VSync(0);
    PutDispEnv(&b->disp);
    DrawOTagEnv(b->ot, &b->draw);
    cur ^= 1;

    if (music_on && track_ended) play_track();
    effect_tick();
    now = read_pad();
    pressed = now & ~pad;
    pad = now;
}
