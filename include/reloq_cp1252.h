#ifndef RELOQ_CP1252_H
#define RELOQ_CP1252_H

#include <stddef.h>
#include <stdint.h>

enum reloq_cp1252_status {
    RELOQ_CP1252_OK = 0,
    RELOQ_CP1252_INVALID = -1,
    RELOQ_CP1252_CAPACITY = -2
};

static inline uint32_t reloq_cp1252_scalar(unsigned char byte)
{
    /* The discontinuous 0x80..0x9f range from the Unicode Consortium's
     * CP1252 mapping. Zero entries represent undefined bytes. */
    static const uint16_t cp1252_c1[32] = {
        0x20ac, 0,      0x201a, 0x0192, 0x201e, 0x2026, 0x2020, 0x2021,
        0x02c6, 0x2030, 0x0160, 0x2039, 0x0152, 0,      0x017d, 0,
        0,      0x2018, 0x2019, 0x201c, 0x201d, 0x2022, 0x2013, 0x2014,
        0x02dc, 0x2122, 0x0161, 0x203a, 0x0153, 0,      0x017e, 0x0178
    };
    if (byte >= 0x80 && byte <= 0x9f)
        return cp1252_c1[byte - 0x80];
    return byte;
}

/* Decode a bounded Windows-1252 text span into UTF-8. This is a byte
 * boundary conversion only; it performs no pronunciation or Unicode
 * normalization. Embedded NUL and the five undefined CP1252 bytes (81, 8d,
 * 8f, 90, 9d) are rejected. An empty span is valid.
 *
 * output == NULL with capacity == 0 queries the UTF-8 byte count, excluding
 * the terminating NUL. A successful write always adds that NUL. The input
 * and output must not overlap. On INVALID, *error_offset identifies the bad
 * input byte when error_offset is supplied. On CAPACITY, *utf8_length gives
 * the required byte count. On any error the output buffer is untouched; on
 * INVALID the caller's length is also untouched. The caller retains all
 * buffers. No locale, system code page, or platform API is consulted. */
int reloq_cp1252_decode(const unsigned char *input, size_t input_length,
                        unsigned char *output, size_t capacity,
                        size_t *utf8_length, size_t *error_offset);

#endif
