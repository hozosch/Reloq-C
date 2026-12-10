/* Word-scoped Kana candidate with original source boundaries. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_KANA_WORD_H
#define RELOQ_INDEPENDENT_JAPANESE_KANA_WORD_H
#include "independent_japanese_kana.h"
#include <stddef.h>

enum { RJP_KANA_SOURCE_NONE=0, RJP_KANA_SOURCE_MODEL=1,
       RJP_KANA_SOURCE_ROMAJI=2, RJP_KANA_SOURCE_CANONICAL=3,
       RJP_KANA_SOURCE_ENGLISH_CMU=4, RJP_KANA_SOURCE_ENGLISH_OOV=5 };
enum { RJP_KANA_READING=1, RJP_KANA_PHONETIC=2 };

typedef struct {
    size_t input_start, input_end;
    int source, kind;
    size_t stress_mora;
} RjpKanaWord;

/* Build a candidate for one normalized ASCII word without rewriting its
 * surrounding sentence. input_start/end are the caller's original byte
 * offsets and may cover a different number of UTF-8 bytes than word_length.
 * The result is a Kana reading, or an explicitly marked canonical phonetic
 * form. Returns 1 = produced, 0 = invalid/no candidate, -1 = insufficient
 * buffer. On failure output is untouched; written gives the required length
 * for -1. Explicit spelling, user dictionaries, acronym decisions, pitch,
 * sentence and native analyzer integration remain caller responsibilities.
 * stress_mora is zero unless an additional experimental projection is used.
 * Word, model storage and output must not overlap. This experimental function
 * is not an active frontend. */
int rjp_independent_kana_word(const RjpKanaModel *model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result);
#endif
