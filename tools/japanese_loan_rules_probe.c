/* Exercise the spelling rules without linking either word list. */
#include <stdio.h>
#include "reloq_japanese_loan_rules.h"

int main(int argc, char **argv)
{
    if (argc > 2 || (argc == 2 && strcmp(argv[1], "--adapted"))) return 2;
    char word[32];
    while (scanf("%31s", word) == 1) {
        uint8_t morae[26];
        int16_t n, accent;
        char *plus = strchr(word, '+');
        int split = 0;
        if (plus) {
            if (plus == word || strchr(plus+1, '+')) return 2;
            split = (int)(plus - word);
            memmove(plus, plus+1, strlen(plus));
        }
        if (!jp_loan_spelling(word, (int)strlen(word), split, morae, &n, &accent)) {
            puts("1");
            continue;
        }
        if (argc == 2)
            accent = (int16_t)jp_adapted_accent(word, (int)strlen(word), morae, n);
        if (n < 1 || n > 9 || accent < 0 || accent > n) return 1;
        printf("0 %d %d ", n, accent);
        for (int i = 0; i < n; ++i) printf("%02x", morae[i]);
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
