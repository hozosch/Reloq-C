/* Offline comparison of isolated loanword candidates. No dictionary linked. */
#include <stdio.h>
#include "reloq_japanese_loan_rules.h"

int main(void)
{
    char word[18];
    unsigned count;
    while (scanf("%17s %u", word, &count) == 2) {
        uint16_t text[65] = {0};
        uint8_t morae[64];
        if (!count || count > 64) return 1;
        for (unsigned i = 0; i < count; ++i) {
            unsigned cp;
            if (scanf("%x", &cp) != 1 || cp > 0xffff || !cp) return 1;
            text[i] = (uint16_t)cp;
        }
        int16_t accent;
        int n = jp_loan_katakana(text, morae, 64, &accent);
        if (!n || accent) return 1;
        printf("%d %d ", jp_loan_accent(morae, n),
               jp_adapted_accent(word, (int)strlen(word), morae, n));
        for (int i = 0; i < n; ++i) printf("%02x", morae[i]);
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
