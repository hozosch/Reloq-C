/* Offline CMUdict experiment. Link only the native mora encoder. */
#include <stdio.h>
#include <string.h>
#include "reloq_japanese_romaji.h"

int main(void)
{
    char input[256];
    int stress;
    while (scanf("%255s %d", input, &stress) == 2) {
        if (!strchr(input, '#')) return 1;
        uint8_t morae[27];
        int16_t count = 0, accent = 0;
        int rc = jp_roman_reading((const uint8_t *)input, stress, morae, &count, &accent);
        printf("%d", rc);
        if (!rc) {
            printf(" %d %d ", count, accent);
            for (int i = 0; i < count; ++i) printf("%02x", morae[i]);
        }
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
