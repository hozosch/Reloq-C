#ifndef RELOQ61_PITCH_DECLINATION_H
#define RELOQ61_PITCH_DECLINATION_H

#include <stdint.h>

/* Scoped to the synthesis thread so independent engines and nested speech
 * requests cannot leak the user's choice into one another. */
int reloq61_pitch_smoothing_enabled(void);

/* Limit cumulative falling declination in the same place as OpenEVV's
 * calcIntoni table limit. The tighter 100/10000 exponent keeps the residual
 * fall near one percent, while negative (rising) contours remain native. */
static inline int32_t reloq61_pitch_limit_exp(int32_t exponent)
{
    return reloq61_pitch_smoothing_enabled() && exponent > 100 ? 100 : exponent;
}

/* Keep OpenEVV's exponential declination mechanism, with the German
 * cumulative fall capped at about four percent: exp(-0.0408) = 0.96002.
 * Local accents and rising contours still use the native language rules. */
static inline int32_t reloq61_german_pitch_limit_exp(int32_t exponent)
{
    return reloq61_pitch_smoothing_enabled() && exponent > 408 ? 408 : exponent;
}

/* Both English voices still have a small audible fall with the common
 * limit. Suppress only their positive cumulative exponent, leaving local
 * accents, phrase endings and rising contours to the language rules. */
static inline int32_t reloq61_english_pitch_limit_exp(int32_t exponent)
{
    return reloq61_pitch_smoothing_enabled() && exponent > 0 ? 0 : exponent;
}

#endif
