/* Exercise the spelling rules without linking either word list. */
#include <stdio.h>
#include "reloq_japanese_loan_rules.h"

int main(int argc, char **argv)
{
    int literal = 0, adapted = 0, stem = 0;
    for (int i = 1; i < argc; ++i) {
        if (!strcmp(argv[i], "--literal")) literal = 1;
        else if (!strcmp(argv[i], "--adapted")) adapted = 1;
        else if (!strcmp(argv[i], "--stem")) stem = 1;
        else return 2;
    }
    if (stem && adapted) return 2;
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
        if (!jp_loan_spelling(word, (int)strlen(word), split, literal, morae, &n, &accent)) {
            puts("1");
            continue;
        }
        if (stem) accent = (int16_t)jp_stem_accent(morae, n);
        if (adapted)
            accent = (int16_t)jp_adapted_accent(word, (int)strlen(word), morae, n);
        if (n < 1 || n > 9 || accent < 0 || accent > n) return 1;
        printf("0 %d %d ", n, accent);
        for (int i = 0; i < n; ++i) printf("%02x", morae[i]);
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
