#ifndef RELOQ_JAPANESE_FUNCTION_INDEX_H
#define RELOQ_JAPANESE_FUNCTION_INDEX_H

#include <stdint.h>

/* Each lookup owns its interval. The index and readings are immutable. */
struct jfw_cursor {
    uint16_t first, limit, depth;
    int reverse;
};

struct jfw_cursor jfw_begin(int reverse);
unsigned jfw_consume(struct jfw_cursor *cursor, uint16_t key, uint16_t *offset);
uint8_t jfw_standalone_class(uint8_t category, uint8_t attachment);
#endif
