/* Test the number reader directly, including cases the ECI frontend
 * may have normalized before they reach the Japanese analyzer. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "jprom.h"
#include "numread.h"
#include "dictsearch.h"
#include "phrasebuf.h"
#include "txtanal.h"

static int character_classes(void)
{
    uint8_t input[IC_ROOM] = {0};
    for (unsigned i = 0; i <= 0xffff; ++i) {
        uint8_t pair[] = {(uint8_t)(i >> 8), (uint8_t)i, 0};
        int kanji = ju_IsKanjiNum((const char *)pair);
        memcpy(input + IC_TEXT, pair, 2);
        if (ic_IsKanjiNum(input, 0) != kanji) return 1;
        int digit = ds_IsZKNum(NULL, pair);
        int full = ds_IsZSNum(NULL, pair);
        int scale = ds_IsZKeta(NULL, pair);
        int symbol = ds_IsZSymb(NULL, pair);
        if (kanji || digit != -1 || full != -1 || scale != -1 || symbol != -1)
            printf("%04x %d %d %d %d %d\n", i, kanji, digit, full, scale, symbol);
    }
    return 0;
}

/* P = positional, S = serial. T supplies normalized number tokens.
 * J supplies the right side of a joined pair after an initial two.
 * R allows a different left digit before the range marker. */
static int number(char mode, const char *input, const uint8_t *counter)
{
    _Alignas(8) uint8_t nr[NR_ROOM] = {0};
    int16_t used[NR_READINGS_MOST] = {0};
    uint8_t *ss = NR_SUBSTR_AT(nr, NR_SUBSTR_HALF);
    int parts = 1;
    size_t count = strlen(input);
    if (!count || count >= SS_CODES_N) return 1;
    if (mode == 'J' || mode == 'R') {
        int left = 2;
        if (mode == 'R') {
            if (count < 2 || *input < '0' || *input > '9') return 1;
            left = *input++ - '0';
            --count;
        }
        SS_B8(ss, SS_COUNT) = 1;
        SS_B8(ss, SS_CODES) = (uint8_t)left;
        ss += NR_SUBSTR_SIZE;
        SS_B8(ss, SS_KIND) = 5;
        ss += NR_SUBSTR_SIZE;
        parts = 3;
    }
    for (size_t i = 0; i < count; ++i) {
        const char *alphabet = "0123456789abcdefghi";
        const char *match = strchr(alphabet, input[i]);
        if (!match) return 2;
        NR_DIGIT_AT(nr, i) = (uint8_t)(match - alphabet);
        SS_B8(ss, SS_CODES + i) = NR_DIGIT_AT(nr, i);
        SS_B8(ss, SS_MORE + i) = (uint8_t)(i + 1);
    }
    SS_B8(ss, SS_COUNT) = (uint8_t)count;
    SS_B8(ss, SS_MORE + count) = (uint8_t)count;
    if (mode == 'P' || mode == 'S') {
        SS_B8(ss, SS_KIND) = mode == 'S';
        SS_S16(ss, SS_TO) = (int16_t)(count - 1);
        nr_GenerateStdForm(nr, 1);
    }
    int last = nr_ApplySRule(nr, parts, used);
    if (last < 0 || last >= NR_READ_N) return 3;
    if (counter) {
        static _Alignas(8) uint8_t owner[TA_ROOM], dictionary[DS_ROOM];
        void *ptr = owner;
        memcpy(nr + NR_OWNER_AT, &ptr, sizeof ptr);
        ptr = dictionary;
        memcpy(owner + TA_DICTSEARCH_AT, &ptr, sizeof ptr);
        if (nr_ApplyJRule(nr, counter, 0, (int16_t)last, parts, used) != 1) return 5;
    }
    for (int i = 0; i <= last; ++i) {
        uint8_t *rd = NR_READ_AT(nr, i);
        if (used[i] < 0 || used[i] > RD_PAIR_N || RD_B8(rd, RD_COUNT) > RD_CODES_N)
            return 4;
        printf("%s%u:", i ? "|" : "", RD_B8(rd, RD_LEN));
        for (int j = 0; j < used[i]; ++j)
            printf("%d/%d,", RD_A_AT(rd,j), RD_B_AT(rd,j));
        putchar(':');
        for (unsigned j = 0; j < RD_B8(rd, RD_COUNT); ++j)
            printf("%02x", RD_B8(rd, RD_CODES + j));
    }
    putchar('\n');
    return 0;
}

/* A counter lookup may also return shorter matches and alternative
 * readings. Exercise every exact match with the full joining pass. */
static int counters(int count, char **contexts)
{
    static _Alignas(8) uint8_t input[IC_ROOM], search[DS_ROOM];
    void *ptr = input;
    memcpy(search + DS_INPUTCHAR, &ptr, sizeof ptr);
    for (int size; (size = getchar()) != EOF; ) {
        if (size == 0 || size > 32) return 1;
        memset(input, 0, sizeof input);
        if (fread(input + IC_TEXT + 2, 2, size, stdin) != (size_t)size) return 2;
        *(int16_t *)(input + IC_COUNT) = (int16_t)(size + 1);
        int matches = ds_JoSuusiSearch(search, 1);
        if (matches < 0 || matches > DS_REC_N) return 3;
        printf("matches %d\n", matches);
        for (int i = 0; i < matches; ++i) {
            uint8_t *record = search + DS_REC + i * DS_REC_SIZE;
            _Alignas(8) uint8_t phrase[WP_WORD + WP_WORD_SIZE] = {0};
            uint8_t *word = WW_SLOT(phrase, 0);
            if (record[2] > WW_KANA_N || record[3] > size) return 4;
            memcpy(word + WW_ACCENT, record, 2);
            word[WW_POS] = 0x7d;
            word[WW_KANALEN] = record[2];
            word[WW_CHARS] = record[3];
            memcpy(word + WW_KANA, record + 6, record[2]);
            printf("class %d %d ", *(int16_t *)record, record[3]);
            for (int j = 0; j < record[2]; ++j) printf("%02x", record[6+j]);
            putchar('\n');
            if (record[3] == size) {
                for (int j = 0; j < count; ++j) {
                    const char *example = contexts[j];
                    if (number(*example, example+1, phrase)) return 5;
                }
            }
        }
    }
    return ferror(stdin) || ferror(stdout);
}

int main(int argc, char **argv)
{
    if (argc == 2 && !strcmp(argv[1], "classes")) {
        return character_classes();
    }
    if (argc >= 3 && !strcmp(argv[1], "counters")) {
        return counters(argc-2, argv+2);
    }
    char line[64];
    while (fgets(line, sizeof line, stdin)) {
        line[strcspn(line, "\n")] = 0;
        int status = number(line[0], line + 1, NULL);
        if (status) {
            fprintf(stderr, "Invalid probe %s (%d)\n", line, status);
            return 1;
        }
    }
    return ferror(stdin) || ferror(stdout);
}
