/* Compare ordered matches, grammar, morae, flags and input positions.
 * Only dictionary offsets are private to each implementation. */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "jprom.h"
#include "dictsearch.h"
#include "inputchar.h"

static int run(const char *text, char mode, int bit, int start, int slot)
{
    _Alignas(8) static uint8_t d[DS_ROOM], input[IC_ROOM];
    uint8_t *raw = input;
    memcpy(d + DS_INPUTCHAR, &raw, sizeof raw);
    memset(input, 0, sizeof input);
    memset(d + DS_FZK, 0, DS_FZK_N * DS_FZK_SIZE);
    int end = start;
    for (; *text; text += 4) {
        unsigned key;
        if (end >= IC_TEXT_N - 1 || sscanf(text, "%4x", &key) != 1) return 1;
        input[IC_TEXT + 2*end] = key >> 8;
        input[IC_TEXT + 2*end + 1] = key & 255;
        if (key >= 0x829f && key <= 0x82f1)
            *(int32_t *)(input + IC_KIND + 4*end) = KIND_HIRAGANA;
        *(int16_t *)(input + IC_OFFSET + 2*end) = 7 + 2*end;
        ++end;
    }
    *(int16_t *)(input + IC_COUNT) = end;
    if (mode == 'P') {
        int count = ds_LookupFuncWordDict(d, slot, start);
        if (count < 0 || slot + count > DS_ENTRY_N) return 4;
        for (int j = slot; j < slot + count; ++j) {
            const uint8_t *e = d + DS_ENTRY + j * DS_ENTRY_SIZE;
            printf("%u,%u,%u:", e[DE_POS], e[DE_CHARS], e[DE_HIRAGANA]);
            if (e[DE_KANALEN] > 8) return 5;
            for (int i = 0; i < e[DE_KANALEN]; ++i) printf("%02x", e[DE_KANA + i]);
            putchar(' ');
        }
        putchar('\n');
        return 0;
    }
    uint8_t vector[14];
    memset(vector, bit == -1 ? 255 : 0, sizeof vector);
    if (bit >= 0 && bit < 112) vector[bit / 8] = 128 >> (bit % 8);
    int reverse = mode == 'R';
    const uint8_t *data = reverse ? dm_GetFuncDict() : dm_GetFuncDictEx();
    int hits = reverse ? ds_FzkSearchUnknown(d, vector, start, slot, data, 0) :
        ds_SearchFuncWordDict(d, vector, start, slot, data, mode == 'S');
    if (hits < 0 || slot + hits > DS_FZK_N) return 2;
    for (int j = slot; j < slot + hits; ++j) {
        const uint8_t *row = DS_FZK_P(d, j, 0);
        const uint8_t *r = data + DS_FZK_S16(d, j, PF_AT);
        printf("%d,%d,%d,%d,%d,%d:", row[FZ_CHARS], row[FZ_HIRAGANA],
               DS_FZK_S16(d, j, FZ_KEY), DS_FZK_S16(d, j, FZ_AT),
               DS_FZK_S16(d, j, FZ_OFFSET), row[FZ_FLAGS]);
        if (r[0] < 6 || r[0] > 14) printf("invalid-%u", r[0]);
        else for (unsigned i = 1; i < r[0]; ++i) printf("%02x", r[i]);
        putchar(' ');
    }
    putchar('\n');
    return 0;
}

int main(void)
{
    char text[512], mode;
    int bit, start, slot;
    while (scanf(" %c %d %d %d %511s", &mode, &bit, &start, &slot, text) == 5) {
        if (start < 0 || start > 20 || slot < 0 || slot > DS_FZK_N) return 3;
        int result = run(text, mode, bit, start, slot);
        if (result) return result;
    }
    return ferror(stdin) || ferror(stdout);
}
