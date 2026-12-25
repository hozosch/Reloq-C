/* Compile twice. The released planner supplies the expected byte stream,
 * and the candidate checks every decision against that stream. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "jprom.h"
#include "dictsearch.h"
#include "intonphrase.h"
#ifndef REFERENCE
#include "reloq_japanese_phrase.h"
#endif

static unsigned checks, left, right, variant, mode;
static const char *phase;

static void check(int value)
{
    assert(value >= -1 && value <= 255);
#ifdef REFERENCE
    if (putchar(value & 255) == EOF) abort();
#else
    int expected = getchar();
    if (expected != (value & 255)) {
        fprintf(stderr, "%s #%u at %u,%u variant %u mode %u: expected %d, got %d\n",
                phase, checks, left, right, variant, mode, expected, value);
        exit(1);
    }
#endif
    ++checks;
}

static void check_groups(void)
{
    _Alignas(void *) static uint8_t ip[IP_ROOM];
    _Alignas(int32_t) uint8_t rows[6][PT_ROW_SIZE] = {{0}};
    void *table = rows[0];
    memcpy(IP_P(ip, IP_TABLE_AT), &table, sizeof table);
    for (unsigned i = 0; i < 5; ++i)
        PT_NEXT_SET(rows[i], rows[i+1]);

    phase = "breath groups";
    static const unsigned breaks[] = {0, 1, 4, 10, 11, 20};
    /* Vary both boundary levels, group length, pitch state and final
     * punctuation. Include a small tsu followed by a nonempty phrase. */
    for (left = 0; left < 6; ++left)
        for (right = 0; right < 6; ++right)
            for (variant = 0; variant < 32; ++variant)
                for (mode = 0; mode < 4; ++mode) {
                    for (unsigned i = 0; i < 6; ++i) {
                        rows[i][PT_STATE] = (uint8_t)((i * 3 + variant) % 32);
                        rows[i][PT_KIND] = (i == 5 && (mode & 1)) ? 3 : 1;
                        rows[i][PT_MORAS] = i == 0 ? 1 : (i == 2 ? variant : 6);
                        rows[i][PT_GROUP] = i == 0 ? breaks[left] : (i == 3 ? breaks[right] : 0);
                        rows[i][PT_KANA] = i == 0 && (mode & 2) ? 0xfd : 0x11;
                    }
                    ip_RegroupPhrases(ip);
                    for (unsigned i = 0; i < 6; ++i) {
                        check(rows[i][PT_GROUP]);
                        check(rows[i][PT_KIND]);
                    }
                }
#ifndef REFERENCE
    /* An isolated sokuon at the tail used to restart the same run forever.
     * Exercise both a single-row chain and the tail of a longer chain. */
    for (unsigned i = 0; i < 6; ++i) {
        rows[i][PT_GROUP] = 20;
        rows[i][PT_MORAS] = 1;
        rows[i][PT_KANA] = i == 5 ? 0xfd : 0x11;
    }
    ip_RegroupPhrases(ip);
    for (unsigned i = 0; i < 6; ++i) assert(rows[i][PT_GROUP] == 20);
    table = rows[5];
    memcpy(IP_P(ip, IP_TABLE_AT), &table, sizeof table);
    for (unsigned i = 0; i < 6; ++i) {
        rows[5][PT_GROUP] = breaks[i];
        ip_RegroupPhrases(ip);
        assert(rows[5][PT_GROUP] == breaks[i]);
    }
#endif
}

static void check_phrases(void)
{
    check_groups();
    phase = "phrase boundaries";
    for (left = 0; left < 180; ++left) {
        uint8_t entry[DS_ENTRY_SIZE] = {0};
        entry[DE_POS] = (uint8_t)left;
        for (right = 0; right < 4; ++right) {
            check(dm_GetTGAt((uint8_t)left)[right]);
            check(dm_GetTGAt2((uint8_t)left, (uint8_t)right));
        }
        check(jp_IsHead(NULL, entry));
        check(jp_IsContinuable(NULL, entry));
        for (right = 0; right < 256; ++right) {
            entry[DE_ATTR2] = (uint8_t)right;
            check(jp_IsEnd(NULL, entry));
        }
    }
    phase = "attachment";
    for (left = 0; left < 115; ++left) {
#ifdef REFERENCE
        check(dm_GetPhraseDataPtr()[0x1c8 + left]);
        check(dm_GetPhraseDataPtr()[0x23b + left]);
#else
        check(jp_compound_link(left));
        check(jp_links_modifier(left));
#endif
    }
    phase = "break weight";
    for (left = 0; left < 256; ++left) {
        for (right = 0; right < 4; ++right) {
#ifdef REFERENCE
            static const int scale[] = {3,5,6,5};
            int score = dm_GetPhraseDataPtr()[0x2ae + (left & 31)] * scale[right];
            check(score ? score : 1);
#else
            check(jp_break_weight(left, right, 0));
#endif
        }
    }
    phase = "dictionary references";
    for (left = 0; left < 46 * 6; ++left) check(dm_GetKakariAt(left));
    for (left = 0; left < 38 * 14; ++left) check(dm_GetPenaltyAt(left));
    for (left = 0; left < 187 * 14; ++left) check(dm_GetPhrVectorAt(left));
}

static void compare(const uint8_t *lt, const uint8_t *rt)
{
    static const uint8_t cases[][4] = {
        {0,0,0,0}, {0xff,0xff,0xff,0xff}, {0x40,4,0,1},
        {0,1,0x40,0x40}, {0x10,0x40,0x80,4}, {0,0xc0,0,0x41},
        {0x38,0x3e,0x18,0x88}, {0xab,0x21,0xc0,0x81}
    };
    for (variant = 0; variant < sizeof cases / sizeof *cases; ++variant)
        for (mode = 0; mode <= 1; ++mode)
            check(jp_JrtJrtCheck(NULL, lt, rt, cases[variant], cases[variant]+2, mode));
}

int main(void)
{
    check_phrases();
    unsigned previous = checks;
#ifndef REFERENCE
    for (unsigned i = JP_CLASS_COUNT; i < 256; ++i)
        for (unsigned j = 0; j < 4; ++j)
            assert(dm_GetTGAt2((uint8_t)i, (uint8_t)j) == 0);
#endif
    /* In addition to the dictionary classes, try an empty mask, every
     * single feature and every pair in both positions. */
    uint8_t groups[180 + 1 + 32 + 496][4] = {{0}};
    for (unsigned i = 0; i < 180; ++i)
        memcpy(groups[i], dm_GetTGAt((uint8_t)i), 4);
    unsigned count = 181;
    for (unsigned i = 0; i < 32; ++i)
        for (unsigned j = i; j < 32; ++j) {
            groups[count][i/8] |= (uint8_t)(1u << (i%8));
            groups[count][j/8] |= (uint8_t)(1u << (j%8));
            ++count;
        }
    phase = "connection";
    for (left = 0; left < count; ++left)
        for (right = 0; right < count; ++right)
            compare(groups[left], groups[right]);
#ifndef REFERENCE
    assert(getchar() == EOF && !ferror(stdin));
    printf("%u Japanese connection costs, %u boundary, attachment and dictionary checks OK\n",
           checks - previous, previous);
#else
    (void)previous;
#endif
    return 0;
}
