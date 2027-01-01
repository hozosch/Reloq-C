#ifndef RELOQ_CJK_CHARACTERS_H
#define RELOQ_CJK_CHARACTERS_H

#include <stdint.h>
#include <stddef.h>

struct han_mapping { uint16_t source, target; };
#include "reloq_cjk_characters.inc"

static uint32_t han_lookup(const struct han_mapping *rows, size_t count, uint32_t cp)
{
    size_t lo = 0, hi = count;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (rows[mid].source < cp)
            lo = mid + 1;
        else
            hi = mid;
    }
    return lo < count && rows[lo].source == cp ? rows[lo].target : cp;
}

static uint32_t chinese_form(uint32_t cp)
{
    return han_lookup(chinese_variants, sizeof chinese_variants / sizeof *chinese_variants, cp);
}

static uint32_t korean_form(uint32_t cp)
{
    return han_lookup(korean_hanja, sizeof korean_hanja / sizeof *korean_hanja, cp);
}

/* Compatibility jamo are spoken by name. Preserve the existing empty
 * language marker for the filler and archaic letters after modern i. */
static const char *korean_jamo_name(uint32_t cp)
{
    if (cp >= 0x3131 && cp <= 0x314e) return korean_consonants[cp - 0x3131];
    if (cp >= 0x314f && cp <= 0x3163) return korean_vowels[cp - 0x314f];
    return "";
}
#endif
