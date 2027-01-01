/* Immutable grammar membership tests. See data/word-groups/README.md. */
#ifndef RELOQ61_WORD_GROUPS_H
#define RELOQ61_WORD_GROUPS_H

#include <stdint.h>
#include <string.h>
#include "reloq_eci.h"
#include "reloq61_word_groups.inc"

/* Zero leaves spelling, calendar, numeral and phrase requests to their
 * own language rules. The two regional grammars can number the same
 * list differently. */
static inline unsigned word_group(int language, int slot)
{
#define GROUP(tag) ((unsigned)slot < sizeof groups_##tag / sizeof(uint16_t) ? groups_##tag[slot] : 0)
    switch (language) {
    case RELOQ_ECI_ENGLISH: return GROUP(enus61);
    case RELOQ_ECI_ENGLISH_BRITAIN: return GROUP(engb61);
    case RELOQ_ECI_GERMAN: return GROUP(dede61);
    case RELOQ_ECI_FINNISH: return GROUP(fifi);
    case RELOQ_ECI_SPANISH_SPAIN:
    case RELOQ_ECI_GREEK:
    case RELOQ_ECI_ARAGONESE:
    case RELOQ_ECI_CATALAN:
        return GROUP(eses61);
    case RELOQ_ECI_SPANISH_MEXICO: return GROUP(esmx61);
    case RELOQ_ECI_FRENCH_FRANCE: return GROUP(frfr61);
    case RELOQ_ECI_FRENCH_CANADA: return GROUP(frca61);
    case RELOQ_ECI_ITALIAN: return GROUP(itit61);
    case RELOQ_ECI_PORTUGUESE_BRAZIL: return GROUP(ptbr);
    case RELOQ_ECI_KOREAN: return GROUP(kokr61);
    default: return 0;
    }
#undef GROUP
}

static inline int word_group_contains(unsigned group, const uint8_t *key)
{
    size_t lo = (size_t)group_starts[group];
    size_t hi = (size_t)group_starts[group + 1];
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        const uint8_t *term = group_text + group_offsets[mid];
        int order = (int)key[0] - (int)term[0];
        if (!order) order = strcmp((const char *)key, (const char *)term);
        if (!order) return 1;
        if (order < 0) hi = mid;
        else lo = mid + 1;
    }
    return 0;
}
#endif
