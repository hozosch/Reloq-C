#include "reloq_cp1252.h"

#include <stdint.h>
#include <string.h>

static size_t utf8_width(uint32_t scalar)
{
    if (scalar < 0x80) return 1;
    if (scalar < 0x800) return 2;
    return 3;
}

static size_t write_utf8(unsigned char *output, uint32_t scalar)
{
    if (scalar < 0x80) {
        output[0] = (unsigned char)scalar;
        return 1;
    }
    if (scalar < 0x800) {
        output[0] = (unsigned char)(0xc0u | (scalar >> 6));
        output[1] = (unsigned char)(0x80u | (scalar & 0x3fu));
        return 2;
    }
    output[0] = (unsigned char)(0xe0u | (scalar >> 12));
    output[1] = (unsigned char)(0x80u | ((scalar >> 6) & 0x3fu));
    output[2] = (unsigned char)(0x80u | (scalar & 0x3fu));
    return 3;
}

int reloq_cp1252_decode(const unsigned char *input, size_t input_length,
                        unsigned char *output, size_t capacity,
                        size_t *utf8_length, size_t *error_offset)
{
    if (!input || !utf8_length || (!output && capacity))
        return RELOQ_CP1252_INVALID;

    size_t required = 0;
    for (size_t at = 0; at < input_length; ++at) {
        uint32_t scalar = reloq_cp1252_scalar(input[at]);
        if (scalar == 0) {
            if (error_offset) *error_offset = at;
            return RELOQ_CP1252_INVALID;
        }
        size_t width = utf8_width(scalar);
        /* One more byte is needed for the trailing NUL when writing. */
        if (width > SIZE_MAX - 1 - required)
            return RELOQ_CP1252_INVALID;
        required += width;
    }
    if (!output) {
        *utf8_length = required;
        return RELOQ_CP1252_OK;
    }
    if (capacity <= required) {
        *utf8_length = required;
        return RELOQ_CP1252_CAPACITY;
    }
    size_t used = 0;
    for (size_t at = 0; at < input_length; ++at)
        used += write_utf8(output + used, reloq_cp1252_scalar(input[at]));
    output[used] = 0;
    *utf8_length = used;
    return RELOQ_CP1252_OK;
}
