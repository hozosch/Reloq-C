/* ReLoq Japanese mora encoder. The interface to the existing planner is a
 * consonant row and a three-bit vowel position in Japanese a-i-u-e-o order.
 * Use the kana syllabary directly, including small vowels, rather than a
 * serialized reading dictionary. */
#ifndef RELOQ_JAPANESE_MORA_H
#define RELOQ_JAPANESE_MORA_H
#include <stdint.h>
#include "reloq_japanese_encoding.h"

enum jp_onset {
    JP_K = 0, JP_KY, JP_S, JP_SH, JP_T, JP_CH, JP_TS, JP_P, JP_PY,
    JP_H, JP_HY, JP_F, JP_N, JP_NY, JP_M, JP_MY, JP_R, JP_RY,
    JP_Y, JP_W, JP_G, JP_GY, JP_Z, JP_J, JP_D, JP_B, JP_BY,
    JP_TY, JP_FY, JP_DY, JP_LONG, JP_VOWEL = 31
};
enum { JP_A, JP_I, JP_U, JP_E, JP_O };
static inline uint8_t jp_mora(enum jp_onset row, unsigned vowel)
{
    return (uint8_t)(row * 8 + vowel);
}

static inline uint8_t jp_length(unsigned vowel)
{
    return jp_mora(JP_LONG, vowel < 5 ? vowel : JP_A);
}

/* Both scripts use the katakana row index in the analyzer. Shift-JIS
 * reserves trail 0x7f. Convert through the project's JIS decoder. */
static inline uint16_t jp_kana_letter(unsigned index)
{
    return index <= 86 ? reloq_jp_sjis_pair_to_unicode(0x83, (uint8_t)(0x40 + index)) : 0;
}

static inline uint8_t jp_plain_mora(unsigned index)
{
    unsigned k = jp_kana_letter(index);
    if (k < u'ァ') return 0xfd;
    if (k <= u'オ') return jp_mora(JP_VOWEL, (k - u'ァ') / 2);
    if (k <= u'ゴ') return jp_mora((k-u'カ')%2 ? JP_G : JP_K, (k-u'カ')/2);
    if (k <= u'ゾ') {
        if (k == u'シ') return jp_mora(JP_SH, JP_I);
        if (k == u'ジ') return jp_mora(JP_J, JP_I);
        return jp_mora((k-u'サ')%2 ? JP_Z : JP_S, (k-u'サ')/2);
    }
    if (k <= u'ド') {
        switch (k) {
        case u'チ': return jp_mora(JP_CH, JP_I);
        case u'ヂ': return jp_mora(JP_J, JP_I);
        case u'ッ': return 0xfd;
        case u'ツ': return jp_mora(JP_TS, JP_U);
        case u'ヅ': return jp_mora(JP_Z, JP_U);
        }
        unsigned pos = k - u'タ' - (k > u'ッ');
        return jp_mora(pos%2 ? JP_D : JP_T, pos/2);
    }
    if (k <= u'ノ') return jp_mora(JP_N, k-u'ナ');
    if (k <= u'ポ') {
        static const enum jp_onset row[] = {JP_H, JP_B, JP_P};
        if (k == u'フ') return jp_mora(JP_F, JP_U);
        return jp_mora(row[(k-u'ハ')%3], (k-u'ハ')/3);
    }
    if (k <= u'モ') return jp_mora(JP_M, k-u'マ');
    if (k <= u'ヨ') return jp_mora(JP_Y, (k-u'ャ') & ~1u);
    if (k <= u'ロ') return jp_mora(JP_R, k-u'ラ');
    switch (k) {
    case u'ヮ': case u'ワ': return jp_mora(JP_W, JP_A);
    case u'ヰ': return jp_mora(JP_VOWEL, JP_I);
    case u'ヱ': return jp_mora(JP_VOWEL, JP_E);
    case u'ヲ': return jp_mora(JP_VOWEL, JP_O);
    case u'ン': return 0xfe;
    case u'ヴ': return jp_mora(JP_B, JP_U);
    case u'ヵ': return jp_mora(JP_K, JP_A);
    case u'ヶ': return jp_mora(JP_G, JP_A);
    default: return 0xfd;
    }
}

static inline int16_t jp_join_mora(unsigned base, int small, int after_u)
{
    if (small >= 10) small -= 10;
    if (small < 0 || small > 7) return -1;
    unsigned vowel = small < 5 ? (unsigned)small : (unsigned)(small-5)*2;
    int glide = small >= 5;
    enum jp_onset row;
    unsigned k = jp_kana_letter(base);
    switch (k) {
    case u'キ': row = JP_KY; break;
    case u'ギ': row = JP_GY; break;
    case u'ニ': row = JP_NY; break;
    case u'ヒ': row = JP_HY; break;
    case u'ビ': row = JP_BY; break;
    case u'ピ': row = JP_PY; break;
    case u'ミ': row = JP_MY; break;
    case u'リ': row = JP_RY; break;
    case u'シ': row = JP_SH; break;
    case u'チ': row = JP_CH; break;
    case u'ジ': case u'ヂ': row = JP_J; break;
    case u'ツ': return !glide && vowel != JP_U && vowel != JP_I ? jp_mora(JP_TS, vowel) : -1;
    case u'テ': case u'デ':
        if (small == 6) return jp_mora(k == u'テ' ? JP_TY : JP_DY, JP_U);
        if (small != JP_I) return -1;
        return jp_mora(k == u'テ' ? JP_T : JP_D, JP_I);
    case u'ト': case u'ド':
        if (small != JP_U) return -1;
        return jp_mora(k == u'ト' ? JP_T : JP_D, JP_U);
    case u'フ':
        if (small == 6) return jp_mora(JP_FY, JP_U);
        return !glide && vowel != JP_U ? jp_mora(JP_F, vowel) : -1;
    case u'ヴ': return !glide && vowel != JP_U ? jp_mora(JP_B, vowel) : -1;
    case u'ウ': return after_u && !glide ? jp_mora(JP_VOWEL, vowel) : -1;
    default: return -1;
    }
    if (!glide && !(small == JP_E && (row == JP_SH || row == JP_J || row == JP_CH)))
        return -1;
    return jp_mora(row, vowel);
}
/* Interface for the existing analyzer. Small katakana start at ten,
 * and the length mark is shared by both scripts. */
static inline int16_t jp_small_kana(unsigned cp)
{
    if (cp == u'ー') return 8;
    int kata = cp >= u'ァ';
    if (!kata) cp += u'ァ' - u'ぁ';
    int offset = kata ? 10 : 0;
    if (cp == u'ッ') return kata ? 18 : 9;
    if (cp >= u'ァ' && cp <= u'ォ' && (cp-u'ァ')%2 == 0)
        return offset + (int)(cp-u'ァ')/2;
    if (cp >= u'ャ' && cp <= u'ョ' && (cp-u'ャ')%2 == 0)
        return offset + 5 + (int)(cp-u'ャ')/2;
    return -1;
}

/* The shared Katakana encoder accepts an optional HISS pitch mark
 * after a complete mora. Unmarked words have a flat default accent. */
static inline int jp_loan_katakana(const uint16_t *p, uint8_t *out, int capacity,
                                    int16_t *accent)
{
    int n = 0;
    *accent = 0;
    while (*p) {
        unsigned cp = *p++;
        if (cp == 0x2019) {
            if (!n || *accent) return 0;
            *accent = (int16_t)n;
            continue;
        }
        if (n == capacity) return 0;
        if (cp == u'ー') {
            if (!n || out[n-1] % 8 > 4) return 0;
            uint8_t previous = out[n-1];
            out[n++] = jp_length(previous % 8);
            continue;
        }
        if (cp < u'ァ' || cp > u'ヶ') return 0;
        unsigned base = cp - u'ァ' + (cp >= u'ム');
        if (jp_kana_letter(base) != cp) return 0;
        int small = jp_small_kana(*p);
        int joined = small >= 10 && small <= 17 ? jp_join_mora(base, small, 0) : -1;
        if (joined >= 0) ++p;
        out[n++] = joined < 0 ? jp_plain_mora(base) : (uint8_t)joined;
    }
    return n;
}

/* Conventional Japanese letter names for explicit spelling and the
 * one-character fallback. Reuse the same encoder as ordinary kana. */
static inline unsigned jp_spell_letter(unsigned letter, uint8_t out[4])
{
    static const uint16_t names[26][5] = {
        u"エー", u"ビー", u"シー", u"ディー", u"イー", u"エフ",
        u"ジー", u"エイチ", u"アイ", u"ジェー", u"ケー", u"エル",
        u"エム", u"エヌ", u"オー", u"ピー", u"キュー", u"アール",
        u"エス", u"ティー", u"ユー", u"ブイ", u"ダブリュ", u"エックス",
        u"ワイ", u"ゼット"
    };
    if (letter >= 26) return 0;
    const uint16_t *p = names[letter];
    unsigned n = 0;
    while (*p) {
        unsigned cp = *p++;
        if (cp == u'ー' && n) {
            uint8_t prev = out[n-1];
            out[n++] = jp_length(prev % 8);
        } else {
            unsigned index = cp - u'ァ' + (cp >= u'ム');
            int small = jp_small_kana(*p);
            int joined = small >= 10 && small <= 17 ? jp_join_mora(index, small, 0) : -1;
            if (joined >= 0) ++p;
            out[n++] = joined < 0 ? jp_plain_mora(index) : (uint8_t)joined;
        }
    }
    return n;
}
#endif
