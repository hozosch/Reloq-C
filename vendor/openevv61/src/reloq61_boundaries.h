/* Shared input boundary operations. The language owns the three callbacks. */
#ifndef RELOQ61_BOUNDARIES_H
#define RELOQ61_BOUNDARIES_H
#include <stdint.h>

typedef int32_t (*reloq61_word_end)(void *, int32_t, int32_t);
typedef int32_t (*reloq61_punctuation)(void *, int32_t, int32_t, int32_t);
typedef int32_t (*reloq61_copy_range)(void *, int32_t, int32_t, int32_t, int32_t, int32_t);
struct reloq61_boundary_language {
    reloq61_word_end word_end;
    reloq61_punctuation punctuate;
    reloq61_copy_range copy;
    unsigned separation_count; /* byte offset in the language globals, or zero */
};

enum reloq61_boundary_action {
    RELOQ_PRECEDES_NUMBER, RELOQ_AFTER_SLASH, RELOQ_MERGE_SPACES,
    RELOQ_INSERT_SPACE, RELOQ_SEPARATE_TOKENS, RELOQ_COPY_TOKEN,
    RELOQ_ENGLISH_DAY
};
int32_t reloq61_boundary(void *state, const struct reloq61_boundary_language *language,
                         enum reloq61_boundary_action action, const int32_t *positions);
#endif
