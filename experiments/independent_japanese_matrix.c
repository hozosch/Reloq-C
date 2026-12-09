#include "independent_japanese_matrix.h"
#include <string.h>

enum { HEADER_SIZE = 60, VERSION = 1 };
static const uint8_t magic[8] = {'R','J','P','M','A','T','0','1'};

static uint32_t read32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

int reloq_jp_matrix_init(ReloqJapaneseMatrix *matrix, const void *input, size_t size)
{
    const uint8_t *bytes = input;
    uint32_t right, left, offset;
    uint64_t expected;
    if (!matrix) return 0;
    memset(matrix, 0, sizeof *matrix);
    if (!bytes || size < HEADER_SIZE || size > UINT32_MAX ||
        memcmp(bytes, magic, sizeof magic) || read32(bytes + 8) != VERSION)
        return 0;
    right = read32(bytes + 12); left = read32(bytes + 16);
    offset = read32(bytes + 20);
    if (!right || !left || right > 65536 || left > 65536 || offset != HEADER_SIZE)
        return 0;
    expected = (uint64_t)offset + (uint64_t)right * left * 2u;
    if (expected != size || read32(bytes + 24) != size) return 0;
    matrix->bytes = bytes; matrix->size = size;
    matrix->right_count = right; matrix->left_count = left; matrix->data_offset = offset;
    return 1;
}

int reloq_jp_matrix_connection(void *context, uint32_t right_id,
                               uint32_t left_id, int32_t *cost)
{
    const ReloqJapaneseMatrix *matrix = context;
    const uint8_t *p;
    uint32_t raw;
    size_t index;
    if (!matrix || !matrix->bytes || !cost || right_id >= matrix->right_count ||
        left_id >= matrix->left_count) return 0;
    index = (size_t)left_id * matrix->right_count + right_id;
    p = matrix->bytes + matrix->data_offset + index * 2;
    raw = (uint32_t)p[0] | ((uint32_t)p[1] << 8);
    *cost = raw >= 0x8000u ? (int32_t)raw - 65536 : (int32_t)raw;
    return 1;
}
