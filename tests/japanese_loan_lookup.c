/* Report the source and complete ordered matches for each test key. */
#include <stdio.h>
#include "reloq_japanese_lookup.h"

int main(void)
{
    uint8_t key[36], buffer[JP_LOAN_BYTES];
    int chars;
    while ((chars = getchar()) != EOF) {
        size_t bytes = 2u * chars;
        if (bytes > sizeof key || fread(key, 1, bytes, stdin) != bytes) return 1;
        if (jp_loan_prefix(key, chars, buffer)) {
            putchar('P');
            for (int j = 0; j < buffer[UH_LEN]; ++j) printf("%02x", buffer[j]);
        }
        putchar('|');
        int n;
        const uint8_t *p = jp_english_records(key, chars, buffer, &n);
        if (p == buffer) {
            const struct jp_loan *loan = jp_find_loan(key, chars);
            if (!loan) return 3;
            if (loan->reading <= JP_LOAN_HISS) putchar('H');
            else if (loan->reading == JP_LOAN_ADAPTED_LETTERS) putchar('A');
            else if (loan->reading == JP_LOAN_ADAPTED_LITERAL) putchar('B');
            else if (loan->reading == JP_LOAN_STEM_LITERAL) putchar('S');
            else if (loan->reading == JP_LOAN_LITERAL) putchar('V');
            else if (loan->reading == JP_LOAN_STEM_LETTERS) putchar('T');
            else if (loan->reading == JP_LOAN_FROM_LETTERS) putchar('R');
            else if (jp_cmu_readings[loan->reading].stress == JP_LOAN_STEM_ACCENT) putchar('E');
            else putchar(jp_cmu_readings[loan->reading].stress == JP_LOAN_ADAPTED_ACCENT ? 'D' : 'C');
        } else putchar(p ? 'L' : '-');
        for (int i = 0; i < n; ++i, p += p[UH_LEN]) {
            if (!p[UH_LEN]) return 2;
            for (int j = 0; j < p[UH_LEN]; ++j) printf("%02x", p[j]);
        }
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
