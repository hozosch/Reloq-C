/* Compact, portable CMUdict reader for independent Japanese Latin research. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_CMU_H
#define RELOQ_INDEPENDENT_JAPANESE_CMU_H
#include "independent_japanese_oov.h"
#include <stddef.h>
#include <stdint.h>

typedef struct {
    const unsigned char *bytes;
    size_t size;
    const RjpOovModel *model;
    uint32_t words, blocks, directory_at, data_at;
} RjpCmuIndex;

typedef struct { uint32_t at; unsigned variants; } RjpCmuMatch;

/* Validates the complete index and its structural bounds in immutable,
 * caller-owned memory. The separately initialized model and all its data
 * must remain valid while the index is used. Source hashes are metadata,
 * not signatures. A successful lookup remains valid for this index only. */
int rjp_cmu_init(RjpCmuIndex *index, const void *bytes, size_t size,
                 const RjpOovModel *model);
int rjp_cmu_find(const RjpCmuIndex *index, const char *word, size_t length,
                 RjpCmuMatch *match);
/* variant is a zero-based ordinal. Returns 1 = produced, 0 = invalid input,
 * -1 = insufficient buffer. On failure output is untouched; in the -1 case,
 * written contains the required byte length. number is CMUdict's variant
 * number. Input word and output must not overlap. */
int rjp_cmu_variant(const RjpCmuIndex *index, RjpCmuMatch match,
                    unsigned variant, char *output, size_t capacity,
                    size_t *written, unsigned *number);
#endif
