/* English words in Japanese text. Productive spellings share a small
 * phonological reader. The remaining inherited exceptions are listed in
 * legacy_english_context.inc and remain subject to the provider NOTICE. */
#ifndef RELOQ_JAPANESE_ENGLISH_H
#define RELOQ_JAPANESE_ENGLISH_H
#include <string.h>
#include "reloq_japanese_romaji.h"

enum { JP_WORD_LIMIT = 26 };

struct jp_context {
    char key[9], sounds[9], resume[3];
    int8_t weight, previous;
};
#include "legacy_english_context.inc"

struct jp_sounds {
    uint8_t text[JP_WORD_LIMIT + 1];
    int size, stress, last, priority;
};

static inline int jp_among(char letter, const char *set)
{
    return letter && strchr(set, letter) != NULL;
}

static inline int jp_checked(char c)
{
    return jp_among(c, "bcdfgjklmnpstvz#");
}

static inline int jp_vowel(char c)
{
    return jp_roman_vowel((uint8_t)c) >= 0;
}

/* Within one contribution the first vowel carries stress unless marked.
 * Weak ties favor the first syllable. Strong suffixes may reassign stress
 * to a preceding syllable. An overlong stream requests spelling fallback. */
static inline void jp_emit(struct jp_sounds *s, const char *unit, int weight)
{
    int vowel = -1;
    while (*unit) {
        char c = *unit++;
        if (c == '*') {
            vowel = s->size - 1;
            continue;
        }
        if (s->size == JP_WORD_LIMIT) {
            s->size++;
            return;
        }
        if (s->size > JP_WORD_LIMIT) return;
        if (vowel < 0 && jp_vowel(c)) vowel = s->size;
        s->text[s->size++] = (uint8_t)c;
    }
    int priority = weight < 0 ? -weight : weight;
    if (priority > s->priority || priority == 9) {
        s->priority = priority;
        s->stress = weight < 0 ? s->last : vowel;
    }
    if (priority && vowel >= 0) s->last = vowel;
}

static inline int jp_part(struct jp_sounds *s, int consumed, const char *sound, int weight)
{
    jp_emit(s, sound, weight);
    return consumed;
}

/* Dispatch only the relevant initial. The retained contexts are grouped
 * by initial, in their original precedence order within the group. */
static inline int jp_context_start(const struct jp_context *list, int count, char initial)
{
    int start = 0, end = count;
    while (start < end) {
        int mid = (start + end) / 2;
        if (list[mid].key[0] < initial) start = mid + 1;
        else end = mid;
    }
    return start;
}

/* All remaining lookahead belongs to the literal spelling or tests
 * the following consonant. Leave the unmatched tail for the next syllable. */
static inline int jp_exception(struct jp_sounds *s, const char *p,
                               const struct jp_context *list, int count)
{
    int start = *p == '%' ? 0 : jp_context_start(list, count, p[0]);
    for (int i = start; i < count && list[i].key[0] == p[0]; ++i) {
        const struct jp_context *item = list + i;
        if (item->key[1] != p[1]) continue;
        int n = 2;
        while (item->key[n] && item->key[n] == p[n]) ++n;
        if (item->key[n]) {
            if (item->key[n] != '@' || !jp_checked(p[n])) continue;
        } else if (item->resume[0]) {
            n -= item->resume[1] ? 2 : 1;
        }
        return jp_part(s, n, item->sounds, item->previous ? -item->weight : item->weight);
    }
    return 0;
}

static inline const char *jp_closed_sound(char c)
{
    switch (c) {
    case 'b': case 'v': return "bu";
    case 'c': case 'k': case 'q': return "ku";
    case 'd': return "do";
    case 'f': case 'h': return "fu";
    case 'g': return "gu";
    case 'j': return "ji";
    case 'l': case 'r': return "ru";
    case 'm': return "mu";
    case 'n': return "N";
    case 'p': return "pu";
    case 's': return "su";
    case 't': return "to";
    case 'w': return "u";
    case 'x': return "kusu";
    case 'y': return "i";
    case 'z': return "zu";
    default: return "";
    }
}

static inline const char *jp_long_spelling(char c)
{
    switch (c) {
    case 'a': return "e-";
    case 'i': return "ai";
    case 'e': return "i-";
    case 'u': return "yu-";
    default: return "o-";
    }
}

#include "reloq_japanese_patterns.h"

/* Long spellings survive inflection. Emit just the vowel and leave the
 * consonant for the next syllable, except in syllabic -le. */
static inline int jp_long_nucleus(struct jp_sounds *s, const char *p, int n)
{
    if (!jp_vowel(*p) || n < 3 || n > 5) return 0;
    char c = p[1];
    if (n == 4 && p[2] == 'l' && p[3] == 'e' && *p != 'e' &&
        jp_among(c, "dfgkpst") && !(*p == 'i' && c == 'p')) {
        jp_emit(s, jp_long_spelling(*p), 7);
        jp_emit(s, jp_closed_sound(c), 0);
        return jp_part(s, n, "ru", 0);
    }
    if (!jp_among(c, "bcdfgjklmnpstvz")) return 0;
    int inflected = (p[2] == 'e' && (n == 3 || (n == 4 && jp_among(p[3], "ds"))))
                    || (n == 5 && !memcmp(p+2, "ing", 3));
    int agent = *p != 'e' && ((n == 4 && (!memcmp(p+2, "er", 2) ||
                                         !memcmp(p+2, "or", 2))) ||
                              (n == 5 && !memcmp(p+2, "ers", 3)));
    return inflected || agent ? jp_part(s, 1, jp_long_spelling(*p), 7) : 0;
}

static inline int jp_past(struct jp_sounds *s, const char *p, int n)
{
    int stem = n - 2;
    if (!stem) return jp_part(s, n, "do", -3);
    char c = *p;
    const char *base = NULL;
    if (stem == 1) {
        if (jp_among(c, "hry")) {
            if (c == 'y') return jp_part(s, n, "ido", 2);
            return jp_part(s, n, c == 'r' ? "reQdo" : "heQdo", 2);
        }
        if (!jp_among(c, "cdfgklmnpstvx")) return 0;
        if (c == 'c') base = "su";
        else if (c == 's') base = "zu";
        else base = jp_closed_sound(c);
    } else if (stem == 2) {
        if (c == 'c' && p[1] == 'k') base = "ku";
        else if (c == 'c' && p[1] == 'h') base = "chi";
        else if (c == 's' && p[1] == 'h') base = "shu";
        else if (c == 's' && p[1] == 's') base = "Qsu";
        else if (p[1] != c || !jp_among(c, "dt")) return 0;
    } else if (stem == 3 && !memcmp(p, "tch", 3)) base = "Qchi";
    else return 0;
    if (!base || (stem == 1 && jp_among(c, "dt")))
        return jp_part(s, n, c == 'd' ? "deQdo" : stem == 2 ? "QteQdo" : "teQdo", -3);
    /* Preserve the established -med reading with a final /to/. */
    int use_to = jp_among(c, "cfkmpx") || stem > 1;
    char past[9];
    strcpy(past, base);
    strcat(past, use_to ? "to" : "do");
    return jp_part(s, n, past, -3);
}

/* Unstressed final s preserves the preceding vowel. In -ess a doubled
 * s represents one sound, even when the stem ends in a written or. */
static inline int jp_weak_end(struct jp_sounds *s, const char *p, int n)
{
    if (p[n-1] == 's') {
        int length = n;
        if (n == 5 && jp_begins(p, "or")) {
            p += 2;
            length -= 2;
        }
        if (length == 3 && jp_begins(p, "ess")) {
            jp_emit(s, length == n ? "e" : "ore", length == n ? 1 : 2);
            return jp_part(s, n, jp_closed_sound('s'), 0);
        }
        if (n == 2 && jp_among(*p, "is")) {
            if (*p == 'i') jp_emit(s, "i", 1);
            return jp_part(s, n, jp_closed_sound('s'), 0);
        }
    }
    if (n == 2 && *p == 'u' && p[1] == 'm') {
        jp_emit(s, "a", 1);
        return jp_part(s, n, jp_closed_sound('m'), 0);
    }
    /* Final liquid with a support vowel after t, or palatalized t
     * before u. Weak final r lengthens the vowel in all three forms. */
    if (*p == 't' && ((n == 3 && jp_begins(p+1, "re")) ||
                      (n == 4 && (jp_begins(p+1, "ler") || jp_begins(p+1, "ure"))))) {
        if (p[1] == 'l') jp_emit(s, jp_closed_sound('t'), 1);
        jp_emit(s, p[1] == 'l' ? "r" : p[1] == 'u' ? "ch" : "t", 0);
        return jp_part(s, n, "a-", p[1] == 'l' ? 0 : 1);
    }
    /* Hiatus before a nasal, with an optional final stop. */
    if (*p == 'i' && ((n == 3 && jp_begins(p+1, "an")) ||
                      (n == 4 && jp_begins(p+1, "ent")))) {
        jp_emit(s, p[1] == 'a' ? "ia" : "ie", p[1] == 'a' ? 2 : 1);
        jp_emit(s, jp_closed_sound('n'), 0);
        if (n == 4) jp_emit(s, jp_closed_sound('t'), 0);
        return n;
    }
    /* -ity and -ogy end with a lengthened i and stress the preceding
     * nucleus. The soft g supplies the affricate. */
    if (n == 3 && p[2] == 'y' && ((*p == 'i' && p[1] == 't') || (*p == 'o' && p[1] == 'g'))) {
        char base[] = {*p, p[1] == 'g' ? 'j' : 't', 0};
        jp_emit(s, base, -9);
        return jp_part(s, n, "i-", 0);
    }
    /* Final affricates and short checked vowels take a closure before
     * the consonant. A bare -dge has no vowel to bear stress. */
    if (n == 3 && jp_begins(p, "dge")) {
        jp_emit(s, "Q", 0);
        return jp_part(s, n, jp_closed_sound('j'), 0);
    }
    if ((n == 4 && (jp_begins(p, "iage") || jp_begins(p, "ette"))) ||
        (n == 3 && jp_begins(p, "ish"))) {
        char vowel[] = {*p, 'Q', 0};
        jp_emit(s, vowel, n == 3 ? -5 : *p == 'e' ? 3 : 1);
        return jp_part(s, n, n == 3 ? "shu" : jp_closed_sound(*p == 'e' ? 't' : 'j'), 0);
    }
    return 0;
}

static inline int jp_word_end(struct jp_sounds *s, const char *p, int n)
{
    int used = jp_long_nucleus(s, p, n);
    if (used) return used;
    if (n == 2 && p[1] == 'e' && !jp_vowel(*p)) {
        char c = *p == 'c' ? 's' : *p == 's' ? 'z' : *p == 'g' ? 'j' : *p;
        return jp_part(s, n, jp_closed_sound(c), 0);
    }
    if (n >= 2 && n <= 5 && p[n-2] == 'e' && p[n-1] == 'd') {
        used = jp_past(s, p, n);
        if (used) return used;
    }
    if (n == 3 && p[1] == 'e' && p[2] == 'n' && jp_among(*p, "dklptvz")) {
        char nasal[] = {*p == 'l' ? 'r' : *p == 'v' ? 'b' : *p, 'u', 'n', 0};
        return jp_part(s, n, nasal, 1);
    }
    if (n == 4 && *p == 'g' && (jp_begins(p+1, "ine") || jp_begins(p+1, "eon"))) {
        jp_emit(s, "j", 0);
        return jp_part(s, n, p[1] == 'i' ? "iN" : "on", 2);
    }
    /* Weak final R after a, e or o has the same nucleus. Inflection
     * preserves it in -ered and -ored. */
    if (n == 3 && jp_begins(p, "eer")) return jp_part(s, n, "ia", 3);
    if ((n == 2 && p[1] == 'r' && jp_among(p[0], "aeo")) ||
        (n == 3 && jp_begins(p, "our")))
        return jp_part(s, n, "a-", 1);
    if (n == 4 && jp_among(*p, "eo") && !memcmp(p+1, "red", 3)) {
        jp_emit(s, "a-", 1);
        return jp_part(s, n, jp_closed_sound('d'), 0);
    }
    if (n == 3 && !memcmp(p, "ing", 3)) {
        jp_emit(s, "iN", -3);
        return jp_part(s, n, jp_closed_sound('g'), 0);
    }
    /* -ic is the shortest derivational ending. */
    if (n >= 3 || *p == 'i') {
        used = jp_derived_end(s, p, n);
        if (used) return used;
    }
    used = jp_weak_end(s, p, n);
    if (used) return used;
    used = jp_exception(s, p, jp_end_exceptions,
                        sizeof jp_end_exceptions / sizeof *jp_end_exceptions);
    if (used) return used;
    if (n == 3 && *p == 'o' && p[1] == 'i' && jp_among(p[2], "dt"))
        return jp_part(s, n, p[2] == 't' ? "oito" : "oido", 2);
    if (n == 2 && jp_vowel(*p) &&
        (jp_among(p[1], "tpx") || (p[1] == 'd' && jp_among(*p, "aio")))) {
        char short_vowel[] = {*p, 'Q', 0};
        jp_emit(s, short_vowel, 2);
        return jp_part(s, n, jp_closed_sound(p[1]), 0);
    }
    if (p[n-1] != 's') return 0;
    if (n == 2) {
        if (*p == 'd') return jp_part(s, n, "zu", 0);
        if (*p == 't') return jp_part(s, n, "tsu", 0);
        if (jp_among(*p, "ckp")) {
            jp_emit(s, jp_closed_sound(*p), 0);
            return jp_part(s, n, "su", 0);
        }
    }
    if (n == 3) {
        if (!memcmp(p, "ie", 2)) return jp_part(s, n, "i-zu", 1);
        if (!memcmp(p, "ck", 2)) return jp_part(s, n, "Qkusu", 0);
        if (!memcmp(p, "tt", 2)) return jp_part(s, n, "Qtsu", 0);
        if (!memcmp(p, "ve", 2)) return jp_part(s, n, "buzu", 0);
    }
    return 0;
}

static inline int jp_nucleus(struct jp_sounds *s, const char *p)
{
    char v = *p;
    if (p[1] == 'h' && v != 'i' && jp_checked(p[2])) {
        char held[] = {v, '-', 0};
        return jp_part(s, 2, held, 5);
    }
    if (p[1] == 'r') {
        int letters = p[2] == 'r' ? 3 : 2;
        if (jp_among(p[letters], "aeiouy")) {
            char linked[] = {v, 'r', 0};
            return jp_part(s, letters, linked, 2);
        }
        return jp_part(s, 2, v == 'o' ? "o-" : "a-", 5);
    }
    /* Read adjacent vowels as a pair when they form one nucleus. In
     * hiatus the next vowel still starts a fresh, stressable syllable. */
    char next = p[1];
    if (v == 'i' && jp_vowel(next)) {
        if (jp_among(next, "ie")) return jp_part(s, 2, "i-", 3);
        return jp_part(s, 1, "i", 3);
    }
    if (v == 'u' && jp_among(next, "aou")) return jp_part(s, 1, "u", 3);
    if (jp_among(v, "eo") && jp_among(next, "ae"))
        return jp_part(s, 2, jp_long_spelling(v), 5);
    if ((v == 'e' && jp_among(next, "uw")) || (v == 'u' && next == 'e'))
        return jp_part(s, 2, jp_long_spelling('u'), 5);
    if ((v == 'o' && next == 'o') || (v == 'u' && next == 'i'))
        return jp_part(s, 2, "u-", 5);
    if (v == 'a' && p[2] == 'e') {
        if (next == 'g') return jp_part(s, 1, jp_long_spelling(v), 3);
        if (next == 'y') return jp_part(s, 3, "ei", 2);
    }
    if (v == 'a' && jp_among(next, "ioyu")) {
        if (next == 'u') return jp_part(s, 2, "o-", 5);
        if (next == 'o') return jp_part(s, 2, "eio", 5);
        return jp_part(s, 2, "ei", next == 'i' ? 7 : 2);
    }
    if (next == 'y' && jp_among(v, "ie")) {
        if (v == 'i') return jp_part(s, 2, "i-", 5);
        if (jp_checked(p[2])) return jp_part(s, 3, "i-", 2);
    }
    if (next == 'w' && v == 'i') return jp_part(s, 2, "a-", 5);
    if (jp_among(v, "eo") && jp_vowel(next)) {
        /* ei and ou lower their first vowel. eo and oi retain it. */
        int lower = (v == 'e' && next == 'i') || (v == 'o' && next == 'u');
        char pair[] = {lower ? 'a' : v, next, 0};
        return jp_part(s, 2, pair, 3);
    }
    char unit[] = {v, 0};
    if (p[1] == 's' && p[2] == 'h' && jp_checked(p[3])) {
        jp_emit(s, unit, 2);
        return jp_part(s, 3, "Qshu", 0);
    }
    return jp_part(s, 1, unit, 2);
}

/* Open syllables keep their vowel available to the nucleus reader.
 * In closed syllables supply the Japanese support vowel immediately. */
static inline int jp_single(struct jp_sounds *s, const char *p)
{
    char c = p[0], v = p[1];
    if (c == 'y' && !jp_vowel(v)) return jp_part(s, 1, "ai", 7);
    if (!jp_vowel(v) && v != 'y') return jp_part(s, 1, jp_closed_sound(c), 0);
    int front = jp_among(v, "eiy");
    if (c == 'c') c = front ? 's' : 'k';
    else if (c == 'g' && front) c = 'j';
    else if (c == 'v') c = 'b';
    else if (c == 'l') c = 'r';
    else if (c == 'q') return jp_part(s, 1, "ku", 0);
    else if (c == 'x') return jp_part(s, 1, "kus", 0);
    else if (c == 'w' && !jp_among(v, "ay"))
        return jp_part(s, v == 'u' ? 2 : 1, "u", 0);
    if (c == 's' && v == 'i') return jp_part(s, 1, "sh", 0);
    char sound[] = {c, 0};
    return jp_part(s, 1, sound, 0);
}

static inline int jp_cluster(struct jp_sounds *s, const char *p)
{
    char c = p[0], d = p[1], v = p[2];
    int open = jp_vowel(v), glide = open || v == 'y';
    if ((c == 'c' || c == 'x') && d == 'c' && glide)
        return jp_part(s, 2, "kus", 0);
    if (c == 'x' && d == 'h' && open) return jp_part(s, 2, "kus", 0);
    /* GH outside vowel groups is silent. The established reader
     * neutralizes both DH and KH to a voiced dental. */
    if (d == 'h' && jp_among(c, "dgk"))
        return jp_part(s, 2, c == 'g' ? "" : "d", 0);
    if (c == 'm') {
        if (d == 'p') return jp_part(s, 1, "N", 0);
        if (d == 'm' || d == 'b') {
            if (jp_checked(v)) return jp_part(s, 2, "mu", 0);
            char nasal[] = {'N', d, 0};
            return jp_part(s, 2, nasal, 0);
        }
    }
    if (c == d) {
        if (jp_among(c, "rs")) {
            if (c == 's' && v == 'h') jp_emit(s, "Q", 0);
            return 1;
        }
        if (jp_among(c, "bdgkfplntz")) {
            if (jp_among(c, "kpt")) jp_emit(s, "Q", 0);
            char onset[] = {c == 'l' ? 'r' : c == 'z' ? 'j' : c, 0};
            return jp_part(s, 2, onset, 0);
        }
        if (c == 'c') return jp_part(s, 2, "ku", 0);
    }
    if (glide) {
        if (c == 'k' && d == 'n') return jp_part(s, 2, "n", 0);
        if ((c == 'w' && d == 'r') || (c == 'r' && d == 'h'))
            return jp_part(s, 2, c == 'r' && v == 'u' ? "ry" : "r", 0);
    }
    if (c == 'n' && d == 'g' && open) return jp_part(s, 2, "Ng", 0);
    if (c == 'g' && d == 'u' && v == 'i') {
        jp_emit(s, "g", 0);
        return jp_part(s, 3, jp_long_spelling(v), 5);
    }
    if (c == 'g' && d == 'u' && open && v != 'u') return jp_part(s, 2, "g", 0);
    if (c == 'w' && d == 'h' && glide) {
        if (v == 'o' || v == 'u') return jp_part(s, 3, "fu-", 0);
        return jp_part(s, 2, v == 'i' ? "fuw" : "how", 0);
    }
    if (c == 't' && (d == 's' || d == 'w')) {
        if (d == 's' && (!open || v == 'u'))
            return jp_part(s, v == 'u' ? 3 : 2, "tsu", 0);
        if (open) return jp_part(s, 1, "to", 0);
    }
    if (c == 'd' && d == 'j') return jp_part(s, 2, "j", 0);
    if (c == 'd' && d == 'g') {
        if (v == 'y' && p[3] == '#') return jp_part(s, 3, "ji-", 0);
        if (v == 'e') return jp_part(s, 3, "ji", 0);
        return jp_part(s, 2, open ? "j" : "ji", 0);
    }
    if (c == 't' && d == 'h') {
        if (v == 'y' && p[3] == '#') return jp_part(s, 3, "si-", 1);
        if (!open) return jp_part(s, 2, "su", 0);
        return jp_part(s, 2, v == 'e' ? "z" : v == 'i' ? "sh" : "s", 0);
    }
    if ((d == 'h' && jp_among(c, "cps")) || (c == 'c' && d == 'k') ||
        (c == 't' && d == 'c' && v == 'h')) {
        int n = c == 't' ? 3 : 2;
        v = p[n];
        if (c == 't' || d == 'k') jp_emit(s, "Q", 0);
        const char *head = d == 'k' ? "k" : c == 'p' ? "f" : c == 's' ? "sh" : "ch";
        jp_emit(s, head, 0);
        if (jp_vowel(v)) return n;
        if (v == 'y') {
            int final = p[n+1] == '#';
            if (!final && c == 's') return jp_part(s, n+1, "ai", 7);
            int weak = c != 'p' && d != 'k' && !(c == 't' && final);
            return jp_part(s, n+1, final ? "i-" : "i", weak);
        }
        return jp_part(s, n, (c == 'c' && d == 'h') || c == 't' ? "i" : "u", 0);
    }
    int qu = c == 'q' ? 1 : c == 'c' && d == 'q' ? 2 : 0;
    if (qu && p[qu] == 'u' && jp_vowel(p[qu+1])) {
        if (p[qu+1] == 'i') return jp_part(s, qu+1, qu == 1 ? "kuw" : "k", 0);
        return jp_part(s, qu+1, "ku", 0);
    }
    return jp_single(s, p);
}

#define JP_COUNT(a) (sizeof(a) / sizeof((a)[0]))

/* Suffixes are read after the stem and do not participate in its accent.
 * Keep the two parts separate so inflection can share a base. */
struct jp_tail {
    const char *base, *ending;
};

static inline int jp_can_detach(int letters, int width, int initial)
{
    /* A one-letter stem gets a chance at the word-initial rules first.
     * With the initial guard consumed, retain at least one stem letter. */
    return initial ? (letters == width || letters >= width + 2) : letters > width;
}

static inline int jp_detach(const char *word, int n, int initial, struct jp_tail *tail)
{
    const char *end = word + n;
    tail->base = "";
    char final = end[-1];
    if (final == 'y' && n >= 2 && end[-2] == 'l') {
        int width = 2;
        if (n >= 3 && end[-3] == 'l') {
            if (n >= 6 && !memcmp(end-6, "ica", 3) && jp_can_detach(n, 6, initial)) {
                width = 6;
                tail->base = "ika";
            } else if (n >= 4 && end[-4] == 'a' && jp_can_detach(n, 4, initial)) {
                width = 4;
                tail->base = "a";
            } else if (n >= 5 && end[-5] == 'f' && end[-4] == 'u' && jp_can_detach(n, 5, initial)) {
                width = 5;
                tail->base = jp_closed_sound('f');
            } else if (jp_can_detach(n, 3, initial)) width = 3;
        }
        tail->ending = "ri-";
        return jp_can_detach(n, width, initial) ? width : 0;
    }
    if (final == 'n' && n >= 3 && end[-3] == 'm' && jp_among(end[-2], "ae")) {
        int compound = n >= 5 && end[-5] == 'w' && end[-4] == 'o' && jp_can_detach(n, 5, initial);
        if (!compound && !jp_can_detach(n, 3, initial)) return 0;
        if (compound) tail->base = "u-";
        tail->ending = end[-2] == 'a' ? "maN" : "meN";
        return compound ? 5 : 3;
    }
    if (final == 's' && jp_can_detach(n, 4, initial) &&
        jp_among(end[-4], "ln") && !memcmp(end-3, "ess", 3)) {
        tail->base = end[-4] == 'l' ? "re" : "ne";
        tail->ending = jp_closed_sound('s');
        return 4;
    }
    int plural = final == 's';
    if ((plural || final == 't') && jp_can_detach(n, 4+plural, initial) &&
        !memcmp(end-4-plural, "ment", 4)) {
        tail->base = "meN";
        tail->ending = plural ? "tsu" : jp_closed_sound('t');
        return 4+plural;
    }
    if (final == 'l' && jp_can_detach(n, 3, initial) && !memcmp(end-3, "ful", 3)) {
        tail->base = jp_closed_sound('f');
        tail->ending = jp_closed_sound('l');
        return 3;
    }
    /* The four remaining lexical suffixes have equal width. */
    if (jp_can_detach(n, 4, initial)) {
        for (size_t j = 0; j < JP_COUNT(jp_suffix_exceptions); ++j) {
            const struct jp_context *item = jp_suffix_exceptions + j;
            if (!memcmp(end-4, item->key+1, 4)) {
                tail->ending = item->sounds + 1;
                return 4;
            }
        }
    }
    return 0;
}

static inline int jp_english_word(const uint8_t *input, int n, uint8_t *out,
                                  int16_t *length, int16_t *accent)
{
    struct jp_sounds s = {.stress = -1, .last = -1};
    /* One guard byte plus zero padding for up to eight bytes of lookahead. */
    char word[JP_WORD_LIMIT + 10] = {'%'};
    /* Each extraction consumes at least two letters. */
    struct jp_tail suffix[JP_WORD_LIMIT / 2];
    int pending = 0, pos = 0, end = n + 1;
    if (n < 1 || n > JP_WORD_LIMIT) return 20;
    memcpy(word + 1, input, (size_t)n);
    word[end] = '#';
    while (pos < end) {
        if (pos == 0 || (pos == 1 && end <= 8)) {
            while (end > pos+1) {
                int width = jp_detach(word+1, end-1, !pos, suffix+pending);
                if (!width) break;
                ++pending;
                end -= width;
                word[end] = '#';
                word[end+1] = 0;
            }
        }
        char *p = word + pos;
        int left = end - pos;
        if (left <= 0) break;
        if (pos && left == 1) {
            /* No multi-letter pattern can match the last letter. */
            if (*p == 's') jp_emit(&s, "zu", 0);
            else if (*p == 'y') jp_emit(&s, "i-", 1);
            else if (*p != 'e') {
                if (jp_vowel(*p)) jp_nucleus(&s, p);
                else jp_single(&s, p);
            }
            break;
        }
        int used = pos && left <= 6 ? jp_word_end(&s, p, left) : 0;
        if (!used && p[2] == 'r' && jp_vowel(p[3]) &&
            ((*p == 'a' && p[1] == 'i') || (*p == 'e' && p[1] == 'e')))
            used = jp_part(&s, 3, *p == 'a' ? "air" : "iar", 5);
        if (!used && !memcmp(p, "ear", 3) && jp_among(p[3], "aeiouy"))
            used = jp_part(&s, 2, "ia", 3);
        if (!used) used = jp_exception(&s, p, jp_context_exceptions, JP_COUNT(jp_context_exceptions));
        if (!used && !pos) used = 1 + jp_initial(&s, p+1);
        if (!used) used = jp_inflect_head(&s, p, left);
        if (!used && left >= 4) used = jp_palatal_ending(&s, p);
        if (!used) used = jp_spelling_group(&s, p);
        if (!used) used = jp_vowel(*p) ? jp_nucleus(&s, p) : jp_cluster(&s, p);
        pos += used;
        if (s.size > JP_WORD_LIMIT) return 20;
    }
    while (pending) {
        const struct jp_tail *tail = suffix + --pending;
        jp_emit(&s, tail->base, 0);
        jp_emit(&s, tail->ending, 0);
    }
    if (s.size > JP_WORD_LIMIT) return 20;
    s.text[s.size] = '#';
    return jp_roman_reading(s.text, s.stress, out, length, accent);
}
#undef JP_COUNT
#endif
