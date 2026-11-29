#include "hal.h"

static const uint8_t *next[3], *start[3];
static uint8_t timer[3], age[3], sounding[3];

/* voice: starts a note stream on a channel (0 = silence) */
static void voice(uint8_t ch, const uint8_t *stream) {
    next[ch] = start[ch] = stream;
    timer[ch] = 1;
    sounding[ch] = 0;
    if (!stream) snd_off(ch);
}

/* music: starts the looping melody and bass */
void music(const uint8_t *melody, const uint8_t *bass) {
    voice(0, melody);
    voice(1, bass);
}

/* effect: plays a sound effect; low priority ones do not interrupt another effect */
void effect(const uint8_t *stream, uint8_t low_priority) {
    if (low_priority && next[2]) return;
    voice(2, stream);
}

/* sound_tick: advances every channel by one frame */
void sound_tick(void) {
    uint8_t ch, note;
    for (ch = 0; ch < 3; ch++) {
        if (!next[ch]) continue;
        if (--timer[ch] == 0) {
            if (*next[ch] == 0xFF) {
                if (ch == 2) { next[ch] = 0; snd_off(ch); continue; }
                next[ch] = start[ch];
            }
            note = next[ch][0];
            timer[ch] = next[ch][1];
            next[ch] += 2;
            age[ch] = 0;
            sounding[ch] = note;
            if (note) snd_note(ch, note); else snd_off(ch);
        } else if (sounding[ch]) {
            if (age[ch] < 40) age[ch]++;
            snd_hold(ch, age[ch]);
        }
    }
}
