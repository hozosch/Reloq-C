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

/* Compare actual decisions rather than preserving unused storage bits.
 * Cover all attachment classes, category overrides and compound flags.
 * Each incoming field has both single-bit and combined matches. */
static void check_outgoing(void)
{
    const uint8_t categories[] = {0, 28, 76, 80, 81, 82, 83, 84, 85, 86, 87, 112};
    const uint8_t groups[] = {0, 22, 30, 76, 85, 89, 90};
    for (left = 1; left <= 46; ++left) {
        for (variant = 0; variant < sizeof categories; ++variant) {
            uint8_t kind = categories[variant], out[6] = {0};
            phase = "lookahead targets";
#ifdef REFERENCE
            for (unsigned j = 0; j < 6; ++j) out[j] = dm_GetKakariAt((left-1)*6+j);
            uint8_t plain[6], zero = 0;
            memcpy(plain, out, sizeof out);
            ta_ExtKkrForLink(NULL, plain, kind, &zero);
            check(plain[0]);
#else
            check(jp_attachment_targets(left));
#endif
            phase = "outgoing connection";
            for (uint8_t flag = 0; flag <= 1; ++flag) {
#ifdef REFERENCE
                for (unsigned j = 0; j < 6; ++j) out[j] = dm_GetKakariAt((left-1)*6+j);
                ptb_ExtKKRPhrase(NULL, out, kind, &flag);
#else
                jp_outgoing_link(out, left | 0xc0, kind, flag);
#endif
                if (kind == 28) out[2] |= 0x80;
                check(out[0]);
                for (right = 0; right < 256; ++right)
                    for (mode = 0; mode < 4; ++mode) {
                        uint8_t in[4] = {right, right * 79, right >> 1, (mode & 2) << 5};
                        check(ip_PhraseParsing(NULL, out, in, groups[right % sizeof groups], mode & 1));
                    }
            }
        }
    }
}

static void check_links(void)
{
    phase = "breath boundary";
    for (left = 0; left < 256; ++left)
        for (right = 0; right < 256; ++right)
            for (mode = 0; mode < 3; ++mode) {
                uint8_t st[3] = {left, right, 7};
                check(ip_CheckBreathGroup(NULL, st, NULL, mode));
                for (int i = 0; i < 3; ++i) check(st[i]);
            }

    phase = "phrase link";
    static const uint8_t groups[] = {0, 1, 22, 25, 26, 68, 69, 76, 77, 81, 85, 86, 87, 88, 89, 90};
    for (left = 0; left < 256; ++left)
        for (right = 0; right < 256; ++right)
            for (variant = 0; variant < sizeof groups; ++variant)
                for (mode = 0; mode < 2; ++mode) {
                    uint8_t l[] = {left, right, variant * 17, (right & 1) ? 0 : left};
                    uint8_t r[] = {right, right * 79 + variant, left >> 1, 0x40};
                    check(ip_PhraseParsing(NULL, l, r, groups[variant], mode));
                    check(r[0]);
                }

    /* Every chain of 1..6 phrases over the five ordinary and terminal
     * classes. Give the candidate dirty storage as after a prior request. */
    _Alignas(void *) static uint8_t ip[IP_ROOM];
    _Alignas(int32_t) uint8_t rows[6][PT_ROW_SIZE];
    void *table = rows[0];
    memcpy(IP_P(ip, IP_TABLE_AT), &table, sizeof table);
    phase = "phrase states";
    for (left = 1, right = 5; left <= 6; ++left, right *= 5)
        for (variant = 0; variant < right; ++variant) {
            unsigned kinds = variant;
            memset(rows, 0, sizeof rows);
            for (unsigned i = 0; i < left; ++i) {
                uint8_t *p = rows[i];
                if (i + 1 < left) PT_NEXT_SET(p, rows[i+1]);
                p[PT_KIND] = kinds % 5;
                kinds /= 5;
                p[PT_GROUP] = groups[(variant + i) % sizeof groups];
                for (int j = 0; j < 4; ++j) {
                    p[PT_LEFT+j] = variant + i * 17 + j;
                    p[PT_RIGHT+j] = variant * 29 + i + j * 7;
                }
#ifndef REFERENCE
                memset(p + PT_STATE, 0x81, 3);
#endif
            }
            ip_SetPhraseState(ip);
            for (unsigned i = 0; i < left; ++i) {
                for (int j = 0; j < 3; ++j) check(rows[i][PT_STATE+j]);
                check(rows[i][PT_LEFT]);
            }
        }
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
    check_links();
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
    check_outgoing();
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
