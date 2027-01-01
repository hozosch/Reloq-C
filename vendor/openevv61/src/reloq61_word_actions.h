/* A grammar request selects a word family. The two English adapters use
 * the same selectors but retain their own case bodies and regional roots. */
#ifndef RELOQ61_WORD_ACTIONS_H
#define RELOQ61_WORD_ACTIONS_H

#include <stdint.h>
#include <string.h>
#include "reloq_eci.h"
#include "reloq61_word_actions.inc"

static inline int word_action_find(const uint8_t *words, const uint16_t *pairs,
                                   const uint16_t *ranges, int slot, const char *key)
{
    size_t lo = ranges[slot], hi = ranges[slot + 1];
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        const char *candidate = (const char *)words + pairs[2 * mid];
        int order = strcmp(key, candidate);
        if (!order) return pairs[2 * mid + 1];
        if (order < 0) hi = mid;
        else lo = mid + 1;
    }
    return 0;
}

/* Return zero for a miss. Only an English compound sets the left boundary.
 * It is expressed in characters of the grammar alphabet, excluding markers. */
static inline int word_action(int language, int slot, const char *key, uint8_t *split)
{
    *split = 0;
    if (slot < 0) return 0;
    if (language == RELOQ_ECI_KOREAN) {
        if ((size_t)slot >= sizeof korean_action_ranges / sizeof *korean_action_ranges - 1)
            return 0;
        return word_action_find(korean_action_words, korean_action_pairs,
                                korean_action_ranges, slot, key);
    }
    if (language != RELOQ_ECI_ENGLISH && language != RELOQ_ECI_ENGLISH_BRITAIN)
        return 0;
    if ((size_t)slot >= sizeof english_action_ranges / sizeof *english_action_ranges - 1)
        return 0;
    int value = word_action_find(english_action_words, english_action_pairs,
                                 english_action_ranges, slot, key);
    if (slot != 6 || !value) return value;
    *split = (uint8_t)value;
    return 1;
}
#endif
