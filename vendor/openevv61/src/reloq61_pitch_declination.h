#ifndef RELOQ61_PITCH_DECLINATION_H
#define RELOQ61_PITCH_DECLINATION_H

#include <stdint.h>

/* OpenEVV's integer calcIntoni limits its exponential table index to 127,
 * whose factor is 15399/16384. The equivalent limit for 6.1's exp(-x) is
 * -ln(15399/16384), rounded to the native ten-thousandths. Preserve the
 * native calculation up to that limit, including rising contours. */
static inline int32_t reloq61_pitch_limit_exp(int32_t exponent)
{
    return exponent > 620 ? 620 : exponent;
}

#endif
