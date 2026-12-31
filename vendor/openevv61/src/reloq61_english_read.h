/* Resolve the long vowel in complete instances of the English verb "read".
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

/* A dictionary pronunciation is one opaque word. Scan from the closing
 * bracket back to the opening command, never across a word boundary. */
static inline int english_read_skip_pronunciation(delta_state *d, int32_t *at)
{
    for (unsigned n = 0; n < 64 && *at; ++n) {
        int c = reloq61_english_context_character(d, at, 1);
        if (c == '[') return n && reloq61_english_context_character(d, at, 1) == 96;
        if (c <= ' ' || c == ']' || c == 96) return 0;
    }
    return 0;
}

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
            if (!english_read_skip_pronunciation(d, &at)) return NULL;
            scan->letters = at;
            return "<spr>";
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

/* Only the character projection is complete on both sides of the verb.
 * Keep commas visible and stop at sentence boundaries. A truncated word,
 * tag or exhausted scan is never evidence for a tense. */
enum read_token { READ_UNKNOWN, READ_END, READ_COMMA, READ_WORD, READ_NAME };

/* With spoken punctuation a name arrives as a single phonetic word
 * or a spelling-mode run. Never treat its internal dots as stops. */
static inline int read_inline_name(delta_state *d, int32_t *at)
{
    int c = reloq61_english_context_character(d, at, 0);
    if (c == '[') {
        for (unsigned i = 0; i < 64; ++i) {
            c = reloq61_english_context_character(d, at, 0);
            if (c == ']') return i > 0;
            if (c <= ' ' || c == '`') return 0;
        }
    } else if (c == 't' && reloq61_english_context_character(d, at, 0) == 's' &&
               reloq61_english_context_character(d, at, 0) == '2') {
        for (unsigned i = 0; i < 48; ++i) {
            c = reloq61_english_context_character(d, at, 0);
            if (c < 0) return 0;
            if (c == '`')
                return reloq61_english_context_character(d, at, 0) == 't' &&
                       reloq61_english_context_character(d, at, 0) == 's' &&
                       reloq61_english_context_character(d, at, 0) == '0';
        }
    }
    return 0;
}

static inline enum read_token read_token_at(delta_state *d, int32_t *at, int back,
                                            char word[32])
{
    unsigned n = 0;
    for (unsigned i = 0; i < 64; ++i) {
        int32_t before = *at;
        int c = reloq61_english_context_character(d, at, back);
        if (c == 0x92) c = '\'';
        if ((c >= 'a' && c <= 'z') || c == '\'') {
            if (n == 31) return READ_UNKNOWN;
            word[n++] = (char)c;
        } else if (n) {
            *at = before;
            word[n] = 0;
            if (back) for (unsigned j = 0; j < n / 2; ++j) {
                char t = word[j];
                word[j] = word[n-1-j];
                word[n-1-j] = t;
            }
            return READ_WORD;
        } else if (back && c == ']') {
            if (!english_read_skip_pronunciation(d, at)) return READ_UNKNOWN;
            /* A pronunciation can be the last name in "X and Y read".
             * It cannot supply an auxiliary or a subject on its own. */
            strcpy(word, "<spr>");
            return READ_WORD;
        } else if (c == '`' && !back && read_inline_name(d, at)) return READ_NAME;
        else if (c == ',') return READ_COMMA;
        else if (c < 0 || c == '.' || c == '!' || c == '?') return READ_END;
        else if (c != ' ' && c != '\t') return READ_UNKNOWN;
    }
    return READ_UNKNOWN;
}

static inline enum read_token read_next(delta_state *d, int32_t *at, int back,
                                        char word[32])
{
    enum read_token t = read_token_at(d, at, back, word);
    return t == READ_NAME ? read_token_at(d, at, back, word) : t;
}

/* When the apostrophe itself is spoken the planner spells the suffix
 * separately. Recognize it only immediately after an inline name. */
static inline int read_contraction(delta_state *d, int32_t *at, int negative)
{
    char w[32];
    int32_t p = *at;
    if (read_token_at(d, &p, 0, w) != READ_NAME ||
        read_token_at(d, &p, 0, w) != READ_WORD) return 0;
    if (negative) {
        if (strcmp(w, "tea")) return 0;
    } else if (strcmp(w, "ell") || read_token_at(d, &p, 0, w) != READ_WORD ||
               strcmp(w, "ell")) return 0;
    *at = p;
    return 1;
}

static inline int read_subject(const char *w)
{
    return !strcmp(w, "i") || !strcmp(w, "you") || !strcmp(w, "we") ||
           !strcmp(w, "they") || !strcmp(w, "people") || !strcmp(w, "children");
}

static inline int read_past_cue(const char *w)
{
    return !strcmp(w, "yesterday") || !strcmp(w, "ago") ||
           !strcmp(w, "earlier") || !strcmp(w, "previously") || !strcmp(w, "then");
}

static inline int read_future_subject(const char *w)
{
    return read_subject(w) || !strcmp(w, "he") || !strcmp(w, "she") || !strcmp(w, "it");
}

static inline int read_contracted_future(const char *w)
{
    return !strcmp(w, "i'll") || !strcmp(w, "you'll") || !strcmp(w, "we'll") ||
           !strcmp(w, "they'll") || !strcmp(w, "he'll") || !strcmp(w, "she'll") ||
           !strcmp(w, "it'll");
}

/* A finite reporting clause can separate a time clause from the
 * prediction it introduces. Never search ahead for an arbitrary "will".
 * A bare directive after the comma supplies its own present-time frame. */
static inline int read_instruction(const char *w)
{
    return !strcmp(w, "ask") || !strcmp(w, "check") || !strcmp(w, "choose") ||
           !strcmp(w, "compare") || !strcmp(w, "consider") || !strcmp(w, "count") ||
           !strcmp(w, "find") || !strcmp(w, "focus") || !strcmp(w, "follow") ||
           !strcmp(w, "highlight") || !strcmp(w, "identify") || !strcmp(w, "imagine") ||
           !strcmp(w, "keep") || !strcmp(w, "listen") || !strcmp(w, "look") ||
           !strcmp(w, "make") || !strcmp(w, "mark") || !strcmp(w, "note") ||
           !strcmp(w, "notice") || !strcmp(w, "pay") || !strcmp(w, "remember") ||
           !strcmp(w, "see") || !strcmp(w, "stop") || !strcmp(w, "think") ||
           !strcmp(w, "take") || !strcmp(w, "underline") || !strcmp(w, "learn") ||
           !strcmp(w, "let") || !strcmp(w, "forget") || !strcmp(w, "review") ||
           !strcmp(w, "pause") || !strcmp(w, "repeat") || !strcmp(w, "select") ||
           !strcmp(w, "answer") || !strcmp(w, "decide") || !strcmp(w, "explain") ||
           !strcmp(w, "try") || !strcmp(w, "watch") || !strcmp(w, "write");
}

/* A result clause must start with a subject and future auxiliary.
 * "would" in that position leaves the hypothetical preterite alone. */
static inline int read_result(delta_state *d, int32_t at, const char *subject)
{
    char w[32];
    if (!read_contracted_future(subject)) {
        if (!read_future_subject(subject)) return 0;
        if (!read_contraction(d, &at, 0)) {
            if (read_next(d, &at, 0, w) != READ_WORD) return 0;
            if (strcmp(w, "will") && strcmp(w, "won't") &&
                (strcmp(w, "won") || !read_contraction(d, &at, 1))) return 0;
        }
    }
    return read_next(d, &at, 0, w) == READ_WORD;
}

static inline int read_time_result(delta_state *d, int32_t at, const char *first)
{
    char w[32];
    if (!strcmp(first, "please") || !strcmp(first, "just")) {
        if (read_next(d, &at, 0, w) != READ_WORD) return 0;
        first = w;
    }
    if (read_instruction(first)) return 1;
    if (!strcmp(first, "don't") ||
        (!strcmp(first, "don") && read_contraction(d, &at, 1)))
        return read_next(d, &at, 0, w) == READ_WORD;
    if (!strcmp(first, "do") || !strcmp(first, "does")) {
        int negative = !strcmp(first, "do");
        return read_next(d, &at, 0, w) == READ_WORD &&
               (read_future_subject(w) || (negative && !strcmp(w, "not"))) &&
               read_next(d, &at, 0, w) == READ_WORD;
    }
    if (read_result(d, at, first)) return 1;
    if (!read_future_subject(first)) return 0;
    int plural = read_subject(first);
    if (read_next(d, &at, 0, w) != READ_WORD) return 0;
    /* The present in the main clause can also be explicit, as in
       "you notice", "I am writing", "it is" or "you don't". */
    if ((plural && (read_instruction(w) || !strcmp(w, "want") ||
                    !strcmp(w, "am") || !strcmp(w, "are") ||
                    !strcmp(w, "do") || !strcmp(w, "don't"))) ||
        (!plural && (!strcmp(w, "is") || !strcmp(w, "does")))) return 1;
    if (!plural) return 0;
    if (!strcmp(w, "can") || !strcmp(w, "may") || !strcmp(w, "should"))
        return read_next(d, &at, 0, w) == READ_WORD;
    if (strcmp(w, "think") && strcmp(w, "expect") && strcmp(w, "believe") &&
        strcmp(w, "hope") && strcmp(w, "suspect") && strcmp(w, "predict")) return 0;
    if (read_next(d, &at, 0, w) != READ_WORD) return 0;
    if (!strcmp(w, "that") && read_next(d, &at, 0, w) != READ_WORD) return 0;
    return read_result(d, at, w);
}

/* The English CamelCase splitter gives each component its own prominence.
 * Read across that exact separator only inside a subject, on either side
 * of the verb. Leave the marks and the pronounced components untouched. */
static inline enum read_token read_subject_word(delta_state *d, int32_t *at,
                                                int back, char word[32])
{
    enum read_token t = read_next(d, at, back, word);
    if (t != READ_WORD) return t;
    size_t used = strlen(word);
    for (;;) {
        int32_t cursor = *at;
        for (const char *p = back ? " 1` " : " `1 "; *p; ++p)
            if (reloq61_english_context_character(d, &cursor, back) != *p)
                return READ_WORD;
        char part[32];
        if (read_token_at(d, &cursor, back, part) != READ_WORD) return READ_UNKNOWN;
        size_t length = strlen(part);
        if (!length || used + length >= 32) return READ_UNKNOWN;
        if (back) {
            memmove(word + length, word, used + 1);
            memcpy(word, part, length);
        } else memcpy(word + used, part, length + 1);
        used += length;
        *at = cursor;
    }
}

/* "but <subject> don't" repeats the first predicate. A following
 * lexical verb ("but they don't agree") gives no such evidence. */
static inline int read_ellipsis(delta_state *d, int32_t at)
{
    char w[32];
    for (unsigned i = 0; i < 9 && read_subject_word(d, &at, 0, w) == READ_WORD; ++i) {
        if (!strcmp(w, "don't") || !strcmp(w, "doesn't") ||
            ((!strcmp(w, "don") || !strcmp(w, "doesn")) && read_contraction(d, &at, 1)))
            return i && read_next(d, &at, 0, w) == READ_END;
        if (!strcmp(w, "do") || !strcmp(w, "does"))
            return i && read_next(d, &at, 0, w) == READ_WORD && !strcmp(w, "not") &&
                   read_next(d, &at, 0, w) == READ_END;
        if (read_past_cue(w) || !strcmp(w, "that") || !strcmp(w, "if") ||
            !strcmp(w, "but") || !strcmp(w, "who")) return 0;
    }
    return 0;
}

static inline int read_present_clause(delta_state *d, int32_t start, int32_t end)
{
    char w[32], subject[32];
    if (read_subject_word(d, &start, 1, subject) != READ_WORD) return 0;
    if (!strcmp(subject, "often") || !strcmp(subject, "usually") ||
        !strcmp(subject, "always") || !strcmp(subject, "sometimes")) {
        if (read_subject_word(d, &start, 1, subject) != READ_WORD) return 0;
    }
    enum read_token prev = read_next(d, &start, 1, w);
    size_t n = strlen(subject);
    int plural = n > 2 && subject[n-1] == 's' && subject[n-2] != 's' &&
                 subject[n-2] != '\'' && strcmp(subject, "was") && strcmp(subject, "has") &&
                 strcmp(subject, "this") && strcmp(subject, "his");
    if (!read_subject(subject) && !plural && !(prev == READ_WORD && !strcmp(w, "and")))
        return 0;
    int conditional = prev == READ_WORD && !strcmp(w, "if");
    int temporal = prev == READ_WORD && (!strcmp(w, "as") || !strcmp(w, "when") ||
        !strcmp(w, "while") || !strcmp(w, "whenever") || !strcmp(w, "once") ||
        !strcmp(w, "before") || !strcmp(w, "after") || !strcmp(w, "until"));
    if (prev == READ_WORD && !strcmp(w, "time")) {
        int32_t earlier = start;
        char det[32];
        temporal = read_next(d, &earlier, 1, det) == READ_WORD &&
                   (!strcmp(det, "every") || !strcmp(det, "each"));
    }
    if (prev == READ_WORD && read_past_cue(w)) return 0;
    int comma = 0, determiner = 0;
    for (unsigned i = 0; i < 12; ++i) {
        enum read_token token = read_next(d, &end, 0, w);
        if (token == READ_END && (conditional || temporal) && !comma) {
            /* The result may come first: "You'll learn if you read." */
            for (unsigned j = 0; j < 10 && read_next(d, &start, 1, w) == READ_WORD; ++j) {
                if (read_contracted_future(w)) return j > 0;
                if (!strcmp(w, "will") || !strcmp(w, "won't"))
                    return j && read_next(d, &start, 1, w) == READ_WORD && read_future_subject(w);
                if (!strcmp(w, "if") || !strcmp(w, "that") || !strcmp(w, "but")) break;
            }
            return 0;
        }
        if (token == READ_COMMA && !comma) { comma = 1; continue; }
        if (token != READ_WORD || read_past_cue(w)) return 0;
        /* Leave "last year" alone, but allow "the last page". */
        if (!determiner && !strcmp(w, "last")) return 0;
        determiner = !strcmp(w, "the") || !strcmp(w, "my") || !strcmp(w, "your");
        if (temporal && comma) return read_time_result(d, end, w);
        if (temporal && !strcmp(w, "and")) {
            /* Permit one coordinated object, not another clause. */
            int32_t after = end;
            char det[32];
            if (read_next(d, &after, 0, det) == READ_WORD &&
                (!strcmp(det, "the") || !strcmp(det, "a") || !strcmp(det, "an") ||
                 !strcmp(det, "these") || !strcmp(det, "those"))) continue;
        }
        if (!conditional && !strcmp(w, "but")) return read_ellipsis(d, end);
        if ((conditional || temporal) && read_result(d, end, w)) return 1;
        if (comma || !strcmp(w, "and") || !strcmp(w, "if") || !strcmp(w, "because") ||
            !strcmp(w, "would") || !strcmp(w, "but")) return 0;
    }
    return 0;
}

static inline int english_do_with_subject(delta_state *d, int32_t start)
{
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

static inline int reloq61_english_read_long_vowel(delta_state *d, int32_t start, int32_t end)
{
    if (!d || !d->vars || !start || !end || deltaErrorThrown(d)) return 0;
    int32_t cursor = start;
    for (const char *p = "read"; *p; ++p)
        if (reloq61_english_context_character(d, &cursor, 0) != *p) return 0;
    if (cursor != end) return 0;
    if (read_present_clause(d, start, end)) return 1;

    return english_do_with_subject(d, start);
}
#endif
