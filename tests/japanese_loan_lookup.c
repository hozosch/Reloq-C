/* Report the source and complete ordered matches for each test key. */
#include <assert.h>
#include <stdio.h>
#include "reloq_japanese_lookup.h"
#include "reloq_japanese_loan_rules.h"

/* Test the nine-mora limit and the order of the two operations
 * independently of any selected word or release record. */
static void check_prosody(void)
{
    uint8_t extended[15] = {0};
    int16_t len = 15, accent = 0;
    assert(jp_loan_prosody("test", 4, JP_NATIVE_ACCENT, extended, &len, &accent));
    assert(len == 15 && accent == 13);
    assert(!jp_loan_prosody("test", 4, JP_CLOSE_FINAL, extended, &len, &accent));
    len = 16;
    assert(!jp_loan_prosody("test", 4, JP_NATIVE_ACCENT, extended, &len, &accent));
    uint8_t m[10] = {0};
    int16_t n = 8, a = 8;
    m[9] = 0xff;
    assert(jp_loan_prosody("ka", 2, JP_CLOSE_FINAL, m, &n, &a));
    assert(n == 9 && a == 9 && m[7] == 0xfd && m[8] == 0 && m[9] == 0xff);
    assert(!jp_loan_prosody("ka", 2, JP_LENGTHEN_FINAL, m, &n, &a));
    assert(m[9] == 0xff);
    n = 2;
    a = 1;
    m[0] = jp_mora(JP_K, JP_O);
    m[1] = jp_mora(JP_R, JP_U);
    assert(!jp_loan_prosody("koru", 4, JP_CLOSE_STRESS, m, &n, &a));
    assert(jp_loan_prosody("koru", 4, JP_LENGTHEN_STRESS | JP_PENULT_ACCENT, m, &n, &a));
    assert(n == 3 && a == 1 && m[1] == jp_length(JP_O) && m[2] == jp_mora(JP_R, JP_U));
    assert(!jp_loan_prosody("koru", 4, JP_LENGTHEN_STRESS, m, &n, &a));
    m[2] = 0xfe;
    assert(!jp_loan_prosody("kon", 3, JP_LENGTHEN_FINAL, m, &n, &a));
    n = 1;
    assert(!jp_loan_prosody("ko", 2, JP_CLOSE_STRESS, m, &n, &a));
    assert(jp_loan_prosody("ko", 2, JP_LENGTHEN_FINAL | JP_FLAT_ACCENT, m, &n, &a));
    assert(n == 2 && a == 0 && m[1] == jp_length(JP_O));

    n = 3;
    a = 3;
    m[2] = jp_mora(JP_T, JP_O);
    assert(jp_loan_prosody("koto", 4, JP_SHORTEN, m, &n, &a));
    assert(n == 2 && a == 2 && m[1] == jp_mora(JP_T, JP_O));
    assert(!jp_loan_prosody("koto", 4, JP_SHORTEN, m, &n, &a));
    assert(jp_loan_prosody("koto", 4, JP_CLOSE_FIRST, m, &n, &a));
    assert(n == 3 && a == 3 && m[1] == 0xfd && m[2] == jp_mora(JP_T, JP_O));
    assert(!jp_loan_prosody("koto", 4, JP_CLOSE_FIRST, m, &n, &a));
    assert(!jp_loan_prosody("koto", 4, JP_EARLY_ACCENT, m, &n, &a));
    a = 1;
    assert(jp_loan_prosody("koto", 4, JP_HEAVY_ACCENT, m, &n, &a) && a == 2);
    assert(!jp_loan_prosody("koto", 4, JP_HEAVY_ACCENT, m, &n, &a));
    n = 1;
    a = 1;
    assert(jp_loan_prosody("ko", 2, JP_LENGTHEN_FIRST | JP_HEAVY_ACCENT, m, &n, &a));
    assert(n == 2 && a == 2 && m[1] == jp_length(JP_O));
}

int main(void)
{
    check_prosody();
    uint8_t scratch[26];
    int16_t length, accent;
    assert(!jp_loan_spelling("baseball", 8, 4, JP_SPELL_FORMATION, scratch, &length, &accent));
    assert(!jp_loan_spelling("note", 4, 0, JP_SPELL_FORMATION | JP_SPELL_LITERAL,
                            scratch, &length, &accent));
    assert(!jp_loan_spelling("a", 1, 0, JP_SPELL_FORMATION, scratch, &length, &accent));
    uint8_t key[36], buffer[JP_ENGLISH_BYTES];
    int chars;
    while ((chars = getchar()) != EOF) {
        size_t bytes = 2u * chars;
        if (bytes > sizeof key || fread(key, 1, bytes, stdin) != bytes) return 1;
        if (jp_loan_prefix(key, chars, buffer)) {
            putchar('P');
            for (int j = 0; j < buffer[UH_LEN]; ++j) printf("%02x", buffer[j]);
        }
        putchar('|');
        int n = jp_english_records(key, chars, buffer);
        const uint8_t *p = buffer;
        if (n) {
            const struct jp_loan *loan = jp_find_loan(key, chars);
            if (!loan) return 3;
            putchar(loan->reading <= JP_LOAN_KANA ? 'K' :
                    loan->reading == JP_LOAN_JOINED_LITERAL ? 'J' :
                    loan->reading == JP_LOAN_JOINED ? 'G' :
                    loan->reading == JP_LOAN_LITERAL ? 'V' :
                    loan->reading == JP_LOAN_FORMATION ? 'F' :
                    loan->reading == JP_LOAN_FROM_LETTERS ? 'R' : 'C');
            printf("%02x", (unsigned)loan->prosody);
        } else putchar('-');
        for (int i = 0; i < n; ++i, p += p[UH_LEN]) {
            if (!p[UH_LEN]) return 2;
            for (int j = 0; j < p[UH_LEN]; ++j) printf("%02x", p[j]);
        }
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
