/* Optional literal SSML filter. No XML execution, entities, file or URL access.
 * The input is writable UTF-8 (also JNI modified UTF-8) or SAPI WCHARs.
 * Only ASCII syntax is inspected. Keep the NVDA pre-dictionary filter in
 * sync via tests/test_literal_ssml.py. */
#ifndef RELOQ_SSML_H
#define RELOQ_SSML_H
#include <stddef.h>

#ifndef RELOQ_SSML_UNIT
#define RELOQ_SSML_UNIT unsigned char
#endif
typedef RELOQ_SSML_UNIT reloq_ssml_unit;

static inline int ssml_space(unsigned c)
{
    return c == ' ' || c == '\t' || c == '\r' || c == '\n';
}
static inline int ssml_initial(unsigned c)
{
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_';
}
static inline int ssml_name(unsigned c)
{
    return ssml_initial(c) || (c >= '0' && c <= '9') || c == ':' || c == '-' || c == '.';
}
static inline int ssml_equal(const reloq_ssml_unit *text, size_t n, const char *literal)
{
    for (size_t i = 0; i < n; ++i)
        if (!literal[i] || text[i] != (unsigned char)literal[i]) return 0;
    return literal[n] == 0;
}

/* Return the end of a well-formed tag. Quoted '>' is attribute data. */
static inline size_t ssml_tag_end(const reloq_ssml_unit *s, size_t n, size_t i,
                                  int closing, int *empty)
{
    while (i < n) {
        size_t start = i;
        while (i < n && ssml_space(s[i])) ++i;
        if (i == n) return 0;
        if (s[i] == '>') return i + 1;
        if (closing) return 0;
        if (s[i] == '/' && i + 1 < n && s[i+1] == '>') {
            *empty = 1;
            return i + 2;
        }
        if (i == start || !ssml_initial(s[i])) return 0;
        while (i < n && ssml_name(s[i])) ++i;
        while (i < n && ssml_space(s[i])) ++i;
        if (i == n || s[i++] != '=') return 0;
        while (i < n && ssml_space(s[i])) ++i;
        if (i == n || (s[i] != 39 && s[i] != 34)) return 0;
        reloq_ssml_unit quote = s[i++];
        while (i < n && s[i] != quote) {
            if (s[i] == '<') return 0;
            ++i;
        }
        if (i == n) return 0;
        ++i;
    }
    return 0;
}

/* Validate before editing so an incomplete request remains readable. Only
 * recognize ambiguous HTML names inside speak or with an ssml: prefix.
 * source, when supplied, maps each kept unit to its original position. */
static inline size_t reloq_filter_ssml(reloq_ssml_unit *s, size_t n, size_t *source)
{
    static const char *const names[] = {
        "speak", "break", "p", "s", "w", "sub", "audio", "desc", "token",
        "say-as", "phoneme", "prosody", "voice", "emphasis", "mark", "lang",
        "lexicon", "lookup"
    };
    enum { SPEAK = 1, BREAK_TAG, PARAGRAPH, SENTENCE, LAST_AMBIGUOUS = 9, PREFIX = 32 };
    unsigned stack[64];
    for (int write = 0; write <= 1; ++write) {
        size_t out = 0, depth = 0, speaks = 0;
        int gap = 0, found = 0;
        for (size_t i = 0; i < n;) {
            if (s[i] == '<' && i + 1 < n) {
                size_t at = i + 1;
                /* Leave declarations, CDATA, comments and processing instructions
                 * alone, including any apparent markup in their payload. */
                if (s[at] == '!' || s[at] == '?') return n;
                int closing = s[at] == '/';
                at += closing;
                size_t start = at;
                while (at < n && ssml_name(s[at])) ++at;
                int prefix = at - start > 5 && ssml_equal(s + start, 5, "ssml:");
                if (prefix) start += 5;
                unsigned id = 0;
                for (unsigned j = 0; start < at && j < sizeof names / sizeof *names; ++j)
                    if (ssml_equal(s + start, at - start, names[j])) { id = j+1; break; }
                if (id >= PARAGRAPH && id <= LAST_AMBIGUOUS && !speaks && !prefix) id = 0;
                if (id) {
                    int empty = 0;
                    size_t end = ssml_tag_end(s, n, at, closing, &empty);
                    unsigned key = id + (prefix ? PREFIX : 0);
                    if (!end) return n;
                    if (closing) {
                        if (!depth || stack[--depth] != key) return n;
                        if (id == SPEAK) --speaks;
                    } else if (!empty) {
                        if (depth == sizeof stack / sizeof *stack) return n;
                        stack[depth++] = key;
                        if (id == SPEAK) ++speaks;
                    }
                    if (id == BREAK_TAG || id == PARAGRAPH || id == SENTENCE) gap = 1;
                    found = 1;
                    i = end;
                    continue;
                }
            }
            if (write) {
                if (gap && out && !ssml_space(s[out-1]) && !ssml_space(s[i])) {
                    if (source) source[out] = i-1;
                    s[out++] = ' ';
                }
                gap = 0;
                if (source) source[out] = i;
                s[out++] = s[i];
            }
            ++i;
        }
        if (depth || !found) return n;
        if (write) return out;
    }
    return n;
}
#endif
