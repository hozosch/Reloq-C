/* Compile twice, once against the pinned 2.4.2 source and once against the
 * candidate. Only the test process compares the two providers. */
#include <stdio.h>
#include <string.h>
#include "jprom.h"
#include "dictsearch.h"
#include "txtanal.h"

static int letter(int byte)
{
    static uint8_t input[0x10000], ds[DS_INPUTCHAR + sizeof(void *)];
    uint8_t *p = input;
    uint8_t entry[DS_ENTRY_SIZE] = {0};
    memcpy(ds + DS_INPUTCHAR, &p, sizeof p);
    input[IC_TEXT] = 0x82;
    input[IC_TEXT + 1] = (uint8_t)byte;
    ds_SetDummyRomanAlphabet(ds, 0, entry);
    if (!entry[DE_KANALEN] || entry[DE_KANALEN] > 4) return 1;
    return fwrite(entry, 1, sizeof entry, stdout) != sizeof entry;
}

int main(void)
{
    RomUserDict dictionary = {0};
    for (int i = 0; i < 26; ++i)
        if (letter(i + 0x60) || letter(i + 0x81)) return 1;
    for (int b = 0; b < 87; ++b) {
        if (b == 63) continue; /* reserved trail */
        for (int small = 0; small <= 17; ++small) {
            if (small == 8 || small == 9) continue;
            for (int u = 0; u <= 1; ++u) {
                int v = ds_ConvertYoonDict(NULL, b, small, u);
                if (fwrite(&v, sizeof v, 1, stdout) != 1) return 1;
            }
        }
    }

    char input[160];
    while (fgets(input, sizeof input, stdin)) {
        uint8_t out[32] = {0}, accent = 0;
        char clean[160];
        input[strcspn(input,"\n")] = 0;
        if (!rud_makeTransValue(&dictionary, input, &accent, clean, sizeof clean)) return 1;
        uint8_t normalized[160];
        ju_Hiragana2Katakana((const uint8_t *)clean, normalized);
        uint8_t n = rud_transKatakana2Yomi(&dictionary, (char *)normalized, out);
        if (n > 25) return 1;
        putchar(accent);
        putchar(n);
        fwrite(out, 1, n, stdout);
    }
#ifdef CHECK_BOUNDS
    uint8_t out[27];
    char reading[51];
    memset(out, 0x55, sizeof out);
    for (int i = 0; i < 25; ++i) {
        reading[2*i] = (char)0x83;
        reading[2*i + 1] = 0x41;
    }
    reading[50] = 0;
    if (rud_transKatakana2Yomi(&dictionary, reading, out) != 25 ||
        out[25] != 0x55 || out[26] != 0x55) return 1;
#endif
    return ferror(stdout) || ferror(stdin);
}
