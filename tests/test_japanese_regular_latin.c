/* Compile the original 2.4.2 converter only into this comparison executable.
 * Enumerate the complete supported lowercase grammar, including invented
 * spellings. No reference data or generated answers enter the new provider. */
#include <stdio.h>
#include <string.h>
#include "jprom.h"
#include "reloq_japanese_latin.h"

static unsigned total, nasals, expanded;

static int compare(uint8_t *word, int len)
{
    uint8_t kana[128], actual[8];
    int16_t expected_length = 0, expected_accent = 0, accent = 0;
    int n = jp_latin_morae(word, len, actual, &accent);
    if (!n) return 0;
    word[len] = word[len+1] = '#';
    word[len+2] = 0;
    if (ds_EngRulesConvert(NULL, word, kana, &dm_EngToRomanRule,
                           &dm_RomanToKanaRule, &expected_length, &expected_accent)
        || expected_length != n || n > 8 || memcmp(kana, actual, n)
        || expected_accent != accent) {
        fprintf(stderr, "Unexpected Japanese reading or accent for %s\n", word);
        return 1;
    }
    ++total;
    nasals += memchr(actual, 0xfe, n) != NULL;
    expanded += accent > 1;
    return 0;
}

static int generate(uint8_t *word, int pos, int remaining, int allow_n)
{
    if (!remaining) return compare(word, pos);
    for (const char *c = "bkmnprsdtz"; *c; ++c) {
        for (const char *v = "aiou"; *v; ++v) {
            word[pos] = *c;
            word[pos+1] = *v;
            if (generate(word, pos+2, remaining-1, allow_n)) return 1;
            if (allow_n) {
                word[pos+2] = 'n';
                if (generate(word, pos+3, remaining-1, allow_n)) return 1;
            }
        }
    }
    return 0;
}

int main(void)
{
    dm_EngRulesInit();
    uint8_t word[16];
    for (int i = 2; i <= 4; ++i)
        if (generate(word, 0, i, i < 4)) return 1;
    printf("%u regular Latin spellings matched, including %u with a nasal and %u with later stress\n",
           total, nasals, expanded);
    return total != 676568 || nasals != 78111 || expanded != 980;
}
