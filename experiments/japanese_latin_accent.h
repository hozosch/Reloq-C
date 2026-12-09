#ifndef RELOQ_EXPERIMENT_JAPANESE_LATIN_ACCENT_H
#define RELOQ_EXPERIMENT_JAPANESE_LATIN_ACCENT_H
#include <stddef.h>

/* Rewrite the primary prominence marker of exactly one Japanese ECI phoneme
 * group. Syllables are numbered from zero; SIZE_MAX removes primary emphasis.
 * Returns 1 on success, 0 for invalid input/range, -1 for a short buffer.
 * The input may alias the output. This is a transport experiment, not an
 * accent predictor and not connected to the speech engine. */
int reloq_japanese_latin_accent(const char *input, size_t length,
                                size_t syllable, char *output,
                                size_t capacity, size_t *written);
#endif
