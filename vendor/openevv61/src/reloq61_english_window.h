/* Shared context for English pronunciation decisions. */
#ifndef RELOQ61_ENGLISH_WINDOW_H
#define RELOQ61_ENGLISH_WINDOW_H
#include "reloq61_english_read.h"

/* Match whole words in a grammatical or semantic class. */
static inline int english_member(const char *w, const char *group)
{
    size_t n = strlen(w);
    if (!n) return 0;
    while (*group) {
        size_t len = strcspn(group, " ");
        if (len == n && !memcmp(group, w, len)) return 1;
        group += len;
        if (*group) ++group;
    }
    return 0;
}

/* The analysis of a neighboring word may have restored a silent e or
 * removed a doubled consonant before the suffix. Its spelling on the
 * input track then differs from the original, but the two character
 * counts at the word boundary still measure the original span. Only
 * undo one of these changes when the counts confirm it. */
static inline int english_source_count(delta_state *d, int32_t at, int back)
{
    for (unsigned i = 0; i < 16 && at; ++i) {
        int32_t node = vgetsc(d, back, 0, at, 0);
        if (!node || node == at) return back && i ? 0 : -1;
        if (!(*EVV_AT(const int32_t *, node) & 2)) {
            uint16_t count;
            memcpy(&count, TFLDS(EVV_AT(void *, node)), sizeof count);
            return count;
        }
        at = node;
    }
    return -1;
}

static inline void english_context_spelling(delta_state *d, int32_t at, int back, char word[32])
{
    size_t n = strlen(word);
    /* A consonant followed by y can reappear when an -ied or -ies
       ending is split. Vowel + y stays intact, as in "played". */
    if (n >= 4 && english_member(word + n - 3, "yed yes") &&
        strchr("bcdfghjklmnpqrstvwxz", word[n-4])) word[n-3] = 'i';
    if (n < 5) return;
    size_t end;
    if (word[n-1] == 'y' && word[n-2] == 'e') end = n - 1;
    else if (english_member(word + n - 2, "ed er es")) end = n - 2;
    else if (english_member(word + n - 3, "ing est")) end = n - 3;
    else return;
    if (!back) {
        /* A forward token ends just before the separator. Return to
         * its beginning to read both neighbors on the count track. */
        for (size_t i = n; i; --i)
            if (reloq61_english_context_character(d, &at, 1) != word[i-1]) return;
    }
    int before = english_source_count(d, at, 1), after = english_source_count(d, at, 0);
    if (before < 0 || after <= before) return;
    size_t width = (size_t)(after - before);
    if (width + 1 == n && word[end-1] == 'e') {
        memmove(word + end - 1, word + end, n - end + 1);
    } else if (width == n + 1 && width < 32 && end >= 3 &&
               strchr("bdfgklmnprstz", word[end-1]) && strchr("aeiou", word[end-2])) {
        memmove(word + end + 1, word + end, n - end + 1);
        word[end] = word[end-1];
    }
}

/* Read a bounded noun phrase, stopping at punctuation, tags or exhaustion.
 * A missing word is never evidence for a particular pronunciation. */
static inline void english_neighbours(delta_state *d, int32_t at, int back,
                                char (*words)[32], unsigned length)
{
    for (unsigned i = 0; i < length; ++i) {
        char w[32];
        if (read_subject_word(d, &at, back, w) != READ_WORD) break;
        if (!strcmp(w, "<spr>")) break;
        english_context_spelling(d, at, back, w);
        strcpy(words[i], w);
    }
}

#endif
