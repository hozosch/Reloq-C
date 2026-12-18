/* Japanese loans from spelling or the compound reader. The caller
 * selects a single path for each admitted spelling. */
#ifndef RELOQ_JAPANESE_LOAN_RULES_H
#define RELOQ_JAPANESE_LOAN_RULES_H
#include <string.h>
#include "reloq_japanese_english.h"

/* The HISS accent mark follows a complete mora. An unmarked reading
 * stays flat. Only validated single-word entries are in this table. */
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

static inline int jp_loan_accent(const uint8_t *morae, int n)
{
    /* Third mora from the end, moving left to a syllable head. */
    int pos = n > 3 ? n - 3 : 0;
    while (pos && (morae[pos] / 8 == JP_LONG ||
                   morae[pos] == 0xfd || morae[pos] == 0xfe))
        --pos;
    return pos + 1;
}

static inline int jp_loan_in(int c, const char *letters)
{
    return c && strchr(letters, c) != NULL;
}

static inline int jp_loan_vowel(int c)
{
    return jp_loan_in(c, "aeiouy");
}

static inline int jp_loan_ends(const char *word, int len, const char *suffix)
{
    int n = (int)strlen(suffix);
    return n <= len && !memcmp(word + len - n, suffix, n);
}

static inline int jp_loan_suffix_in(const char *word, int len, const char *const *suffixes)
{
    for (; *suffixes; ++suffixes)
        if (jp_loan_ends(word, len, *suffixes)) return 1;
    return 0;
}

/* A second accent pattern for established borrowings. Short loans
 * can be unaccented. In longer loans a weak ending shifts the count
 * towards the stem. Reuse the syllable-head check for both lengths.
 * Apply only to candidates selected for this pattern. */
static inline int jp_adapted_accent(const char *word, int len, const uint8_t *m, int n)
{
    static const char *const long_tail[] = {
        "ance", "ence", "ant", "ent", "ist", "ly", "ful", "ous", "able", "ible", "ary", NULL
    };
    static const char *const short_tail[] = {
        "ive", "ion", "ian", "or", "er", "al", "ic", "ia", "y", "ure", NULL
    };
    if (n <= 4) return 0;
    if (n == 5 && (word[len-1] == 'a' || word[len-1] == 'n' ||
                   jp_loan_ends(word, len, "ing") || jp_loan_ends(word, len, "er")))
        return 0;
    if (jp_loan_suffix_in(word, len, long_tail))
        return jp_loan_accent(m, n - (n >= 7 ? 2 : 1));
    if (jp_loan_suffix_in(word, len, short_tail))
        return jp_loan_accent(m, n - 1);
    return 1;
}

/* For a weak final mora, count the accent from the preceding stem.
 * Keep the entire word in the count for loans up to four morae. */
static inline int jp_stem_accent(const uint8_t *morae, int n)
{
    return jp_loan_accent(morae, n >= 5 ? n - 1 : n);
}

/* A loan can acquire a second mora on the stressed syllable or at
 * the end of the word. Apply weight before selecting the Japanese
 * pitch accent. The two choices share one byte in the loan index. */
enum {
    JP_CLOSE_STRESS = 1, JP_CLOSE_FINAL, JP_LENGTHEN_STRESS, JP_LENGTHEN_FINAL,
    JP_CLOSE_FIRST, JP_LENGTHEN_FIRST, JP_SHORTEN,
    JP_WEIGHT_MASK = 15,
    JP_NATIVE_ACCENT = 16, JP_ADAPTED_ACCENT = 32, JP_STEM_ACCENT = 48,
    JP_HEAD_ACCENT = 64, JP_FLAT_ACCENT = 80, JP_PENULT_ACCENT = 96,
    JP_HEAVY_ACCENT = 112, JP_EARLY_ACCENT = 128
};

static inline int jp_loan_dependent(uint8_t mora)
{
    return mora / 8 == JP_LONG || mora == 0xfd || mora == 0xfe;
}

static inline int jp_loan_can_double(uint8_t mora)
{
    switch (mora / 8) {
    case JP_K: case JP_KY: case JP_S: case JP_SH: case JP_T: case JP_CH:
    case JP_TS: case JP_P: case JP_PY: case JP_F: case JP_G: case JP_GY:
    case JP_J: case JP_D: case JP_B: case JP_BY:
        return 1;
    default:
        return 0;
    }
}

static inline int jp_loan_prosody(const char *word, int len, unsigned policy,
                                  uint8_t *m, int16_t *length, int16_t *accent)
{
    int n = *length, a = *accent;
    unsigned weight = policy & JP_WEIGHT_MASK;
    /* Accent alone also applies to long kana. Only inline words can change weight. */
    if (n < 1 || n > (weight ? 9 : 15) || a < 0 || a > n) return 0;
    if (weight == JP_SHORTEN) {
        /* Contract the first long vowel and keep the stress aligned. */
        int pos = 1;
        while (pos < n && m[pos] / 8 != JP_LONG) ++pos;
        if (pos == n) return 0;
        memmove(m+pos, m+pos+1, (size_t)(n-pos-1));
        if (a > pos) --a;
        --n;
    } else if (weight) {
        if (n == 9) return 0;
        /* Accent is one-based. Its value is also the insertion offset
         * immediately after that mora. Never split an existing heavy pair. */
        int pos;
        int close = weight == JP_CLOSE_STRESS || weight == JP_CLOSE_FINAL || weight == JP_CLOSE_FIRST;
        switch (weight) {
        case JP_CLOSE_FIRST:
            for (pos = 1; pos < n; ++pos)
                if (!jp_loan_dependent(m[pos-1]) && jp_loan_can_double(m[pos])) break;
            break;
        case JP_CLOSE_FINAL: pos = n-1; break;
        case JP_LENGTHEN_FIRST: pos = 1; break;
        case JP_LENGTHEN_FINAL: pos = n; break;
        case JP_CLOSE_STRESS: case JP_LENGTHEN_STRESS: pos = a; break;
        default: return 0;
        }
        if (pos < 1 || jp_loan_dependent(m[pos-1]) ||
            (pos < n && jp_loan_dependent(m[pos]))) return 0;
        if (close && (pos == n || !jp_loan_can_double(m[pos]))) return 0;
        memmove(m+pos+1, m+pos, (size_t)(n-pos));
        m[pos] = close ? 0xfd : jp_length(m[pos-1] % 8);
        if (a > pos) ++a;
        ++n;
    }
    switch (policy & ~JP_WEIGHT_MASK) {
    case 0: break;
    case JP_NATIVE_ACCENT: a = jp_loan_accent(m, n); break;
    case JP_ADAPTED_ACCENT: a = jp_adapted_accent(word, len, m, n); break;
    case JP_STEM_ACCENT: a = jp_stem_accent(m, n); break;
    case JP_HEAD_ACCENT: a = 1; break;
    case JP_FLAT_ACCENT: a = 0; break;
    case JP_HEAVY_ACCENT:
        /* Some loans carry the pitch change at the end of the stressed
         * heavy syllable, including a following nasal or closure. */
        if (!a || a >= n || !jp_loan_dependent(m[a])) return 0;
        ++a;
        break;
    case JP_EARLY_ACCENT:
        /* Discount a two-mora ending before counting back in a long loan. */
        if (n < 6) return 0;
        a = jp_loan_accent(m, n-2);
        break;
    case JP_PENULT_ACCENT:
        a = n > 1 ? n-1 : 1;
        while (a > 1 && jp_loan_dependent(m[a-1])) --a;
        break;
    default: return 0;
    }
    *length = (int16_t)n;
    *accent = (int16_t)a;
    return 1;
}

/* Treat weak prefixes separately from unstressed suffixes. The suffix
 * occupies morae but the stem can still carry the original accent. */
static inline int jp_spelling_accent(const char *word, int len, const uint8_t *m,
                                     int n, int initial)
{
    if ((n == 4 && word[len-1] == 'a') || (n == 5 && jp_loan_ends(word, len, "ia")))
        return 0;
    if (n >= 5) {
        if (jp_loan_ends(word, len, "ing") || jp_loan_ends(word, len, "ship") ||
            jp_loan_ends(word, len, "ness")) return initial;
        if (jp_loan_ends(word, len, "tion") && m[n-3] / 8 == JP_LONG) return n-3;
        if (jp_loan_ends(word, len, "ian") || jp_loan_ends(word, len, "ical") ||
            jp_loan_ends(word, len, "ity") || jp_loan_ends(word, len, "ic") ||
            jp_loan_ends(word, len, "ican"))
            return jp_loan_accent(m, n-1);
        if (n == 5 && (word[len-1] == 'y' || jp_loan_ends(word, len, "ent") ||
            jp_loan_ends(word, len, "ant") || jp_loan_ends(word, len, "ist")))
            return initial;
        if (n == 5 && initial > 1 && !jp_loan_ends(word, len, "board") &&
            strncmp(word, "pro", 3)) return initial;
        return jp_loan_accent(m, n);
    }
    if (n == 4 && ((word[0] == 'a' && !jp_loan_vowel(word[1])) ||
                   !strncmp(word, "re", 2) || !strncmp(word, "de", 2) ||
                   !strncmp(word, "co", 2) || jp_loan_ends(word, len, "ect")))
        return jp_loan_accent(m, n);
    return initial;
}

enum { JP_SPELL_LITERAL = 1, JP_SPELL_JOINED = 2, JP_SPELL_FORMATION = 4 };

/* Write romanized sound units, then reuse the native mora encoder.
 * The input is a lowercase ASCII word. Pad lookahead once and bound the
 * output independently of the final nine-mora inline limit. The caller
 * provides 26 bytes, including scratch space for rejected readings. */
static inline int jp_loan_from_letters(const char *word, int len, int mode, uint8_t *out,
                                       int16_t *length, int16_t *accent)
{
    if (len < 2 || len > 17) return 0;
    int literal = mode & JP_SPELL_LITERAL, joined = mode & JP_SPELL_JOINED;
    char spelling[17 + 5] = {0};
    for (int i = 0; i < len; ++i) {
        if (word[i] < 'a' || word[i] > 'z') return 0;
        spelling[i] = word[i];
    }
    /* Restore an inflected stem before treating final e as silent.
     * Carry the base accent through voiced plurals. */
    int plural = !joined && len > 3 && word[len-1] == 's' &&
                 jp_loan_in(word[len-2], "abdglmnorvwy");
    if (plural) spelling[--len] = 0;
    uint8_t sound[27];
    int used = 0, stress = -1, short_vowel = 0;
    for (int i = 0; i < len;) {
        const char *p = spelling + i;
        int left = len - i, c = *p, d = p[1], e = p[2];
        int take = 1, nucleus = 0;
        const char *part = NULL;
        char single[2] = {(char)c, 0};

        if (jp_loan_vowel(c) && !(c == 'y' && jp_loan_vowel(d))) {
            nucleus = 1;
            part = single;
            /* The literal path keeps hiatus and short written vowels.
             * It shares the consonant and common suffix rules, but skips
             * the English silent-e vowel shifts and final stop doubling. */
            /* In the joined reading, resolve r-colored vowels before
             * the ordinary vowel shifts (floor, store, course). */
            if (joined && c == 'o' && (d == 'o' || d == 'u' || d == 'a') && e == 'r') {
                part = "oa"; take = 3;
            } else if (joined && c == 'o' && d == 'r' && (!e || e == 'e')) {
                part = "oa"; take = 2;
            } else if (joined && c == 'i' && d == 'e' && e == 'r' && left == 3) {
                part = "aiya-"; take = 3;
            } else if (literal && c == 'e' && !d) {
                part = "";
            } else if (literal && c == 'y') {
                part = "i";
            } else if (c == 'e' && d == 'a' && e == 'u') {
                part = "yu-"; take = 3;
            } else if (c == 'i' && d == 'e' && e == 'l') {
                part = "i-"; take = 2;
            } else if (literal) {
                if (c == d) {
                    part = c == 'e' || c == 'i' ? "i-" : c == 'a' ? "a-" : "u-";
                    take = 2;
                }
            } else if (c == 'o' && d == 'a') {
                part = "o-"; take = e == 'r' ? 3 : 2;
            } else if (c == 'o' && d == 'u') {
                part = "au"; take = 2;
            } else if (c == 'e' && d == 'y' && e && !jp_loan_vowel(e)) {
                part = "i-"; take = 2;
            } else if (c == 'e' && d == 'a' && e == 'r' && !p[3]) {
                part = "ia-"; take = 3;
            } else if (c == 'i' && d == 'g' && e == 'h') {
                part = "ai"; take = 3;
            } else if (d == 'r' && !jp_loan_vowel(e) && e != 'r') {
                part = c == 'o' && (e || len < 5) ? "o-" : "a-"; take = 2;
            } else if ((c == 'e' && jp_loan_in(d, "ea")) ||
                       (c == 'o' && d == 'o')) {
                part = c == 'e' ? "i-" : "u-"; take = 2;
            } else if (c == 'o' && d == 'w') {
                /* The shared OW pass handles long o after annotation selection. */
                part = "ou"; take = 2;
            } else if (jp_loan_in(c, "ae") && jp_loan_in(d, "iy")) {
                part = "ei"; take = 2;
            } else if (c == 'o' && jp_loan_in(d, "iy")) {
                part = "oi"; take = 2;
            } else if (c == 'a' && (d == 'u' || (d == 'w' && !jp_loan_vowel(e)))) {
                part = "o-"; take = 2;
            } else if (c == 'a' && d == 'l' && jp_loan_in(e, "ldktmsw")) {
                part = "o-";
            } else if (left == 1) {
                if (c == 'y') part = "i-";
                if (c == 'e') part = len == 2 ? "i-" : "";
                if (c == 'o') part = "o-";
            } else if (c == 'i' && left == 3 && d == 'v' && e == 'e') {
                part = "i";
            } else if ((left == 3 && e == 'e' && !jp_loan_vowel(d)) ||
                       (c == 'a' && !strncmp(p, "ation", 5))) {
                if (c == 'a') part = "e-";
                if (c == 'i') part = "ai";
                if (c == 'o') part = "o-";
                if (c == 'u') part = "yu-";
            } else if (c == 'u' && i && jp_loan_in(p[-1], "gcdt") && jp_loan_in(d, "lm")) {
                part = "yu";
            } else if (c == 'u' && !jp_loan_vowel(d)) part = "a";
            else if (c == 'y') part = "i";
        } else if (joined && c == 't' && d == 's') {
            part = jp_loan_vowel(e) ? "ts" : "tsu"; take = 2;
        } else if (joined && c == 'd' && d == 's' && !e) {
            part = "zu"; take = 2;
        } else if (joined && (c == 'n' || c == 'm') && c == d) {
            part = "N"; /* Keep the next onset for the following vowel. */
        } else if (joined && c == 'n' && d == 'g' && !jp_loan_vowel(e)) {
            part = "N"; take = 2;
        } else if (joined && !strncmp(p, "hood", 4)) {
            part = "fuQdo"; take = 4;
        } else if (joined && c == 's' && d == 'w' && jp_loan_vowel(e)) {
            part = "su"; take = 2;
        } else if (joined && c == 't' && d == 'e' && e == 'n' && left == 3) {
            part = "tuN"; take = 3;
        } else if (!strncmp(p, "tch", 3)) {
            part = "Qchi"; take = 3;
        } else if (!strncmp(p, "dge", 3)) {
            part = short_vowel ? "Qji" : "ji"; take = 3;
        } else if (!strncmp(p, "ful", 3)) {
            part = "furu"; take = 3;
        } else if (!strncmp(p, "tion", 4) || !strncmp(p, "sion", 4)) {
            part = c == 't' ? "shoN" : "joN"; take = 4;
        } else if (!strncmp(p, "ture", 4)) {
            part = "cha-"; take = 4;
        } else if (c == 'n' && d == 'g' && !jp_loan_vowel(e)) {
            part = "Ngu"; take = 2;
        } else if (c == 'x') {
            part = jp_loan_vowel(d) && e ? "kus" : short_vowel ? "Qkusu" : "kusu";
        } else if (c == 'l' && d == 'e' && !e && i && !jp_loan_vowel(p[-1])) {
            part = "ru"; take = 2;
        } else {
            /* Doubled plosives after short vowels may carry a closure.
             * Avoid treating a long word's assimilated initial prefix as one. */
            if (c == d || (c == 'c' && d == 'k')) {
                take = 2;
                if (short_vowel && (d == 'k' || (jp_loan_in(c, "pgbt") && (i > 1 || left < 6)))) {
                    if (used == 26) return 0;
                    sound[used++] = 'Q';
                }
            }
            if (d == 'h' && jp_loan_in(c, "cstp")) {
                take = 2;
                part = c == 'c' ? "ch" : c == 's' ? "sh" : c == 'p' ? "f" : "s";
            } else if (c == 'c' && d == 'k') part = "k";
            else if (c == 'c') {
                part = jp_loan_in(p[take], "eiy") ? (d == 'c' ? "kus" : "s") : "k";
            } else if (c == 'g' && jp_loan_in(p[take], "eiy")) part = "j";
            else if (c == 'l') part = "r";
            else if (c == 'v') part = "b";
            else if (c == 'q') { part = "ku"; if (d == 'u') take = 2; }
            else part = single;
            int next = p[take];
            if (jp_loan_vowel(next) && !(next == 'e' && left == take+1 && len > 2)) {
                if (next == 'i' && !strcmp(part, "s")) part = "sh";
                if (next == 'i' && c == 'z') part = "j";
                if (c == 'w' && jp_loan_in(next, literal ? "ieo" : "ie")) part = "u";
                if (!literal && next == 'a' && c == 'c' && i == 0 &&
                    p[take+1] && !jp_loan_vowel(p[take+1])) part = "ky";
            } else {
                int closes = (take == 1 && jp_loan_in(c, "ktpgdbc")) ||
                             (d == 'h' && jp_loan_in(c, "cs"));
                if (!literal && short_vowel && !next && closes) {
                    if (used == 26) return 0;
                    sound[used++] = 'Q';
                }
                if (c == 'n' || (c == 'm' && jp_loan_in(next, "bpf"))) part = "N";
                else if (!strcmp(part, "sh")) part = "shu";
                else if (!strcmp(part, "ch")) part = "chi";
                else if (part[1] == 0) {
                    char consonant = *part;
                    if (used == 26) return 0;
                    sound[used++] = (uint8_t)consonant;
                    part = jp_loan_in(consonant, "td") ? "o" : consonant == 'j' ? "i" : "u";
                }
            }
        }
        if (nucleus && stress < 0 && *part) stress = used;
        size_t width = strlen(part);
        if (width > (size_t)(26-used)) return 0;
        memcpy(sound+used, part, width);
        used += (int)width;
        short_vowel = nucleus && width == 1;
        i += take;
    }
    if (stress < 0) return 0;
    sound[used] = '#';
    if (jp_roman_reading(sound, stress, out, length, accent) || *length < 1 || *length > 9)
        return 0;
    int n = *length;
    *accent = (int16_t)jp_spelling_accent(spelling, len, out, n, *accent);
    if (plural) {
        if (n == 9) return 0;
        out[(*length)++] = jp_mora(JP_Z, JP_U);
    }
    return 1;
}

/* The boundary belongs to the loan, never to the input tokenizer. Treat
 * each component as a complete spelling. Use a separate scratch buffer
 * for the right side, since each reader may write up to 26 bytes. */
static inline int jp_loan_spelling(const char *word, int len, int split, int mode,
                                   uint8_t *out, int16_t *length, int16_t *accent)
{
    /* The compound reader consumes a complete folded word. It never
     * re-enters the dictionary or the automatic letter spelling path. */
    if (mode & JP_SPELL_FORMATION) {
        if (mode != JP_SPELL_FORMATION || split || len < 2 || len > 13) return 0;
        return !jp_english_word((const uint8_t *)word, len, out, length, accent)
            && *length >= 1 && *length <= 9;
    }
    if (!split) return jp_loan_from_letters(word, len, mode, out, length, accent);
    if (split < 3 || split > len - 3) return 0;
    uint8_t right[26];
    int16_t left_n, right_n, left_accent, right_accent;
    if (!jp_loan_from_letters(word, split, mode, out, &left_n, &left_accent) ||
        !jp_loan_from_letters(word + split, len - split, mode, right, &right_n, &right_accent) ||
        left_n + right_n > 9) return 0;
    memcpy(out + left_n, right, (size_t)right_n);
    *length = (int16_t)(left_n + right_n);
    *accent = (int16_t)(left_n + (right_accent ? right_accent : 1));
    return 1;
}
#endif
