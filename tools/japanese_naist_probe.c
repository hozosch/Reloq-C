/* Offline NAIST pronunciation conversion. No lexical data are linked. */
#include <stdio.h>
#include "reloq_japanese_loan_rules.h"

int main(void)
{
    unsigned n;
    while (scanf("%u", &n) == 1) {
        uint16_t text[32] = {0};
        uint8_t morae[32];
        int16_t accent;
        if (!n || n >= 32) return 1;
        for (unsigned i = 0; i < n; ++i)
            if (scanf("%hx", &text[i]) != 1) return 2;
        int count = jp_loan_katakana(text, morae, 31, &accent);
        for (int i = 0; i < count; ++i) printf("%02x", morae[i]);
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
