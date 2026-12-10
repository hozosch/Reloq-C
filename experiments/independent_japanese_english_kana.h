/* Research-only English-phone-to-Kana candidate. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_ENGLISH_KANA_H
#define RELOQ_INDEPENDENT_JAPANESE_ENGLISH_KANA_H
#include "independent_japanese_kana_accent.h"

/* Translate the independently generated Japanese-phone annotation into a
 * Kana reading and a 1-based stress-mora hypothesis. This is a mapping of
 * the research generator's own phonetic alphabet, not a legacy rule table.
 * Returns 1 = produced, 0 = unsupported/invalid, -1 = insufficient buffer.
 * On failure output is untouched; for -1 written is the required byte length.
 * Input and output must not overlap. This is not a native accent guarantee. */
int rjp_english_phone_annotation_to_kana(const char *phones,size_t length,
    char *output,size_t capacity,size_t *written,size_t *stress_mora);

/* Generate one Latin word using independent English source phones and
 * Japanese phonotactic approximations, then expose Kana plus stress metadata.
 * The existing Windows/window canonical phonetic forms have priority. If the
 * English model cannot generate phones or a supported mapping, the independent
 * letter-to-Kana/romaji word candidate remains available. Original surface
 * offsets remain unchanged; dictionary, acronym, phrase and native graph
 * decisions remain the caller's responsibility. Return/buffer semantics are
 * identical to rjp_independent_kana_word. This is not an active frontend. */
int rjp_independent_english_kana_word(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result);
#endif
