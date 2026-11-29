/* One tiny interface for the Mega Drive, Game Boy and Game Gear. */
#ifndef HAL_H
#define HAL_H
#include <stdint.h>

#ifdef PLAT_MD
#define SCREEN_W 40
#define SCREEN_H 28
#else
#define SCREEN_W 20
#define SCREEN_H 18
#endif

#define PAD_UP     0x01
#define PAD_DOWN   0x02
#define PAD_LEFT   0x04
#define PAD_RIGHT  0x08
#define PAD_A      0x10
#define PAD_B      0x20
#define PAD_SELECT 0x40
#define PAD_START  0x80

extern uint8_t pad, pressed;

/* hal_init: sets up video and sound and uploads the tiles */
void hal_init(const uint8_t *tiles, uint16_t count);
void hal_colors(uint8_t first, const uint16_t *colors, uint8_t n);   /* ignored on Game Boy */
void put(uint8_t row, uint8_t col, uint8_t tile);                    /* shown on the next frame */
void hal_frame(void);                           /* waits for vblank, shows, sound, input */

/* sound: streams of (note, frames) ending in 0xFF; note 0 is a rest, 1 = C2 */
void music(const uint8_t *melody, const uint8_t *bass);              /* 0 = silence; loops */
void effect(const uint8_t *stream, uint8_t low_priority);
void sound_tick(void);

/* provided by each platform for the sound player */
void snd_note(uint8_t channel, uint8_t note);
void snd_hold(uint8_t channel, uint8_t age);
void snd_off(uint8_t channel);
#endif
