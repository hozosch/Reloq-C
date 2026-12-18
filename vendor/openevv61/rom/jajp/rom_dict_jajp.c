/* Japanese Latin dictionary format. Match a folded, length-delimited
 * full-width key and write a planner record in the caller's buffer. */
#include <string.h>
#include "reloq_japanese_lookup.h"

const struct jp_loan *jp_lookup_spelling(const struct jp_loan *loans, int count,
                                         const uint8_t *key, int chars)
{
    char word[sizeof loans[0].word];
    if (chars < 1 || chars >= (int)sizeof word) return NULL;
    for (int i = 0; i < chars; ++i) {
        unsigned c = key[2*i+1];
        /* Match only the full-width apostrophe emitted by the analyzer.
         * Do not normalize other punctuation or extend the input span. */
        if (key[2*i] == 0xfa && c == 0x56)
            word[i] = 0x27;
        else if (key[2*i] == 0x82 && c >= 0x81 && c <= 0x9a)
            word[i] = (char)('a' + c - 0x81);
        else
            return NULL;
    }
    word[chars] = 0;
    /* Lower bound keeps equal spellings in the order selected by the generator. */
    int lo = 0, hi = count;
    while (lo < hi) {
        int mid = lo + (hi-lo)/2;
        if (strcmp(loans[mid].word, word) < 0) lo = mid + 1;
        else hi = mid;
    }
    return lo < count && !strcmp(loans[lo].word, word) ? loans + lo : NULL;
}

void jp_loan_record(const uint8_t *key, int chars, uint8_t *record,
                    int16_t n, int16_t accent)
{
    uint8_t *reading = record + UH_TEXT + 2*chars;
    record[UH_LEN] = (uint8_t)(UH_TEXT + 2*chars + n + 3);
    record[UH_CHARS] = (uint8_t)chars;
    record[UH_KANALEN] = (uint8_t)n;
    record[UH_ACCENT] = (uint8_t)accent;
    memcpy(record + UH_TEXT, key, (size_t)chars * 2);
    reading[n] = 0;
    reading[n+1] = 0x18;
    reading[n+2] = 0;
}
