#ifndef RELOQ_PACKED_SET_H
#define RELOQ_PACKED_SET_H

#include <stddef.h>
#include <stdint.h>
#include <string.h>

/* Search a sorted sequence of zero-terminated byte strings without allocating
 * an index or changing the strings. search_bytes is the span used to choose
 * probe positions; the final probed string may terminate beyond that span.
 * The backing store must contain a complete string at every probed position.
 * Bytes compare unsigned, as required by strcmp. */
static inline int reloq_packed_set_contains(const uint8_t *store,
                                           size_t search_bytes,
                                           const uint8_t *key)
{
    size_t lower = 0, upper = search_bytes, previous = SIZE_MAX;

    while (lower < upper) {
        /* Probe the entry after the preceding terminator, including the case
         * where the midpoint itself is a terminator. */
        size_t start = lower + (upper - lower - 1) / 2 + 1;
        while (start && store[start - 1] != 0)
            --start;
        if (start == previous)
            return 0;
        previous = start;

        const uint8_t *entry = store + start;
        int order;
        if (*key != *entry)
            order = *key < *entry ? -1 : 1;
        else if (*key == 0)
            order = 0;
        else
            order = strcmp((const char *)key + 1, (const char *)entry + 1);

        if (order == 0)
            return 1;
        if (order < 0) {
            upper = start;
        } else {
            while (*entry != 0)
                ++entry;
            lower = (size_t)(entry - store) + 1;
        }
    }
    return 0;
}

#endif
