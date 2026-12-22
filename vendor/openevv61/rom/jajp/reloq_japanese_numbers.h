/* ReLoq Japanese number morphology. Form compounds from single NAIST
 * stems. Keep planner-specific grouping and accent choices explicit. */
#ifndef RELOQ_JAPANESE_NUMBERS_H
#define RELOQ_JAPANESE_NUMBERS_H

#include "reloq_japanese_mora.h"
#include "reloq_japanese_numerals.h"

struct jp_number_stem {
    uint8_t mora[2], length, accent;
};

enum { JP_SHICHI = JP_IKU + 1, JP_REI };
#include "reloq_japanese_number_stems.inc"

struct jp_number_piece {
    uint8_t mora[4];
    int length, accent;
};

static inline int jp_indefinite(int token)
{
    return token >= JP_SUU && token <= JP_IKU;
}

static inline int jp_small_unit(int digit, int unit)
{
    /* A written one is normally omitted before ten, hundred or thousand.
     * The normalizer retains it in e.g. 一千万 (issenman). */
    if (unit < JP_TEN || unit > JP_THOUSAND) return 0;
    return (digit >= 2 && digit <= 9) || jp_indefinite(digit)
        || (digit == 1 && unit == JP_THOUSAND);
}

static inline struct jp_number_stem jp_counting_stem(int digit, int alternate)
{
    if (alternate && (digit == 4 || digit == 7)) {
        struct jp_number_stem stem = jp_number_stems[JP_SHICHI];
        if (digit == 4) stem.length = 1; /* shi */
        return stem;
    }
    return jp_number_stems[digit];
}

/* Serial numbers are grouped in pairs. A short ni or go fills two
 * morae in a pair, but one mora in an unpaired final position. */
static inline struct jp_number_piece jp_serial_pair(int first, int second)
{
    struct jp_number_piece pair = {0};
    for (int i = 0; i < 2; ++i) {
        struct jp_number_stem s = jp_number_stems[i ? second : first];
        pair.mora[pair.length++] = s.mora[0];
        pair.mora[pair.length++] = s.length == 1 ? jp_length(s.mora[0] % 8) : s.mora[1];
    }
    pair.accent = pair.length - 1;
    return pair;
}

/* Return a digit, a unit on its own, or their compound. A unit of
 * zero means the next token belongs to a different word. */
static inline struct jp_number_piece jp_place_reading(int digit, int unit, int joined)
{
    struct jp_number_stem base = jp_counting_stem(digit, joined && (!unit || unit == JP_TEN));
    struct jp_number_piece word = {{base.mora[0], base.mora[1]}, base.length, base.accent};
    if (!unit) return word;

    struct jp_number_stem tail = jp_number_stems[unit];
    int voice = digit == 3 || digit == JP_NAN;
    if (unit == JP_HUNDRED) {
        if (voice) tail.mora[0] = jp_mora(JP_BY, JP_A); /* sanbyaku, nanbyaku */
        if (digit == 6 || digit == 8) {
            word.mora[word.length - 1] = 0xfd; /* roppyaku, happyaku */
            tail.mora[0] = jp_mora(JP_PY, JP_A);
        }
    } else if (unit == JP_THOUSAND) {
        if (voice) tail.mora[0] = jp_mora(JP_Z, JP_E); /* sanzen, nanzen */
        if (digit == 1 || digit == 8) word.mora[word.length - 1] = 0xfd;
    }
    for (int i = 0; i < tail.length; ++i) word.mora[word.length++] = tail.mora[i];

    /* Regular compounds carry the accent on the unit. Initial-accent
     * stems and the two readings of seven have different phrasing. */
    word.accent = base.length + tail.accent;
    if (jp_indefinite(digit)) word.accent = 1;
    else if (unit != JP_THOUSAND) {
        if (digit == 3 || digit == 4 || digit == 9) word.accent = 1;
        if (digit == 7) word.accent = base.length;
        if (digit == 2 && unit == JP_TEN) word.accent = 1;
    }
    return word;
}

static inline int jp_group_accent(int unit, int ending, int length)
{
    if (jp_indefinite(ending)) return 1;
    if (unit == JP_MAN) return length - 1;
    int early = ending == 3 || ending == 4 || ending == 9 ||
                ending == JP_TEN || ending == JP_THOUSAND ||
                (unit == JP_CHOU && (ending == 1 || ending == 8));
    return length - 2 - early;
}

#endif
