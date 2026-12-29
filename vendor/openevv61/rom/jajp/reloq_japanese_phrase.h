/* Japanese phrase attachment and prosodic boundary preferences. */
#ifndef RELOQ_JAPANESE_PHRASE_H
#define RELOQ_JAPANESE_PHRASE_H

#include <stdint.h>

/* The low six bits identify a grammatical attachment class in the
 * function index. The path search only needs to know which heads the
 * ending can take. The high two bits of the input describe dictionary
 * use, independent of the outgoing dependency. */
enum { JP_PRIMARY = 0x80, JP_SECONDARY = 0x40, JP_NOMINAL = 0x20 };

static inline uint8_t jp_attachment_targets(unsigned attachment)
{
    switch (attachment & 63) {
    case 2: case 6: case 13: case 20: case 21: case 25: case 32: case 44:
        return JP_PRIMARY;
    case 23: /* adverbial ni */
        return JP_SECONDARY;
    case 4: case 7: case 11: case 15: case 16: case 37: case 41: case 43:
        return JP_NOMINAL;
    case 28: /* kara as a starting point */
        return JP_PRIMARY | JP_NOMINAL;
    case 8: case 9: case 10: case 14: case 18: case 22: case 24:
    case 27: case 29: case 31: case 35: case 40: case 46:
        return JP_PRIMARY | JP_SECONDARY;
    case 19: case 33: case 34: case 36: /* no and alternative constructions */
        return JP_PRIMARY | JP_SECONDARY | JP_NOMINAL;
    default:
        return 0;
    }
}

/* Build only the features consumed by ip_PhraseParsing and link_detail.
 * Topic markers can require agreement with the next phrase. A case
 * marker selects one of three effects on the pitch transition: subject,
 * object/direction (also permits a fallback link), or other oblique. */
static inline void jp_outgoing_link(uint8_t *link, unsigned attachment,
                                    unsigned category, unsigned compound)
{
    unsigned role = attachment & 63;
    unsigned heads = jp_attachment_targets(role);
    if (category == 82 || category == 83) heads |= JP_PRIMARY | JP_SECONDARY | JP_NOMINAL;
    if ((category == 86 || category == 87) && (compound & 1))
        heads &= JP_PRIMARY | JP_SECONDARY;
    link[0] = (uint8_t)heads;
    link[1] = link[2] = link[3] = 0;
    if (role == 8) link[2] = 0x10; /* clause connective */
    if (role == 17) link[2] = 1; /* independent of any non-final head */
    if (role == 21 || role == 24 || role == 29) {
        link[2] = 1;
        link[1] = role == 29 ? 0x34 : 0x55;
        if (category == 85) link[1] &= 0x0c;
    }
    switch (role) {
    case 18: case 35: link[3] = 0x80; break; /* ga, mo ga */
    case 20: case 25: case 46: link[3] = 8; break; /* o, e, compound */
    case 19: case 22: case 26: case 27: case 28: case 34:
        link[3] = 1;
        break;
    }
}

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
