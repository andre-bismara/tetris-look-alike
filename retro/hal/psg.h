/* SN76489 sound chip (Mega Drive and Game Gear); include after defining PSG_WRITE */
#include "periods.h"
static const uint8_t loudness[3] = { 4, 5, 2 };
void snd_off(uint8_t ch) { PSG_WRITE(0x9F | (ch << 5)); }
void snd_hold(uint8_t ch, uint8_t age) { PSG_WRITE(0x90 | (ch << 5) | (loudness[ch] + (age >> 3))); }
void snd_note(uint8_t ch, uint8_t note) {
    uint16_t p = psg_periods[note];
    PSG_WRITE(0x80 | (ch << 5) | (p & 15));
    PSG_WRITE(p >> 4);
    snd_hold(ch, 0);
}
