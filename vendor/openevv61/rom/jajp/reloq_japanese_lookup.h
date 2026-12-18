/* Latin dictionary candidates in Japanese text. The caller has already
 * selected a word boundary and folded case. Never extend that span. */
#ifndef RELOQ_JAPANESE_LOOKUP_H
#define RELOQ_JAPANESE_LOOKUP_H
#include <stdint.h>
#include "dictsearch.h"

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

const struct jp_loan *jp_find_loan(const uint8_t *key, int chars);
int jp_loan_prefix(const uint8_t *input, int available, uint8_t *record);
/* Return the number of ordered readings written into JP_ENGLISH_BYTES. */
int jp_english_records(const uint8_t *key, int chars, uint8_t *records);
#endif
