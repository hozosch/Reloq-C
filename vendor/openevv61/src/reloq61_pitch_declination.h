#ifndef RELOQ61_PITCH_DECLINATION_H
#define RELOQ61_PITCH_DECLINATION_H

#include <stdint.h>

/* Keep the original first 24 syllable steps.  Thereafter, let the normal
 * decline continue with a gradually decreasing slope, instead of driving
 * a very long utterance down to the synthesizer's minimum pitch.  The result
 * is in the ten-thousandths used by the native pitch rules. */
static inline int32_t reloq61_pitch_declination_position(int32_t position)
{
    int64_t excess;

    if (position <= 24)
        return position * 10000;
    excess = (int64_t)position - 24;
    return (int32_t)(240000 + excess * 320000 / (32 + excess));
}

#endif
