/* Exercise the spelling rules without linking either word list. */
#include <stdio.h>
#include "reloq_japanese_loan_rules.h"

int main(void)
{
    char word[32];
    while (scanf("%31s", word) == 1) {
        uint8_t morae[26];
        int16_t n, accent;
        if (!jp_loan_from_letters(word, (int)strlen(word), morae, &n, &accent)) {
            puts("1");
            continue;
        }
        if (n < 1 || n > 9 || accent < 0 || accent > n) return 1;
        printf("0 %d %d ", n, accent);
        for (int i = 0; i < n; ++i) printf("%02x", morae[i]);
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
