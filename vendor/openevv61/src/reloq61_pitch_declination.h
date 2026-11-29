#ifndef RELOQ61_PITCH_DECLINATION_H
#define RELOQ61_PITCH_DECLINATION_H

#include <stdint.h>

/* Limit cumulative falling declination in the same place as OpenEVV's
 * calcIntoni table limit. The tighter 100/10000 exponent keeps the residual
 * fall near one percent, while negative (rising) contours remain native. */
static inline int32_t reloq61_pitch_limit_exp(int32_t exponent)
{
    return exponent > 100 ? 100 : exponent;
}

#endif
