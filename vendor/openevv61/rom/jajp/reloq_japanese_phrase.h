/* Japanese phrase attachment and prosodic boundary preferences. */
#ifndef RELOQ_JAPANESE_PHRASE_H
#define RELOQ_JAPANESE_PHRASE_H

#include <stdint.h>

/* Function words are identified by their grammatical category (1..112).
 * Share the predicate between compound scoring and the final phrase. */
static inline int jp_links_modifier(unsigned category)
{
    if ((category >= 8 && category <= 12) ||
        (category >= 33 && category <= 38) ||
        (category >= 58 && category <= 60) ||
        (category >= 63 && category <= 66)) return 1;
    switch (category) {
    case 1: case 4: case 14: case 17: case 31: case 44:
    case 50: case 51: case 53: case 69: case 70: case 72:
    case 94: case 106: case 109:
        return 1;
    default:
        return 0;
    }
}

/* Select one of four pairs of attachment bits inside a compound. */
static inline uint8_t jp_compound_link(unsigned category)
{
    if ((category >= 26 && category <= 30) ||
        (category >= 35 && category <= 37) ||
        (category >= 39 && category <= 42) ||
        (category >= 45 && category <= 47)) return 0xc0;
    switch (category) {
    case 56: case 58: case 59: case 61: case 64: case 67: case 101:
        return 0xc0;
    case 31: case 43: case 49: case 57: case 60: case 62: case 63:
    case 65: case 66: case 68: case 97:
        return 0x30;
    case 48: case 52: case 73: case 74: case 82:
        return 0x0c;
    case 32: case 33: case 34: case 44: case 50: case 95:
        return 0x03;
    default:
        return 0;
    }
}

/* State occupies five bits. A group boundary outweighs a weak join,
 * with state 23 reserved for a suppressed break. */
static inline int jp_break_preference(unsigned state)
{
    switch (state & 31) {
    case 23: return 0;
    case 0: case 1: case 15: return 1;
    case 8: return 2;
    case 2: case 9: case 10: return 3;
    case 3: case 5: case 6: case 7: return 5;
    case 4: case 13: case 14: return 7;
    case 11: case 12: return 8;
    default: return 10;
    }
}

static inline int jp_break_weight(unsigned state, unsigned kind, int previous)
{
    if (kind <= 3) {
        int scale = !kind ? 3 : (kind == 2 ? 6 : 5);
        int score = scale * jp_break_preference(state);
        return score ? score : 1;
    }
    switch (kind) {
    case 4: return 60;
    case 10: return 70;
    case 11: return 90;
    default: return previous ? previous : 1;
    }
}

#endif
