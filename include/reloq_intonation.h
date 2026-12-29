#ifndef RELOQ_INTONATION_H
#define RELOQ_INTONATION_H
#include "reloq_voice_controls.h"

/* Controls for the sound of one voice, independent of the language's
 * choice of accents and its scheduling of syllables and pauses. */
struct reloq_intonation {
    int minimum_hz, maximum_hz, range_percent;
};

static inline struct reloq_intonation reloq_default_intonation(void)
{
    const struct reloq_intonation settings={0,0,100};
    return settings;
}

/* Frequencies in the synthesis frame use tenths of a Hz. Do not start
 * voicing on an empty track. A conflicting upper bound takes priority. */
static inline float reloq_intonation_target(struct reloq_intonation settings,
                                          float pitch,double baseline)
{
    if(pitch<=0)return pitch;
    if(settings.range_percent!=100) {
        double target=baseline+(pitch-baseline)*settings.range_percent/100.0;
        if(target<10)target=10;
        if(target>10*RELOQ_PITCH_HZ_MAX)target=10*RELOQ_PITCH_HZ_MAX;
        pitch=(float)target;
    }
    if(settings.minimum_hz && pitch<10*settings.minimum_hz)
        pitch=(float)(10*settings.minimum_hz);
    if(settings.maximum_hz && pitch>10*settings.maximum_hz)
        pitch=(float)(10*settings.maximum_hz);
    return pitch;
}
#endif
