/* ReLoq Japanese: generate ordinary morae from regular Latin syllables.
 * This is the bounded CV and nasal experiment from the Issue 81 branch,
 * adapted to the planner's native interface. No dictionary data are used.
 * This function is called only for rule candidates. Dictionary entries,
 * spelling mode, phrase boundaries and source positions stay with the caller. */
#ifndef RELOQ_JAPANESE_LATIN_H
#define RELOQ_JAPANESE_LATIN_H
#include "reloq_japanese_mora.h"

static inline int jp_cv_vowel(unsigned c)
{
    switch (c) {
    case 'a': return JP_A;
    case 'i': return JP_I;
    case 'o': return JP_O;
    case 'u': return JP_U;
    default: return -1;
    }
}

/* Allow a nasal coda in words of two or three syllables, and up to four
 * syllables without a coda. The caller supplies space for eight morae.
 * A zero return discards any partial output and requests general analysis. */
static inline int jp_latin_morae(const uint8_t *word, int len, uint8_t *out, int16_t *accent)
{
    uint8_t lower[10] = {0};
    if (len < 4 || len > 9) return 0;
    for (int i = 0; i < len; ++i) {
        unsigned c = word[i];
        if (c >= 'A' && c <= 'Z') {
            if (i && len <= 4) return 0;  /* possible acronym */
            c += 'a' - 'A';
        }
        if (c < 'a' || c > 'z') return 0;
        lower[i] = (uint8_t)c;
    }
    if (lower[0] == 'n' && lower[1] == 'o') return 0;

    int units = 0, n = 0, stress = 1;
    int has_u = 0, extended = 0, has_s = 0, nasal = 0;
    for (int i = 0; i < len;) {
        if (++units > 4 || i + 1 >= len) return 0;
        unsigned onset = lower[i++];
        int v = jp_cv_vowel(lower[i++]);
        if (v < 0) return 0;
        /* English or can lengthen the preceding vowel. In -anu- the
         * following u can trigger a palatal consonant instead. */
        if (v == JP_O && lower[i] == 'r') return 0;
        if (v == JP_U) {
            has_u = 1;
            if (onset == 'n' && i >= 3 && lower[i-3] == 'a') return 0;
            if (lower[i] == 'b' || lower[i] == 'n') return 0;
            if (lower[i] == 'p') v = JP_A;
        }
        enum jp_onset row;
        switch (onset) {
        case 'b': row = JP_B; break;
        case 'k': row = JP_K; break;
        case 'm': row = JP_M; break;
        case 'n': row = JP_N; break;
        case 'p': row = JP_P; break;
        case 'r': row = JP_R; break;
        case 's': row = v == JP_I ? JP_SH : JP_S; has_s = 1; break;
        case 'd': row = JP_D; extended = 1; break;
        case 't': row = JP_T; extended = 1; break;
        case 'z': row = JP_Z; extended = 1; break;
        default: return 0;
        }
        if (has_u && (extended || has_s)) return 0;
        if (v == JP_I && (row == JP_T || row == JP_D || row == JP_Z)) return 0;
        /* n begins the next syllable before a vowel. Keep doubled n and
         * ambiguous nasal spellings on the general path. */
        int coda = lower[i] == 'n' && jp_cv_vowel(lower[i+1]) < 0;
        if (coda) {
            if (lower[i+1] == 'n') return 0;
            nasal = 1;
            ++i;
        }
        if (nasal && (units > 3 || has_s || has_u)) return 0;
        if (coda && v == JP_I && lower[i] == 'd') {
            stress = n + 1;  /* the expanded vowel is the strong syllable */
            out[n++] = jp_mora(row, JP_A);
            out[n++] = jp_mora(JP_VOWEL, JP_I);
        } else {
            out[n++] = jp_mora(row, v);
        }
        if (coda) out[n++] = 0xfe; /* moraic nasal */
    }
    if (units < 2) return 0;
    *accent = (int16_t)stress;
    return n;
}
#endif
