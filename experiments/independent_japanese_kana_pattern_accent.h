/* Optional source-based Kana accent-pattern suggestion, research only. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_KANA_PATTERN_ACCENT_H
#define RELOQ_INDEPENDENT_JAPANESE_KANA_PATTERN_ACCENT_H
#include <stddef.h>

typedef struct {
    size_t stress_mora;          /* 1-based beginning of the suggested nucleus */
    unsigned observations;       /* distinct source readings in this context */
    unsigned votes;              /* source readings supporting the suggestion */
    unsigned level;              /* 0 is the most specific context */
} RjpKanaAccentHint;

/* Return a high-agreement source-pattern hint for a Katakana word, or 0 if
 * input is invalid, too long, or no sufficiently supported context exists.
 * Small kana join a preceding nucleus; ー, ン and ッ count as morae. The
 * maximum is 255 morae. This does not select an accent, alter the input, or
 * prove that a Japanese accent is equivalent to OpenEVV's pitch marking. */
int rjp_kana_source_accent(const char *kana,size_t length,RjpKanaAccentHint *hint);
#endif
