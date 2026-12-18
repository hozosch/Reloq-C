/* Exercise the spelling rules without linking either word list. */
#include <stdio.h>
#include "reloq_japanese_loan_rules.h"

int main(int argc, char **argv)
{
    int mode = 0, weight = 0, accent_policy = 0;
    for (int i = 1; i < argc; ++i) {
        const char *arg = argv[i];
        if (!strcmp(arg, "--formation")) mode |= JP_SPELL_FORMATION;
        else if (!strcmp(arg, "--literal")) mode |= JP_SPELL_LITERAL;
        else if (!strcmp(arg, "--joined")) mode |= JP_SPELL_JOINED;
        else if (!weight && !strcmp(arg, "--close-stress")) weight = JP_CLOSE_STRESS;
        else if (!weight && !strcmp(arg, "--close-final")) weight = JP_CLOSE_FINAL;
        else if (!weight && !strcmp(arg, "--lengthen-stress")) weight = JP_LENGTHEN_STRESS;
        else if (!weight && !strcmp(arg, "--lengthen-final")) weight = JP_LENGTHEN_FINAL;
        else if (!weight && !strcmp(arg, "--close-first")) weight = JP_CLOSE_FIRST;
        else if (!weight && !strcmp(arg, "--lengthen-first")) weight = JP_LENGTHEN_FIRST;
        else if (!weight && !strcmp(arg, "--shorten")) weight = JP_SHORTEN;
        else if (accent_policy) return 2;
        else if (!strcmp(arg, "--heavy")) accent_policy = JP_HEAVY_ACCENT;
        else if (!strcmp(arg, "--early")) accent_policy = JP_EARLY_ACCENT;
        else if (!strcmp(arg, "--native")) accent_policy = JP_NATIVE_ACCENT;
        else if (!strcmp(arg, "--adapted")) accent_policy = JP_ADAPTED_ACCENT;
        else if (!strcmp(arg, "--stem")) accent_policy = JP_STEM_ACCENT;
        else if (!strcmp(arg, "--head")) accent_policy = JP_HEAD_ACCENT;
        else if (!strcmp(arg, "--flat")) accent_policy = JP_FLAT_ACCENT;
        else if (!strcmp(arg, "--penult")) accent_policy = JP_PENULT_ACCENT;
        else return 2;
    }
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
        int len = (int)strlen(word);
        if (!jp_loan_spelling(word, len, split, mode, morae, &n, &accent) ||
            !jp_loan_prosody(word, len, weight | accent_policy, morae, &n, &accent)) {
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
