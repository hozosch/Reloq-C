/* Compile independently with the release and the candidate. Exercise
 * individual readers even when normal speech skips an annotation. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "jprom.h"
#include "prosctrl.h"

static void symbols(const char *text)
{
    uint32_t cur_len = 99, bool_len = 99;
    int cur = mr_isCurrencySymbol(NULL, text, &cur_len);
    int boolean = mr_isBoolSymbol(NULL, text, &bool_len);
    assert(cur == mr_isCurrencySymbol(NULL, text, NULL));
    assert(boolean == mr_isBoolSymbol(NULL, text, NULL));
    printf("S %d %u %d %u %d%d%d%d%d%d%d%d%d\n", cur, cur_len, boolean, bool_len,
           mr_isCurrencyPunct(NULL, text), mr_isDecimalPoint(NULL, text),
           mr_isParenthesis(NULL, text), mr_isTimeDelimiter(NULL, text),
           mr_isPlusMinusSymbol(NULL, text), mr_isDayOfWeek(NULL, text),
           mr_isRangeSymbol(NULL, text), mr_isDateSeparator(NULL, text),
           mr_isTelSymbol(NULL, text));
}

static void annotation(const char *text)
{
    const char *arg = NULL, *after = NULL;
    int type = tn_getAnnoType(NULL, text, &arg, &after);
    printf("A %d %td %td\n", type, arg ? arg - text : -1, after ? after - text : -1);
}

static void readers(void)
{
    for (unsigned i = 0; i < 65536; ++i) {
        char text[] = {(char)(i >> 8), (char)i, 0};
        symbols(text);
    }
    /* Every uppercase triplet, every combination of character widths,
     * and a following digit that must remain for the number parser. */
    for (unsigned abc = 0; abc < 26*26*26; ++abc) {
        for (unsigned widths = 0; widths < 8; ++widths) {
            char text[8];
            unsigned n = 0, letters = abc;
            for (unsigned i = 0; i < 3; ++i) {
                unsigned value = letters % 26;
                letters /= 26;
                if (widths & (1u << i)) {
                    text[n++] = (char)0x82;
                    text[n++] = (char)(0x60 + value);
                } else text[n++] = (char)('A' + value);
            }
            text[n++] = '7';
            text[n] = 0;
            symbols(text);
        }
    }
    const char *edges[] = {"true", "false", "true1", "false1", "True", "TRUE",
        "fals", "tru", "jpy", "USd", "\x82\x69\x82\x6f\x82", "US", "\x81"};
    for (size_t i = 0; i < sizeof edges / sizeof *edges; ++i) symbols(edges[i]);
    const char *names[] = {"", "card", "ord", "tel", "telpunc", "time", "cur", "bool",
        "Tel", "telephone", "telp", "date", "datey", "datem", "dated", "dateymd",
        "dateydm", "datemdy", "datedmy", "datemyd", "datedym", "datemd", "datedm",
        "datemy", "dateym", "dateyd", "datedy", "dateyyy", "timeX", "x", "1"};
    const char *args[] = {"[]", "[123]x", "[\x81\x5d]", "[[1]]", "[123", "", "  [1]"};
    for (size_t i = 0; i < sizeof names / sizeof *names; ++i) {
        for (size_t j = 0; j < sizeof args / sizeof *args; ++j) {
            char text[40];
            snprintf(text, sizeof text, "%s%s", names[i], args[j]);
            annotation(text);
        }
    }
#ifndef REFERENCE
    const char *arg = NULL, *after = NULL;
    assert(tn_getAnnoType(NULL, "card[\x81", &arg, &after) == -1);
    assert(!arg && !after);
#endif
}

static void user_words(void)
{
    char *readings[] = {"\x82\xa9", "\x83\x4a^\x83\x69", "\x83\x4c\x83\x83\x81\x5b"};
    for (int pos = -1; pos <= 4; ++pos) {
        for (unsigned i = 0; i < sizeof readings / sizeof *readings; ++i) {
            UserDictData data = {0};
            RomUserDict dictionary = {0};
            int ok = rud_makeUserDictData(&dictionary, &data, 4, readings[i], pos);
            assert(ok == (pos >= 0 && pos <= 3));
#ifdef REFERENCE
            /* The verbal noun uses POS 1. Its unmarked second byte
             * cannot enable the join flag. See the connection probe. */
            if (pos == 3) {
                data.attr &= 0x58;
                data.attr2 &= 0xef;
            }
#endif
            printf("U %d %d %d %d %d %d %d", ok, data.chars, data.pos, data.attr,
                   data.attr2, data.accent, data.kanaLen);
            for (unsigned j = 0; j < data.kanaLen; ++j) printf(" %d", data.kana[j]);
            putchar('\n');
        }
    }
}

static void prosody(void)
{
    _Alignas(void *) uint8_t ap[AP_ROOM] = {0};
    _Alignas(int16_t) uint8_t mo[MO_SIZE] = {0};
    uint8_t *ptr = mo;
    memcpy(ap + AP_MORA_AT, &ptr, sizeof ptr);
    ap[AP_MORA_N] = 1;
    ap[AP_HEAD] = 1;
    for (unsigned pair = 0; pair < 65536; ++pair) {
        mo[MO_CODE] = (uint8_t)(pair >> 8);
        mo[MO_CODE + 1] = (uint8_t)pair;
        for (int count = (pair & 255) ? 2 : 1; count <= 2; ++count) {
            ap[AP_LEN] = mo[MO_CODES] = (uint8_t)count;
            int32_t at = 0;
            char word[64] = {0}, out[512] = {0};
            uint32_t n = 0;
            int rc = pc_WriteGokiInfo(NULL, ap, 0, count == 1 ? 5 : 0,
                                      &at, word, out, sizeof out, &n);
            assert(rc == 0 && n == strlen(out) && at == count);
            printf("P %u %s %s\n", n, word, out);
        }
    }
    for (int16_t i = -7; i <= 11; ++i) {
        memcpy(mo + MO_KIND, &i, sizeof i);
        for (int kind = 0; kind <= 7; ++kind) {
            const char *name = NULL;
            int32_t m = 0, first, upto, pos;
            int rc = pc_GetGokiInfoToWrite(NULL, ap, &m, &first, &upto, &pos, &name, 0, kind);
            printf("L %d %d %s\n", rc, pos, name);
        }
    }
}

void probe_japanese_tokens(void)
{
    readers();
    user_words();
    prosody();
}
