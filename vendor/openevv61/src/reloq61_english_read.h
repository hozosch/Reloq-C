/* A do-support question can put an entire subject before the verb.
 * Only extend the native infinitive choice for the complete word "read".
 * The ordinary lexical and phonetic paths still supply its pronunciation. */
#ifndef RELOQ61_ENGLISH_READ_H
#define RELOQ61_ENGLISH_READ_H
#include "reloq61_english_context.h"
#include <string.h>

/* A word record alone can span punctuation. Check the original separators
 * as well, without changing either projection's scanner or the ECI marks. */
struct english_read_cursor {
    int32_t words, letters;
    unsigned kind, form;
    char spelling[65];
};

static inline const char *english_read_previous(delta_state *d, struct english_read_cursor *scan)
{
    if (!scan->words || !scan->letters) return NULL;
    int32_t node = scan->words;
    for (unsigned i = 0; i < 32; ++i) {
        int32_t next = vgetsc(d, 1, 0, node, 4);
        if (!next || next == node) return NULL;
        node = next;
        if (!(*EVV_AT(const int32_t *, node) & 2)) break;
    }
    if (*EVV_AT(const int32_t *, node) & 2) return NULL;
    scan->words = *EVV_AT(const int32_t *, node) & ~3;
    void *fields = TFLDS(EVV_AT(void *, node));
    scan->kind = *(unsigned char *)delta_record_field(&vstmtbl[4], 1, fields);
    scan->form = *(unsigned char *)delta_record_field(&vstmtbl[4], 2, fields);

    int32_t at = scan->letters;
    char *end = scan->spelling + sizeof scan->spelling - 1, *p = end;
    *end = 0;
    for (unsigned i = 0; i < 64 && at; ++i) {
        int32_t prev = at;
        int c = reloq61_english_context_character(d, &at, 1);
        /* A Root pronunciation can replace a subject word with one
         * phonetic token. Keep its grammatical category, and never
         * interpret the dots separating its syllables as punctuation. */
        if (p == end && c == ']') {
            for (unsigned n = 0; n < 64 && at; ++n) {
                c = reloq61_english_context_character(d, &at, 1);
                if (c == '[') {
                    if (!n || reloq61_english_context_character(d, &at, 1) != '`') return NULL;
                    scan->letters = at;
                    return "<spr>";
                }
                if (c <= ' ' || c == ']' || c == '`') return NULL;
            }
            return NULL;
        }
        if ((c >= 'a' && c <= 'z') || (p < end && c == '\'')) {
            *--p = (char)c;
        } else if (p < end) {
            scan->letters = prev;
            return p;
        } else if (c != ' ' && c != '\t' && c != '-') return NULL;
    }
    return NULL;
}

/* A relative clause must have its own explicit "who". Do not consume a
 * possible subject of "read" if the preceding verb belongs to another
 * clause, as in "Do you think people read ...?". */
static inline int english_read_take_who(delta_state *d, struct english_read_cursor *scan)
{
    struct english_read_cursor prev = *scan;
    const char *word = english_read_previous(d, &prev);
    if (!word || prev.kind != 19 || strcmp(word, "who")) return 0;
    *scan = prev;
    return 1;
}

static inline int reloq61_english_read_after_do(delta_state *d, int32_t start, int32_t end)
{
    if (!d || !d->vars || !start || !end || deltaErrorThrown(d)) return 0;
    int32_t cursor = start;
    for (const char *p = "read"; *p; ++p)
        if (reloq61_english_context_character(d, &cursor, 0) != *p) return 0;
    if (cursor != end) return 0;

    /* Scan backwards through one short subject or adverb group. The
     * recognizer can classify an attributive noun such as "print" as a
     * verb. Accept it before a noun, never between two subjects. */
    struct english_read_cursor scan = {.words = start, .letters = start};
    int noun = 0, pronoun = 0, modifier = 0, determiner = 0;
    int adverbs_only = 1, after_preposition = 0, predicate = 0;
    for (unsigned i = 0; i < 12; ++i) {
        const char *word = english_read_previous(d, &scan);
        if (!word) return 0;
        unsigned kind = scan.kind, form = scan.form;
        if (kind == 2 || kind == 17 || (kind == 9 && form == 18)) continue;
        if (predicate) {
            /* "people who are visually impaired". A bare "was read"
             * cannot enter this branch. */
            if (kind == 3 && form == 3) {
                if (!english_read_take_who(d, &scan)) return 0;
            } else if (kind == 7 && !strcmp(word, "the")) {
                noun = determiner = 1; /* the visually impaired */
            } else return 0;
            predicate = 0;
            continue;
        }
        if (kind == 3) {
            if (form != 6 || !i) return 0;
            if (adverbs_only) return 1;
            if (!noun && !pronoun) return 0;
            /* A declarative subject before do rules out inversion.
             * "I did the work Joe read" contains two different verbs. */
            return !english_read_previous(d, &scan) || scan.kind != 14;
        }
        if (adverbs_only && (kind == 1 || ((kind == 18 || kind == 24) && form == 7))) {
            if (strcmp(word, "else")) predicate = 1;
            adverbs_only = 0;
            continue;
        }
        adverbs_only = 0;
        if (pronoun) {
            if (kind != 5 || form != 4 || strcmp(word, "and")) return 0;
            pronoun = 0;
            continue;
        }
        /* "reader" is sometimes tagged as a verb after "screen".
         * A quoted word or a mention such as "the word read" is not
         * evidence of the verb. */
        if (!i && !strcmp(word, "word")) return 0;
        if (!strcmp(word, "reader") || !strcmp(word, "readers")) kind = 10;
        switch (kind) {
        case 14: case 15: /* personal or indefinite pronoun */
            if (noun || modifier || (kind == 14 && form != 31)) return 0;
            pronoun = 1;
            break;
        case 10: case 22: /* noun, including an unresolved plural */
            if (modifier || determiner) return 0;
            noun = 1;
            break;
        case 13: /* prepositional modifier */
            if (!noun || form == 12) return 0;
            after_preposition = 1;
            noun = modifier = determiner = 0;
            break;
        case 16: /* quantity, including "all of the students" */
            if (!noun && !after_preposition) return 0;
            noun = 1;
            break;
        case 6: case 7: /* determiner */
            if (!noun) return 0;
            determiner = 1;
            break;
        case 1: case 11: /* adjective */
            if (!noun) return 0;
            break;
        case 0: /* unclassified noun after a determiner, e.g. "this school" */
            if (!noun) {
                word = english_read_previous(d, &scan);
                if (word && scan.kind == 1) word = english_read_previous(d, &scan);
                if (!word || (scan.kind != 6 && scan.kind != 7)) return 0;
                determiner = noun = 1;
                break;
            }
            if (modifier || determiner) return 0;
            modifier = 1;
            break;
        case 18: case 24: /* possible verb or participle */
            /* "people who use screen readers". The object belongs to
             * the relative clause. Still require the main subject. */
            if (kind == 18 && !form && (noun || after_preposition) &&
                english_read_take_who(d, &scan)) {
                noun = modifier = determiner = after_preposition = 0;
                break;
            }
            if (after_preposition && !noun && word[strlen(word)-1] == 's') {
                noun = 1;
                break;
            }
            if (!noun || modifier || determiner) return 0;
            if (form != 7) modifier = 1;
            break;
        default: return 0;
        }
    }
    return 0;
}
#endif
