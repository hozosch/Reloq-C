#ifndef RELOQ61_PITCH_DECLINATION_H
#define RELOQ61_PITCH_DECLINATION_H

#include <stdint.h>

/* Scoped to the synthesis thread, so nested and simultaneous ECI handles
 * cannot change one another's intonation. */
int reloq61_pitch_smoothing_enabled(void);
int reloq61_pitch_declination_percent(void);

/* The ECI control is the maximum fractional fall of the phrase baseline.
 * fixed_exp uses exp(exponent / 10000), and the native contour divides by
 * the result. Precomputed -10000*log(1-percent/100), rounded to the closest
 * integer, avoids per-frame floating point work and keeps 4% exactly at the
 * 408 exponent used by the accepted German 2.2.1 tuning. 100 means unlimited. */
static inline int32_t reloq61_percent_pitch_limit_exp(int32_t exponent)
{
    static const int32_t caps[100] = {
    0, 101, 202, 305, 408, 513, 619, 726, 834, 943,
    1054, 1165, 1278, 1393, 1508, 1625, 1744, 1863, 1985, 2107,
    2231, 2357, 2485, 2614, 2744, 2877, 3011, 3147, 3285, 3425,
    3567, 3711, 3857, 4005, 4155, 4308, 4463, 4620, 4780, 4943,
    5108, 5276, 5447, 5621, 5798, 5978, 6162, 6349, 6539, 6733,
    6931, 7133, 7340, 7550, 7765, 7985, 8210, 8440, 8675, 8916,
    9163, 9416, 9676, 9943, 10217, 10498, 10788, 11087, 11394, 11712,
    12040, 12379, 12730, 13093, 13471, 13863, 14271, 14697, 15141, 15606,
    16094, 16607, 17148, 17720, 18326, 18971, 19661, 20402, 21203, 22073,
    23026, 24079, 25257, 26593, 28134, 29957, 32189, 35066, 39120, 46052,
    };
    int percent=reloq61_pitch_declination_percent();
    if(percent>=0 && percent<100 && exponent>caps[percent])return caps[percent];
    return exponent;
}

/* Preserve the legacy 2.2.1 boolean for older ECI hosts. A newly set
 * percentage disables that switch, so it always has one unambiguous meaning. */
static inline int32_t reloq61_pitch_limit_exp(int32_t exponent)
{
    exponent=reloq61_percent_pitch_limit_exp(exponent);
    return reloq61_pitch_smoothing_enabled() && exponent>100 ? 100 : exponent;
}
static inline int32_t reloq61_german_pitch_limit_exp(int32_t exponent)
{
    exponent=reloq61_percent_pitch_limit_exp(exponent);
    return reloq61_pitch_smoothing_enabled() && exponent>408 ? 408 : exponent;
}
static inline int32_t reloq61_english_pitch_limit_exp(int32_t exponent)
{
    exponent=reloq61_percent_pitch_limit_exp(exponent);
    return reloq61_pitch_smoothing_enabled() && exponent>0 ? 0 : exponent;
}
#endif
