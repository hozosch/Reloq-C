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

/* ASCII fullwidth forms use Unicode's Halfwidth and Fullwidth Forms block.
 * These aliases keep the input analyzer's accepted Windows-932 symbol
 * choices (including the equivalent quote encodings), not a language model. */
uint16_t reloq_jp_widen_ascii(uint8_t byte)
{
    if (byte < 0x21 || byte > 0x7f) return 0;
    switch (byte) {
    case '"':  return 0xfa57; /* CP932 fullwidth double quote */
    case 0x27: /* apostrophe */
    case 0x60: return 0xfa56; /* CP932 fullwidth apostrophe */
    case '-':  return reloq_jp_unicode_to_sjis(0xff0d, 0);
    case 0x5c: return reloq_jp_unicode_to_sjis(0xffe5, 0); /* yen */
    case '~':  return reloq_jp_unicode_to_sjis(0xffe3, 0); /* macron */
    case 0x7f: return reloq_jp_unicode_to_sjis(0x3000, 0);
    default:   return reloq_jp_unicode_to_sjis((uint16_t)(byte + 0xfee0), 0);
    }
}

/* Unicode compatibility mapping for U+FF61..U+FF9F. The kana rows are
 * arranged by their Unicode scalar values, not by the former SJIS table.
 * Standalone marks use spacing forms so the existing SJIS pipeline can
 * represent them. See Unicode Standard Annex #15, compatibility forms. */
static uint16_t halfwidth_scalar(uint16_t c)
{
    switch (c) {
    case 0xff61: return 0x3002;
    case 0xff62: return 0x300c;
    case 0xff63: return 0x300d;
    case 0xff64: return 0x3001;
    case 0xff65: return 0x30fb;
    case 0xff66: return 0x30f2;
    case 0xff6f: return 0x30c3;
    case 0xff70: return 0x30fc;
    case 0xff9c: return 0x30ef;
    case 0xff9d: return 0x30f3;
    case 0xff9e: return 0x309b;
    case 0xff9f: return 0x309c;
    default: break;
    }
    if (c >= 0xff67 && c <= 0xff6b) return (uint16_t)(0x30a1 + 2*(c - 0xff67));
    if (c >= 0xff6c && c <= 0xff6e) return (uint16_t)(0x30e3 + 2*(c - 0xff6c));
    if (c >= 0xff71 && c <= 0xff75) return (uint16_t)(0x30a2 + 2*(c - 0xff71));
    if (c >= 0xff76 && c <= 0xff7a) return (uint16_t)(0x30ab + 2*(c - 0xff76));
    if (c >= 0xff7b && c <= 0xff7f) return (uint16_t)(0x30b5 + 2*(c - 0xff7b));
    if (c >= 0xff80 && c <= 0xff84) return (uint16_t)(0x30bf + 2*(c - 0xff80) + (c >= 0xff82));
    if (c >= 0xff85 && c <= 0xff89) return (uint16_t)(0x30ca + c - 0xff85);
    if (c >= 0xff8a && c <= 0xff8e) return (uint16_t)(0x30cf + 3*(c - 0xff8a));
    if (c >= 0xff8f && c <= 0xff93) return (uint16_t)(0x30de + c - 0xff8f);
    if (c >= 0xff94 && c <= 0xff96) return (uint16_t)(0x30e4 + 2*(c - 0xff94));
    if (c >= 0xff97 && c <= 0xff9b) return (uint16_t)(0x30e9 + c - 0xff97);
    return 0;
}

uint16_t reloq_jp_widen_halfwidth(uint8_t byte, uint8_t mark)
{
    uint16_t c = reloq_jp_sjis_kana_to_unicode(byte);
    uint16_t full = halfwidth_scalar(c);
    if (!full) return 0;
    /* Only combinations representable by the accepted JIS X 0208 route
     * are joined; voiced wa/wo are not part of that repertoire. */
    if (mark == 0xde) {
        if (c == 0xff73) full = 0x30f4; /* u with dakuten */
        else if ((c >= 0xff76 && c <= 0xff84) ||
                 (c >= 0xff8a && c <= 0xff8e)) ++full;
    } else if (mark == 0xdf && c >= 0xff8a && c <= 0xff8e) {
        full += 2;
    }
    return reloq_jp_unicode_to_sjis(full, 0);
}
