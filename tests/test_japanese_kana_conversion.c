/* Check Japanese user-reading kana conversion against independent Unicode/JIS
 * mappings, including the deliberately retained compatibility exceptions. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "jprom.h"
#include "reloq_japanese_encoding.h"

static uint16_t expected_katakana(uint16_t hiragana)
{
    /* Historical wi/we are pronounced like modern i/e. Small wa is kept
     * unchanged for compatibility with the earlier converter. */
    if (hiragana == 0x308e) return hiragana;
    if (hiragana == 0x3090) return 0x30a4;
    if (hiragana == 0x3091) return 0x30a8;
    return (uint16_t)(hiragana + 0x60);
}

int main(void)
{
    unsigned int first, second;
    for (first = 0; first < 256; ++first) {
        for (second = 0; second < 256; ++second) {
            uint8_t in[4] = {(uint8_t)first, (uint8_t)second, 0, 0};
            uint8_t out[8], expected[4] = {0, 0, 0, 0};
            memset(out, 0x7d, sizeof out);
            if (first != 0) {
                expected[0] = (uint8_t)first;
                expected[1] = (uint8_t)second;
                if (first == 0x82 && second >= 0x9f && second <= 0xf1) {
                    uint16_t cp = reloq_jp_sjis_pair_to_unicode((uint8_t)first,
                                                               (uint8_t)second);
                    uint16_t mapped;
                    if (cp < 0x3041 || cp > 0x3093) {
                        fprintf(stderr, "Invalid JIS hiragana mapping %02x%02x\n", first, second);
                        return 1;
                    }
                    mapped = reloq_jp_unicode_to_sjis(expected_katakana(cp), 0);
                    if (mapped < 0x100) return 1;
                    expected[0] = (uint8_t)(mapped >> 8);
                    expected[1] = (uint8_t)mapped;
                }
            }
            ju_Hiragana2Katakana(in, out);
            if (memcmp(out, expected, strlen((const char *)expected) + 1) != 0) {
                fprintf(stderr, "Kana conversion mismatch for %02x %02x\n", first, second);
                return 1;
            }
        }
    }
    {
        /* In-place conversion and mixed ASCII, kanji and hiragana text. */
        uint8_t mixed[] = { 'A', 0x93,0xfa, 0x82,0xd0, 0x82,0xe7,
                            0x82,0xea, 0x82,0xc8, '!', 0 };
        const uint8_t expected[] = { 'A', 0x93,0xfa, 0x83,0x71, 0x83,0x89,
                                     0x83,0x8c, 0x83,0x69, '!', 0 };
        ju_Hiragana2Katakana(mixed, mixed);
        if (memcmp(mixed, expected, sizeof mixed) != 0) {
            fputs("Mixed and in-place kana conversion failed\n", stderr);
            return 1;
        }
    }
    {
        /* This input has no storage beyond its terminating NUL. */
        const uint8_t incomplete[] = {0x82, 0};
        uint8_t out[4] = {0};
        ju_Hiragana2Katakana(incomplete, out);
        if (out[0] != 0x82 || out[1] != 0) {
            fputs("Incomplete kana lead byte was not safely preserved\n", stderr);
            return 1;
        }
    }
    puts("Japanese kana conversion: 65,536 byte pairs, mixed, in-place and incomplete input passed");
    return 0;
}
