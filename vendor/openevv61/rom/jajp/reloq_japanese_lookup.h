/* Latin dictionary candidates in Japanese text. The caller has already
 * selected a word boundary and folded case. Never extend that span. */
#ifndef RELOQ_JAPANESE_LOOKUP_H
#define RELOQ_JAPANESE_LOOKUP_H
#include <stdint.h>
#include "dictsearch.h"
#include "reloq_japanese_loan_rules.h"

enum { JP_LOAN_FROM_LETTERS = -1, JP_LOAN_LITERAL = -2, JP_LOAN_JOINED = -3,
       JP_LOAN_JOINED_LITERAL = -4, JP_LOAN_FORMATION = -5, JP_LOAN_KANA = -6 };
enum { JP_LOAN_MAX_CHARS = 17 };
struct jp_loan {
    char word[JP_LOAN_MAX_CHARS + 1];
    int16_t reading;
    uint8_t split_or_attribute; /* split for spelling, grammatical attribute for kana */
    uint8_t prosody;
};
/* Header, full-width spelling, up to 26 romanized units and attributes. */
enum { JP_LOAN_BYTES = UH_TEXT + 2 * JP_LOAN_MAX_CHARS + 26 + 3,
       JP_ENGLISH_BYTES = 2 * JP_LOAN_BYTES };


const struct jp_loan *jp_lookup_spelling(const struct jp_loan *loans, int count,
                                         const uint8_t *key, int chars);
void jp_loan_record(const uint8_t *key, int chars, uint8_t *record,
                    int16_t n, int16_t accent);

struct jp_loan_reading {
    char sounds[16];
    int8_t stress;
};
struct jp_prefix {
    uint8_t key[26], chars;
    int16_t index; /* loan index or -1 minus the kana index */
    uint8_t name, accent;
};
#include "reloq_japanese_loans.inc"

static inline const struct jp_loan *jp_find_loan(const uint8_t *key, int chars)
{
    return jp_lookup_spelling(jp_loans, sizeof jp_loans / sizeof *jp_loans, key, chars);
}

/* Use the planner's regular noun interface. Keep the original text for
 * annotation matching. The planner stores readings above nine morae separately. */
static inline int jp_make_loan(const struct jp_loan *loan, const uint8_t *key,
                               int chars, uint8_t *record)
{
    uint8_t *reading = record + UH_TEXT + 2*chars;
    int16_t n, accent;
    if (loan->reading <= JP_LOAN_KANA) {
        unsigned index = (unsigned)(JP_LOAN_KANA - loan->reading);
        if (index >= sizeof jp_loan_kana / sizeof *jp_loan_kana) return 0;
        n = (int16_t)jp_loan_katakana(jp_loan_kana[index], reading, 15, &accent);
        if (!n) return 0;
    } else if (loan->reading < 0) {
        int mode = loan->reading == JP_LOAN_FORMATION ? JP_SPELL_FORMATION : 0;
        if (loan->reading == JP_LOAN_LITERAL || loan->reading == JP_LOAN_JOINED_LITERAL)
            mode |= JP_SPELL_LITERAL;
        if (loan->reading == JP_LOAN_JOINED || loan->reading == JP_LOAN_JOINED_LITERAL)
            mode |= JP_SPELL_JOINED;
        if (!jp_loan_spelling(loan->word, chars, loan->split_or_attribute, mode, reading, &n, &accent))
            return 0;
    } else {
        const struct jp_loan_reading *source = jp_cmu_readings + loan->reading;
        if (jp_roman_reading((const uint8_t *)source->sounds, source->stress,
                             reading, &n, &accent) || n < 1 || n > 9) return 0;
    }
    if (loan->prosody && !jp_loan_prosody(loan->word, chars, loan->prosody, reading, &n, &accent))
        return 0;
    jp_loan_record(key, chars, record, n, accent);
    if (loan->reading <= JP_LOAN_KANA)
        reading[n+1] = loan->split_or_attribute;
    return 1;
}

/* A prefix may be followed by more letters. Require the exact case
 * pattern and leave both the caller's span and the ordinary loan alone. */
static inline int jp_loan_prefix(const uint8_t *input, int available, uint8_t *record)
{
    if (available < 1 || input[0] != 0x82) return 0;
    size_t lo = 0, hi = sizeof jp_prefix_loans / sizeof *jp_prefix_loans;
    while (lo < hi) {
        size_t mid = lo + (hi-lo)/2;
        const struct jp_prefix *alias = jp_prefix_loans + mid;
        int n = alias->chars;
        int cmp = memcmp(input, alias->key, 2u * (available < n ? available : n));
        if (cmp < 0 || (!cmp && available < n)) { hi = mid; continue; }
        if (cmp > 0) { lo = mid + 1; continue; }
        if (alias->index >= 0) {
            if (!jp_make_loan(jp_loans + alias->index, input, n, record)) return 0;
            if (alias->accent == JP_HEAD_ACCENT) record[UH_ACCENT] = 1;
            if (alias->accent == JP_FLAT_ACCENT) record[UH_ACCENT] = 0;
        } else {
            const uint16_t *kana = jp_prefix_kana[-1-alias->index];
            uint8_t *morae = record + UH_TEXT + 2*n;
            int16_t accent;
            int16_t length = (int16_t)jp_loan_katakana(kana, morae, 9, &accent);
            /* Only mora-based policies are permitted on a mixed-script key. */
            if (!length || !jp_loan_prosody("", 0, alias->accent, morae, &length, &accent))
                return 0;
            jp_loan_record(input, n, record, length, accent);
        }
        if (alias->name) {
            /* Use the planner's proper-name class for these spellings. */
            uint8_t *attributes = record + record[UH_LEN] - 3;
            attributes[0] = 0x7e;
            attributes[1] = 0x58;
            attributes[2] = 1;
        }
        return 1;
    }
    return 0;
}

/* Return the number of ordered readings written into JP_ENGLISH_BYTES. */
static inline int jp_english_records(const uint8_t *key, int chars, uint8_t *records)
{
    const struct jp_loan *loan = jp_find_loan(key, chars);
    if (!loan || !jp_make_loan(loan, key, chars, records)) return 0;
    const struct jp_loan *next = loan + 1;
    if (next == jp_loans + sizeof jp_loans / sizeof jp_loans[0] ||
        strcmp(loan->word, next->word)) return 1;
    return jp_make_loan(next, key, chars, records + records[UH_LEN]) ? 2 : 0;
}
#endif
