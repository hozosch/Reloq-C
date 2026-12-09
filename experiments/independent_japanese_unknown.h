/* Character classes and unknown-word candidates from BSD NAIST-JDIC data. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_UNKNOWN_H
#define RELOQ_INDEPENDENT_JAPANESE_UNKNOWN_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    const char *name;
    uint8_t invoke, group, length;
} RjpCharacterClass;
typedef struct { uint32_t first, last, primary, mask; } RjpCharacterRange;
typedef struct {
    uint32_t category, left_id, right_id;
    int32_t word_cost;
    const char *features;
} RjpUnknownRow;
typedef struct {
    uint32_t primary, mask;
    uint8_t invoke, group, length;
} RjpCharacterInfo;

/* Classification follows the pinned public char.def. Unlisted valid Unicode
 * scalars use DEFAULT; invalid codepoints are rejected. The caller must still
 * validate UTF-8 before obtaining a scalar. */
int rjp_character_info(uint32_t codepoint, RjpCharacterInfo *info);
const RjpCharacterClass *rjp_character_class(uint32_t category);
size_t rjp_unknown_count(uint32_t category);
const RjpUnknownRow *rjp_unknown_row(uint32_t category, size_t position);

#endif
