/* ReLoq Japanese: read a stream of romanized sounds as native morae.
 * The upstream English spelling analysis still supplies this stream and
 * the offset carrying stress. The planner consumes one byte per mora. */
#ifndef RELOQ_JAPANESE_ROMAJI_H
#define RELOQ_JAPANESE_ROMAJI_H
#include "reloq_japanese_mora.h"

static inline int jp_roman_vowel(uint8_t letter)
{
    switch (letter) {
    case 'a': return JP_A;
    case 'i': return JP_I;
    case 'u': return JP_U;
    case 'e': return JP_E;
    case 'o': return JP_O;
    default: return -1;
    }
}

static inline int jp_roman_onset(uint8_t c)
{
    switch (c) {
    case 'b': return JP_B;
    case 'd': return JP_D;
    case 'f': return JP_F;
    case 'g': return JP_G;
    case 'h': return JP_H;
    case 'j': return JP_J;
    case 'k': return JP_K;
    case 'm': return JP_M;
    case 'n': case 'N': return JP_N;
    case 'p': return JP_P;
    case 'r': return JP_R;
    case 's': return JP_S;
    case 't': return JP_T;
    case 'w': return JP_W;
    case 'y': return JP_Y;
    case 'z': return JP_Z;
    default: return -1;
    }
}

/* Select a glide before a vowel. The internal alphabet distinguishes
 * si/shi, zi/ji and hu/fu. Some combinations use a plain vowel instead
 * of a palatal consonant, notably in loanwords ending in -ying. */
static inline int jp_roman_glide(int onset, int vowel)
{
    int open = vowel == JP_A || vowel == JP_U || vowel == JP_O;
    switch (onset) {
    case JP_K: return open ? JP_KY : JP_K;
    case JP_G: return open ? JP_GY : JP_G;
    case JP_M: return open ? JP_MY : JP_M;
    case JP_H: return open ? JP_HY : JP_H;
    case JP_R: return open ? JP_RY : JP_R;
    case JP_N: return vowel == JP_A || vowel == JP_U ? JP_NY : JP_N;
    case JP_F: return vowel == JP_U ? JP_FY : JP_F;
    case JP_D: return JP_DY;
    case JP_B: return JP_BY;
    case JP_P: return JP_PY;
    case JP_S: return JP_SH;
    case JP_Z: case JP_J: return JP_J;
    case JP_T: case JP_TS: case JP_CH: return JP_CH;
    default: return -1;
    }
}

/* A consonant without a following vowel closes its own mora. */
static inline uint8_t jp_roman_coda(int row)
{
    switch (row) {
    case JP_N: return 0xfe;
    case JP_T: case JP_D: return jp_mora(row, JP_O);
    case JP_J: case JP_CH: return jp_mora(row, JP_I);
    case JP_H: return jp_mora(JP_H, JP_A);
    case JP_W: return jp_mora(JP_VOWEL, JP_U);
    case JP_Y: return jp_mora(JP_VOWEL, JP_I);
    default: return jp_mora(row, JP_U);
    }
}

/* Consume a single mora. Never read beyond the supplied span. */
static inline int jp_roman_unit(const uint8_t *s, int left, uint8_t previous,
                               uint8_t *target)
{
    int vowel = jp_roman_vowel(s[0]);
    if (vowel >= 0) {
        *target = jp_mora(JP_VOWEL, vowel);
        return 1;
    }
    if (s[0] == '-') {
        *target = jp_mora(JP_LONG, previous % 8);
        return 1;
    }
    if (s[0] == 'Q') {
        *target = 0xfd;
        return 1;
    }
    int row = jp_roman_onset(s[0]);
    int used = 1;
    if (left >= 2 && s[0] == 'c' && s[1] == 'h') {
        row = JP_CH;
        used = 2;
    } else if (left >= 3 && s[0] == 's' && s[1] == 'h' && jp_roman_vowel(s[2]) >= 0) {
        row = JP_SH;
        used = 2;
    } else if (left >= 3 && s[0] == 't' && s[1] == 's' &&
               (jp_roman_vowel(s[2]) >= 0 ||
                (s[2] == 'y' && left >= 4 && jp_roman_vowel(s[3]) >= 0))) {
        row = JP_TS;
        used = 2;
    }
    if (row < 0) return 0;
    if (used+1 < left && s[used] == 'y' && s[0] != 'N') {
        vowel = jp_roman_vowel(s[used+1]);
        if (vowel >= 0) {
            int glide = jp_roman_glide(row, vowel);
            if (glide >= 0) {
                *target = jp_mora(glide, vowel);
                return used+2;
            }
        }
    }
    vowel = used < left ? jp_roman_vowel(s[used]) : -1;
    if (vowel < 0) {
        *target = jp_roman_coda(row);
        return used;
    }
    *target = jp_mora(row, vowel);
    return used+1;
}

/* The existing English stage ends its output at '#'. Keep the original
 * length cutoff and map the stressed input byte to its one-based mora. */
static inline int jp_roman_reading(const uint8_t *s, int stress, uint8_t *out,
                                   int16_t *length, int16_t *accent)
{
    int end = 0, count = 0;
    while (end < 27 && s[end] != '#') ++end;
    if (end == 27) return 20;
    int position = 1;
    for (int i = 0; i < end;) {
        int consumed = jp_roman_unit(s+i, end-i, count ? out[count-1] : 0, out+count);
        if (!consumed) return 16;
        ++count;
        if (stress >= i && stress < i+consumed) position = count;
        i += consumed;
    }
    *accent = (int16_t)position;
    *length = (int16_t)count;
    return 0;
}

/* Automatic spelling places stress on the first mora of the final letter.
 * It lengthens W, while the explicit spelling command uses the short form.
 * Account for the previous 26-character limit in romanized sound units so
 * long clusters still fall back to separate letters at the same boundary. */
static inline int jp_roman_spell(const uint8_t *lower, int len, uint8_t *out,
                                int16_t *length, int16_t *accent)
{
    int cost = 0, n = 0, position = 1;
    for (int i = 0; i < len; ++i) {
        uint8_t name[5];
        unsigned count = jp_spell_letter(lower[i] - 'a', name);
        if (!count) return 16;
        if (lower[i] == 'w') name[count++] = jp_length(JP_U);
        position = n + 1;
        for (unsigned j = 0; j < count; ++j) {
            unsigned row = name[j] / 8;
            ++cost; /* vowel, length mark, or doubled consonant */
            if (row < JP_LONG) ++cost;
            if (row == JP_SH || row == JP_CH || row == JP_KY || row == JP_RY)
                ++cost; /* two-letter onset */
            if (cost > 26) return 20;
            out[n++] = name[j];
        }
    }
    *accent = (int16_t)position;
    *length = (int16_t)n;
    return 0;
}
#endif
