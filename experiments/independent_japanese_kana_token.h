/* Research-only bridge from an analysis token to a foreign Kana candidate. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_KANA_TOKEN_H
#define RELOQ_INDEPENDENT_JAPANESE_KANA_TOKEN_H
#include "independent_japanese_analyzer.h"
#include "independent_japanese_english_kana.h"

/* Prepare one explicitly selected ASCII-Latin token without changing the
 * input text or analysis. Offsets in result refer to the token's original
 * surface bytes, excluding any leading whitespace in covered_start. This
 * function does not choose dictionary entries, acronyms or spelling mode,
 * nor does it insert the candidate into a speech graph. Returns 1 = candidate,
 * 0 = invalid/not a Latin token, -1 = insufficient buffer. On failure output
 * remains untouched; for -1 written is the required length. The models,
 * input text and output storage must not overlap. */
int rjp_kana_candidate_for_token(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result);

/* Apply the separately selected final-vowel hypotheses to the same token
 * contract. Surrounding text, dictionary decisions and Japanese particles
 * are still handled by the caller; this is not an active frontend. */
int rjp_kana_final_vowels_candidate_for_token(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result);

/* Apply the optional two-model final-stop consensus to one selected token.
 * It keeps the same original-byte and untouched-output contract above. */
int rjp_kana_stop_consensus_candidate_for_token(const RjpKanaModel *primary,
    const RjpKanaModel *secondary,const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result);

/* Apply the independent English-phone-to-Kana candidate to the same selected
 * token contract. This is a separate option; it does not select between
 * candidate methods or change any other token. */
int rjp_english_kana_candidate_for_token(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result);
#endif
