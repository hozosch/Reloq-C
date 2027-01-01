/* Native word selectors. Source spelling and branch provenance are
 * documented in data/word-actions/README.md. */
#ifndef RELOQ61_WORD_ACTIONS_H
#define RELOQ61_WORD_ACTIONS_H

#include <stdint.h>
#include <string.h>
#include "reloq_eci.h"
#include "reloq61_word_actions.inc"

static inline int word_action_find(const uint8_t *words, const uint16_t *pairs,
                                   const uint16_t *ranges, size_t count,
                                   unsigned slot, const char *key)
{
    if (slot >= count) return 0;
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

/* A grammar can share a family while retaining its own rules for each
 * result. Regional requests never fall back to another dialect. */
static inline int word_action(int language, int slot, const char *key, uint8_t *split)
{
#define FIND(group) word_action_find(group##_action_words, group##_action_pairs, \
    group##_action_ranges, sizeof group##_action_ranges / sizeof(uint16_t) - 1, \
    (unsigned)slot, key)
    int value;
    *split = 0;
    switch (language) {
    case RELOQ_ECI_ENGLISH:
    case RELOQ_ECI_ENGLISH_BRITAIN:
        if (slot < 24) value = FIND(english);
        else value = language == RELOQ_ECI_ENGLISH ? FIND(american) : FIND(british);
        break;
    case RELOQ_ECI_FRENCH_FRANCE:
    case RELOQ_ECI_FRENCH_CANADA:
        if (slot != 7 && slot < 9) value = FIND(french);
        else value = language == RELOQ_ECI_FRENCH_FRANCE ? FIND(france) : FIND(quebec);
        break;
    case RELOQ_ECI_SPANISH_SPAIN:
    case RELOQ_ECI_SPANISH_MEXICO:
    case RELOQ_ECI_ARAGONESE:
    case RELOQ_ECI_CATALAN:
    case RELOQ_ECI_GREEK:
        value = FIND(spanish);
        break;
    case RELOQ_ECI_CHINESE_CHINA:
    case RELOQ_ECI_CHINESE_TAIWAN:
        value = FIND(mandarin);
        break;
    case RELOQ_ECI_GERMAN: value = FIND(german); break;
    case RELOQ_ECI_FINNISH: value = FIND(finnish); break;
    case RELOQ_ECI_ITALIAN: value = FIND(italian); break;
    case RELOQ_ECI_PORTUGUESE_BRAZIL: value = FIND(portuguese); break;
    case RELOQ_ECI_KOREAN: value = FIND(korean); break;
    default: return 0;
    }
#undef FIND
    /* The optional left boundary counts letters, excluding source marks. */
    *split = (uint8_t)(value >> 10);
    return value & 1023;
}
#endif
