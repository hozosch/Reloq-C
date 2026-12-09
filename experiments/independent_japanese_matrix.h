/* Research-only reader for a source-backed Japanese connection matrix. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_MATRIX_H
#define RELOQ_INDEPENDENT_JAPANESE_MATRIX_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    const uint8_t *bytes;
    size_t size;
    uint32_t right_count, left_count, data_offset;
} ReloqJapaneseMatrix;

/* Caller owns an unchanged buffer until all lookups finish. */
int reloq_jp_matrix_init(ReloqJapaneseMatrix *matrix, const void *bytes, size_t size);

/* Matches ReloqJapaneseConnection: previous right context, next left context.
 * Returns 0 for an invalid context pair or arguments, without clamping. */
int reloq_jp_matrix_connection(void *context, uint32_t right_id,
                               uint32_t left_id, int32_t *cost);

#endif
