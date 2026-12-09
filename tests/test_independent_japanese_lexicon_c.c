/* Memory-safety checks for malformed experimental Japanese lexicon buffers. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "independent_japanese_lexicon.h"

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "Japanese lexicon C check failed at %d\n", __LINE__); \
    return 1; \
} } while (0)

static void put32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8);
    p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}

int main(void)
{
    enum { HEADER = 68, KEYS = 3, ROWS = 4, RECORDS = HEADER + KEYS * 12,
           POOL = RECORDS + ROWS * 56 };
    static const char pool[] = "\0a\0橋\0箸\0ハシ\0" "1/2\0" "2/2\0";
    enum { A = 1, HASHI_BRIDGE = 3, HASHI_CHOPSTICKS = 7,
           READING = 11, ACCENT_ONE = 18, ACCENT_TWO = 22 };
    uint8_t bytes[POOL + sizeof pool], saved[sizeof bytes];
    ReloqJapaneseLexicon dict;
    ReloqJapaneseLexiconRange range;
    ReloqJapaneseLexiconRow row;
    memset(bytes, 0, sizeof bytes);
    memcpy(bytes, "RJPDICT1", 8);
    put32(bytes + 8, 1);
    put32(bytes + 12, KEYS);
    put32(bytes + 16, ROWS);
    put32(bytes + 20, HEADER);
    put32(bytes + 24, RECORDS);
    put32(bytes + 28, POOL);
    put32(bytes + 32, (uint32_t)sizeof bytes);
    put32(bytes + HEADER, A);
    put32(bytes + HEADER + 4, 0);
    put32(bytes + HEADER + 8, 1);
    put32(bytes + HEADER + 12, HASHI_BRIDGE);
    put32(bytes + HEADER + 16, 1);
    put32(bytes + HEADER + 20, 2);
    put32(bytes + HEADER + 24, HASHI_CHOPSTICKS);
    put32(bytes + HEADER + 28, 3);
    put32(bytes + HEADER + 32, 1);
    for (unsigned i = 0; i < ROWS; ++i) {
        put32(bytes + RECORDS + i * 56 + 10 * 4, READING);
        put32(bytes + RECORDS + i * 56 + 12 * 4, i == 2 ? ACCENT_TWO : ACCENT_ONE);
    }
    memcpy(bytes + POOL, pool, sizeof pool);
    CHECK(reloq_jp_lexicon_init(&dict, bytes, sizeof bytes));
    CHECK(dict.keys == KEYS && dict.records == ROWS);
    CHECK(reloq_jp_lexicon_find(&dict, "橋", strlen("橋"), &range));
    CHECK(range.count == 2);
    CHECK(reloq_jp_lexicon_row(&dict, range, 0, &row));
    CHECK(!strcmp(row.field[10], "ハシ") && !strcmp(row.field[12], "1/2"));
    CHECK(reloq_jp_lexicon_row(&dict, range, 1, &row));
    CHECK(!strcmp(row.field[12], "2/2"));
    CHECK(!reloq_jp_lexicon_row(&dict, range, 2, &row));
    CHECK(!reloq_jp_lexicon_find(&dict, "橋x", strlen("橋x"), &range));
    CHECK(!reloq_jp_lexicon_find(&dict, NULL, 1, &range));
    for (size_t size = 0; size < sizeof bytes; ++size)
        CHECK(!reloq_jp_lexicon_init(&dict, bytes, size));
    memcpy(saved, bytes, sizeof bytes);
    for (size_t i = 0; i < sizeof bytes; ++i) {
        bytes[i] ^= 0x80;
        if (reloq_jp_lexicon_init(&dict, bytes, sizeof bytes)) {
            if (reloq_jp_lexicon_find(&dict, "橋", strlen("橋"), &range))
                (void)reloq_jp_lexicon_row(&dict, range, 0, &row);
        }
        memcpy(bytes, saved, sizeof bytes);
    }
    puts("Independent Japanese lexicon: truncated and single-byte corruptions passed");
    return 0;
}
