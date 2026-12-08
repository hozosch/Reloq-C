#include "reloq_packed_set.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr, "packed-set check failed at line %d\n", __LINE__); \
        return 1; \
    } \
} while (0)

static int order(const void *left, const void *right)
{
    return strcmp((const char *)left, (const char *)right);
}

static unsigned random_value(void)
{
    static unsigned state = 0x9341u;
    state = state * 1664525u + 1013904223u;
    return state;
}

int main(void)
{
    static const uint8_t examples[] = {
        'a', 0, 'a', 'a', 0, 'a', 'b', 0, 'b', 0,
        0x7f, 0, 0x80, 0, 0xff, 0, 0
    };
    static const uint8_t *present[] = {
        (const uint8_t *)"a", (const uint8_t *)"aa", (const uint8_t *)"ab",
        (const uint8_t *)"b", (const uint8_t *)"\x7f",
        (const uint8_t *)"\x80", (const uint8_t *)"\xff"
    };
    static const uint8_t *missing[] = {
        (const uint8_t *)"aaa", (const uint8_t *)"ac",
        (const uint8_t *)"ba", (const uint8_t *)"\x81"
    };
    size_t checks = 0;
    for (size_t i = 0; i < sizeof present / sizeof *present; ++i) {
        CHECK(reloq_packed_set_contains(examples, sizeof examples - 1, present[i]));
        ++checks;
    }
    for (size_t i = 0; i < sizeof missing / sizeof *missing; ++i) {
        CHECK(!reloq_packed_set_contains(examples, sizeof examples - 1, missing[i]));
        ++checks;
    }
    CHECK(!reloq_packed_set_contains(examples, 0, (const uint8_t *)"a"));
    ++checks;

    /* A search span may stop within the last entry; the backing store still
     * contains that entry's terminator. This occurs in real language data. */
    static const uint8_t clipped_span[] = "ant\0bee\0zebra\0";
    CHECK(reloq_packed_set_contains(clipped_span, 10, (const uint8_t *)"zebra"));
    CHECK(!reloq_packed_set_contains(clipped_span, 10, (const uint8_t *)"zebras"));
    checks += 2;

    /* Independent linear membership is the oracle for generated sorted sets.
     * Include duplicate keys, shared prefixes, varied lengths and high bytes. */
    for (unsigned round = 0; round < 300; ++round) {
        uint8_t keys[32][12] = {{0}};
        uint8_t packed[512] = {0};
        size_t used = 0;
        unsigned count = 1 + random_value() % 32;
        for (unsigned i = 0; i < count; ++i) {
            unsigned length = 1 + random_value() % 10;
            for (unsigned j = 0; j < length; ++j)
                keys[i][j] = (uint8_t)(1 + random_value() % 255);
            keys[i][length] = 0;
        }
        qsort(keys, count, sizeof keys[0], order);
        for (unsigned i = 0; i < count; ++i) {
            size_t length = strlen((const char *)keys[i]) + 1;
            CHECK(used + length < sizeof packed);
            memcpy(packed + used, keys[i], length);
            used += length;
        }
        for (unsigned probe = 0; probe < count * 2; ++probe) {
            uint8_t key[12] = {0};
            if (probe < count) {
                memcpy(key, keys[probe], sizeof key);
            } else {
                unsigned length = 1 + random_value() % 10;
                for (unsigned j = 0; j < length; ++j)
                    key[j] = (uint8_t)(1 + random_value() % 255);
            }
            int expected = 0;
            for (unsigned i = 0; i < count; ++i)
                if (!strcmp((const char *)key, (const char *)keys[i]))
                    expected = 1;
            CHECK(reloq_packed_set_contains(packed, used, key) == expected);
            ++checks;
        }
    }
    printf("Packed sets: %zu independent membership and boundary checks passed\n", checks);
    return 0;
}
