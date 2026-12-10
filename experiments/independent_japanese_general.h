/* General English-to-Japanese phonotactics for the independent experiment. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_GENERAL_H
#define RELOQ_INDEPENDENT_JAPANESE_GENERAL_H
#include <stddef.h>

enum {
    RJP_GENERAL_SCHWA_FROM_SPELLING=1u,
    RJP_GENERAL_FIRST_ACCENT=2u,
    RJP_GENERAL_COMPACT_VOWELS=4u,
    RJP_GENERAL_ANTEPENULTIMATE_ACCENT=8u,
    RJP_GENERAL_ORTHOGRAPHIC_RULES=16u,
    RJP_GENERAL_CLOSED_SYLLABLE_STOPS=32u,
    RJP_GENERAL_POSTVOCALIC_R=64u
};

/* Convert one ARPAbet pronunciation to an internal Japanese phonetic
 * annotation using independently expressed loanword phonotactics. Spelling
 * supplies optional context for unstressed vowels. Returns 1 = produced,
 * 0 = invalid input, -1 = insufficient buffer. Failure leaves output
 * untouched; written is the required length for -1. This experimental
 * approximation does not claim OpenEVV parity or handle phrase boundaries. */
int rjp_arpabet_to_japanese(const char *spelling,size_t spelling_length,
                            const char *arpa,size_t arpa_length,unsigned flags,
                            char *output,size_t capacity,size_t *written);
#endif
