/* Exercise the analyzer boundary and capacity of the candidate list. */
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "jprom.h"
#include "dictsearch.h"
#include "txtanal.h"

static uint8_t input[IC_ROOM], search[DS_ROOM], owner[TA_ROOM];

static void set_input(const char *text)
{
    int16_t n = (int16_t)strlen(text);
    memcpy(input + IC_COUNT, &n, sizeof n);
    for (int16_t i = 0; i < n; ++i) {
        uint8_t *p = input + IC_TEXT + 2*i;
        p[0] = 0x82;
        p[1] = (uint8_t)(text[i] + 0x20);
        int32_t kind = ic_GetCharType(input, i);
        assert(kind == KIND_LATIN);
        memcpy(input + IC_KIND + 4*i, &kind, sizeof kind);
    }
}

int main(void)
{
    uint8_t *in = input, *ta = owner;
    memcpy(search + DS_INPUTCHAR, &in, sizeof in);
    memcpy(search + DS_OWNER_AT, &ta, sizeof ta);
    unsigned letters = 0;
    for (unsigned pair = 0; pair <= 65535; ++pair) {
        input[IC_TEXT] = pair >> 8;
        input[IC_TEXT+1] = pair & 255;
        int kind = ic_GetCharType(input, 0);
        int latin = (pair >= 0x8260 && pair <= 0x8279) ||
                    (pair >= 0x8281 && pair <= 0x829a);
        assert(kind != KIND_ENGWORD && (kind == KIND_LATIN) == latin);
        letters += latin;
    }
    assert(letters == 52);
    set_input("channel");
    uint8_t *last = search + DS_ENTRY + (DS_ENTRY_N-1) * DS_ENTRY_SIZE;
    assert(ds_LookupEngWordDictFromText(search, DS_ENTRY_N-2, 0) == 2);
    assert(last[DE_KANALEN-DS_ENTRY_SIZE] == 3 && last[DE_KANALEN] == 4);
    assert(ds_LookupEngWordDictFromText(search, DS_ENTRY_N-1, 0) == 1);
    assert(last[DE_KANALEN] == 3);
    assert(ds_LookupEngWordDictFromText(search, DS_ENTRY_N, 0) == 0);
    set_input("misunderstanding");
    owner[TA_LONGWORDS] = TA_LONGWORD_N-1;
    assert(ds_LookupEngWordDictFromText(search, DS_ENTRY_N-1, 0) == 1);
    assert(last[DE_KANALEN] == 12 && last[DE_KANA] == TA_LONGWORD_N-1);
    assert(owner[TA_LONGWORDS] == TA_LONGWORD_N);
    assert(ds_LookupEngWordDictFromText(search, DS_ENTRY_N-1, 0) == 0);
    assert(owner[TA_LONGWORDS] == TA_LONGWORD_N);
    set_input("channel");
    assert(ds_LookupEngWordDictFromText(search, DS_ENTRY_N-2, 0) == 2);
    puts("65536 character kinds, ordered alternatives and long-word limits passed");
}
