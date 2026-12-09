/* JIS X 0208 conversion from Unicode-published character data. */
#include <stddef.h>
#include "reloq_japanese_encoding.h"
#include "reloq_jis0208.inc"

enum { TRAILS_PER_LEAD = 188 };

uint16_t reloq_jp_unicode_to_sjis(uint16_t codepoint, int backslash_as_fullwidth)
{
    /* The existing ECI converter distinguishes its two backslash modes. */
    if (codepoint == 0x005c) return backslash_as_fullwidth ? 0x815f : 0x005c;
    if (codepoint < 0x0080) return codepoint;
    if (codepoint == 0x00a5) return 0x005c;
    if (codepoint == 0x203e) return 0x007e;
    /* Preserve the legacy full-width hyphen alias, in addition to U+2212. */
    if (codepoint == 0xff0d) return 0x817c;
    if (codepoint >= 0xff61 && codepoint <= 0xff9f)
        return (uint16_t)(0x00a1 + codepoint - 0xff61);

    size_t left = 0, right = sizeof reloq_jis0208_encode / sizeof *reloq_jis0208_encode;
    while (left < right) {
        size_t mid = left + (right - left) / 2;
        uint16_t key = (uint16_t)(reloq_jis0208_encode[mid] >> 16);
        if (key < codepoint) left = mid + 1;
        else right = mid;
    }
    if (left < sizeof reloq_jis0208_encode / sizeof *reloq_jis0208_encode &&
        (reloq_jis0208_encode[left] >> 16) == codepoint)
        return (uint16_t)reloq_jis0208_encode[left];

    /* The former converter passed otherwise unmapped Latin-1 bytes through. */
    return codepoint <= 0x00ff ? codepoint : 0x0020;
}

uint16_t reloq_jp_sjis_pair_to_unicode(uint8_t lead, uint8_t trail)
{
    size_t row;
    if (lead >= 0x81 && lead <= 0x9f) row = lead - 0x81;
    else if (lead >= 0xe0 && lead <= 0xea) row = 31 + lead - 0xe0;
    else return 0;
    if (trail < 0x40 || trail > 0xfc || trail == 0x7f) return 0;
    /* The old converter emits full-width hyphen for JIS 0x817c. */
    if (lead == 0x81 && trail == 0x7c) return 0xff0d;
    size_t column = trail - 0x40 - (trail > 0x7f);
    return reloq_jis0208_decode[row * TRAILS_PER_LEAD + column];
}

uint16_t reloq_jp_sjis_kana_to_unicode(uint8_t byte)
{
    return byte >= 0xa1 && byte <= 0xdf ? (uint16_t)(0xff61 + byte - 0xa1) : 0;
}
