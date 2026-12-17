/* Offline comparison of isolated loanword candidates. No dictionary linked. */
#include <stdio.h>
#include "reloq_japanese_loan_rules.h"

int main(void)
{
    char word[18];
    unsigned count;
    while (scanf("%17s %u", word, &count) == 2) {
        unsigned text[65] = {0};
        uint8_t morae[64];
        if (!count || count > 64) return 1;
        for (unsigned i = 0; i < count; ++i)
            if (scanf("%x", &text[i]) != 1) return 1;
        int n = 0;
        for (unsigned i = 0; i < count; ++i) {
            unsigned cp = text[i];
            if (cp == u'ー') {
                if (!n || morae[n-1] % 8 > 4) return 1;
                uint8_t previous = morae[n-1];
                morae[n++] = jp_length(previous % 8);
                continue;
            }
            if (cp < u'ァ' || cp > u'ヶ') return 1;
            unsigned index = cp - u'ァ' + (cp >= u'ム');
            if (jp_kana_letter(index) != cp) return 1;
            int small = jp_small_kana(text[i+1]);
            int joined = small >= 10 && small <= 17 ? jp_join_mora(index, small, 0) : -1;
            if (joined >= 0) ++i;
            morae[n++] = joined < 0 ? jp_plain_mora(index) : (uint8_t)joined;
        }
        printf("%d %d ", jp_loan_accent(morae, n),
               jp_adapted_accent(word, (int)strlen(word), morae, n));
        for (int i = 0; i < n; ++i) printf("%02x", morae[i]);
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
