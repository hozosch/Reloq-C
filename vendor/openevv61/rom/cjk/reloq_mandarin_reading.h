/* The shared syllable alphabet comes from the pinned Unicode projections.
 * A caller owns scratch space for each speculative word. */
#ifndef RELOQ_MANDARIN_READING_H
#define RELOQ_MANDARIN_READING_H

#include <stdint.h>
#include <string.h>
#include "reloq_mandarin_base.inc"

enum { MANDARIN_WORD_LENGTH = 8, MANDARIN_READING_SIZE = 7 * MANDARIN_WORD_LENGTH + 1 };

static const struct chinese_word *find_word(const char *key)
{
    size_t lo = 0, hi = sizeof chinese_words / sizeof chinese_words[0];
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        int order = strcmp((const char *)chinese_strings + chinese_words[mid].word, key);
        if (!order) return chinese_words + mid;
        if (order < 0) lo = mid + 1;
        else hi = mid;
    }
    return NULL;
}

static const char *mandarin_reading(const struct chinese_word *word,
                                    char output[MANDARIN_READING_SIZE])
{
    if (word->kind == MANDARIN_LITERAL)
        return (const char *)mandarin_literals + word->reading;
    if (word->kind == MANDARIN_SELECTED) {
        const uint16_t *ids = mandarin_selected + word->reading;
        size_t used = 0;
        for (unsigned i = 0; ids[i]; ++i) {
            if (i == MANDARIN_WORD_LENGTH) return NULL;
            const char *syllable = mandarin_syllables[ids[i]];
            size_t size = strlen(syllable);
            memcpy(output + used, syllable, size);
            used += size;
        }
        output[used] = 0;
        return output;
    }
    /* Only the generator's verified U+4E00..U+9FFF spellings use this
     * path. Each such character occupies exactly three UTF-8 bytes.
     * Literal entries cover mixed input and unsupported readings. */
    const unsigned char *p = chinese_strings + word->word;
    size_t n = 0;
    for (unsigned i = 0; *p; ++i, p += 3) {
        if (i == MANDARIN_WORD_LENGTH || (*p & 0xf0) != 0xe0 ||
            (p[1] & 0xc0) != 0x80 || (p[2] & 0xc0) != 0x80) return NULL;
        unsigned cp = ((*p & 15u) << 12) | ((p[1] & 63u) << 6) | (p[2] & 63u);
        if (cp < 0x4e00 || cp > 0x9fff) return NULL;
        unsigned id = mandarin_primary[cp - 0x4e00];
        if (!id) return NULL;
        const char *syllable = mandarin_syllables[id];
        size_t size = strlen(syllable);
        memcpy(output + n, syllable, size);
        n += size;
    }
    output[n] = 0;
    return output;
}
#endif
