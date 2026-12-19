/* Differential test only. Build once per source tree. */
#include "jprom.h"
#include <stdio.h>
#include <string.h>

int main(void)
{
    char word[20];
#ifdef RELEASE_PROBE
    dm_EngRulesInit();
#endif
    while (scanf("%17s", word) == 1) {
        uint8_t out[256] = {0};
        int16_t n = 0, accent = -1;
        strcat(word, "##");
        int rc = ds_EngRulesConvert(NULL, (const uint8_t *)word, out,
#ifdef RELEASE_PROBE
                                    &dm_EngToRomanRule, &dm_RomanToKanaRule,
#endif
                                    &n, &accent);
        printf("%d", rc);
        if (!rc) {
            if (n < 0 || n > (int)sizeof out) return 2;
            printf(" %d %d ", n, accent);
            for (int i = 0; i < n; ++i) printf("%02x", out[i]);
        }
        putchar('\n');
    }
    return ferror(stdin) || ferror(stdout);
}
