/* Latin dictionary candidates in Japanese text. The caller has already
 * selected a word boundary and folded case. Never extend that span. */
#ifndef RELOQ_JAPANESE_LOOKUP_H
#define RELOQ_JAPANESE_LOOKUP_H
#include <stdint.h>
#include <string.h>
#include "dictsearch.h"
#include "reloq_japanese_loan_rules.h"

enum { JP_LOAN_NATIVE_ACCENT = -1, JP_LOAN_ADAPTED_ACCENT = -2, JP_LOAN_STEM_ACCENT = -3 };
enum { JP_LOAN_FROM_LETTERS = -1, JP_LOAN_ADAPTED_LETTERS = -2, JP_LOAN_STEM_LETTERS = -3,
       JP_LOAN_LITERAL = -4, JP_LOAN_ADAPTED_LITERAL = -5, JP_LOAN_STEM_LITERAL = -6,
       JP_LOAN_HISS = -7 };
struct jp_loan {
    char word[14];
    int16_t reading;
    uint8_t split;
};
struct jp_loan_reading {
    char sounds[16];
    int8_t stress;
};
#include "reloq_japanese_loans.inc"

extern const uint8_t jajp_legacy_english[];
extern const uint16_t jajp_legacy_offsets[];
extern const int32_t jajp_legacy_count;

/* Header, full-width spelling, up to 26 romanized units and attributes. */
enum { JP_LOAN_BYTES = UH_TEXT + 2 * (sizeof jp_loans[0].word - 1) + 26 + 3 };

static inline const struct jp_loan *jp_find_loan(const uint8_t *key, int chars)
{
    char word[sizeof jp_loans[0].word];
    if (chars < 2 || chars >= (int)sizeof word) return NULL;
    for (int i = 0; i < chars; ++i) {
        unsigned c = key[2*i+1];
        if (key[2*i] != 0x82 || c < 0x81 || c > 0x9a) return NULL;
        word[i] = (char)('a' + c - 0x81);
    }
    word[chars] = 0;
    int lo = 0, hi = sizeof jp_loans / sizeof jp_loans[0];
    while (lo < hi) {
        int mid = lo + (hi-lo)/2;
        int cmp = strcmp(word, jp_loans[mid].word);
        if (!cmp) return jp_loans + mid;
        if (cmp < 0) hi = mid;
        else lo = mid + 1;
    }
    return NULL;
}

/* Use the planner's regular noun interface. Keep the original text for
 * annotation matching. All admitted loans have just one inline reading. */
static inline int jp_make_loan(const struct jp_loan *loan, const uint8_t *key,
                               int chars, uint8_t *record)
{
    uint8_t *reading = record + UH_TEXT + 2*chars;
    int16_t n, accent;
    int adapted = loan->reading == JP_LOAN_ADAPTED_LETTERS || loan->reading == JP_LOAN_ADAPTED_LITERAL;
    int stem = loan->reading == JP_LOAN_STEM_LETTERS || loan->reading == JP_LOAN_STEM_LITERAL;
    if (loan->reading <= JP_LOAN_HISS) {
        unsigned index = (unsigned)(JP_LOAN_HISS - loan->reading);
        if (index >= sizeof jp_hiss / sizeof *jp_hiss) return 0;
        n = (int16_t)jp_loan_katakana(jp_hiss[index], reading, 9, &accent);
        if (!n) return 0;
    } else if (loan->reading < 0) {
        int literal = loan->reading <= JP_LOAN_LITERAL;
        if (!jp_loan_spelling(loan->word, chars, loan->split, literal, reading, &n, &accent))
            return 0;
    } else {
        const struct jp_loan_reading *source = jp_cmu_readings + loan->reading;
        if (jp_roman_reading((const uint8_t *)source->sounds, source->stress,
                             reading, &n, &accent) || n < 1 || n > 9) return 0;
        stem = source->stress == JP_LOAN_STEM_ACCENT;
        adapted = source->stress == JP_LOAN_ADAPTED_ACCENT;
        if (source->stress == JP_LOAN_NATIVE_ACCENT)
            accent = (int16_t)jp_loan_accent(reading, n);
    }
    if (stem) accent = (int16_t)jp_stem_accent(reading, n);
    if (adapted) accent = (int16_t)jp_adapted_accent(loan->word, chars, reading, n);
    record[UH_LEN] = (uint8_t)(UH_TEXT + 2*chars + n + 3);
    record[UH_CHARS] = (uint8_t)chars;
    record[UH_KANALEN] = (uint8_t)n;
    record[UH_ACCENT] = (uint8_t)accent;
    memcpy(record + UH_TEXT, key, (size_t)chars * 2);
    reading[n] = 0;
    reading[n+1] = 0x18;
    reading[n+2] = 0;
    return 1;
}

/* The supplement also matches the beginning of a longer input. Preserve
 * case and stop at the input boundary, without folding or scanning past it.
 * Only entries shared with the last part of the supplement are eligible. */
static inline int jp_loan_prefix(const uint8_t *input, int available, uint8_t *record)
{
    for (size_t i = 0; jp_prefix_loans[i]; ++i) {
        const struct jp_loan *loan = jp_prefix_loans[i];
        int n = (int)strlen(loan->word);
        if (n > available) continue;
        int j = 0;
        while (j < n && input[2*j] == 0x82 &&
               input[2*j+1] == 0x81 + loan->word[j] - 'a') ++j;
        if (j == n) return jp_make_loan(loan, input, n, record);
    }
    return 0;
}

static inline int jp_legacy_compare(int index, const uint8_t *key, int chars)
{
    const uint8_t *record = jajp_legacy_english + jajp_legacy_offsets[index];
    int n = record[UH_CHARS];
    int cmp = memcmp(record + UH_TEXT, key, (size_t)(n < chars ? n : chars) * 2);
    return cmp ? cmp : n - chars;
}

/* The two key sets are disjoint. Keep all alternatives in original order.
 * The caller owns the temporary record for a generated reading. */
static inline const uint8_t *jp_english_records(const uint8_t *key, int chars,
                                                uint8_t *temporary, int *count)
{
    *count = 0;
    if (chars < 1 || chars > 17) return NULL;
    const struct jp_loan *loan = jp_find_loan(key, chars);
    if (loan) {
        if (!jp_make_loan(loan, key, chars, temporary)) return NULL;
        *count = 1;
        return temporary;
    }
    int lo = 0, hi = jajp_legacy_count;
    while (lo < hi) {
        int mid = lo + (hi-lo)/2;
        if (jp_legacy_compare(mid, key, chars) < 0) lo = mid + 1;
        else hi = mid;
    }
    int end = lo;
    while (end < jajp_legacy_count && !jp_legacy_compare(end, key, chars)) ++end;
    *count = end - lo;
    return end == lo ? NULL : jajp_legacy_english + jajp_legacy_offsets[lo];
}
#endif
