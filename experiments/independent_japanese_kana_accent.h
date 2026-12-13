/* Experimental lexical-stress projection onto a generated Kana word. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_KANA_ACCENT_H
#define RELOQ_INDEPENDENT_JAPANESE_KANA_ACCENT_H
#include "independent_japanese_cmu.h"
#include "independent_japanese_oov.h"
#include "independent_japanese_kana_word.h"
#include <stddef.h>

/* Project the sole primary ARPAbet stress to a 1-based Kana mora number.
 * Long-vowel marks, ン and ッ each count as one mora; a small following kana
 * joins its preceding mora. Returns 1 = candidate, 0 = unavailable/invalid.
 * Up to 256 nuclei are supported. This is a pronunciation hypothesis, not a
 * Japanese pitch-accent guarantee. */
int rjp_kana_project_stress(const char *arpa,size_t arpa_length,
                            const char *kana,size_t kana_length,size_t *mora);

/* Obtain source-independent English phones first, then project their stress.
 * The caller decides how a native Japanese word graph consumes the result. */
int rjp_kana_word_stress(const RjpCmuIndex *index,const RjpOovModel *model,
                         const char *word,size_t word_length,
                         const char *kana,size_t kana_length,size_t *mora);

/* Refine applicable generated Kana using independent English source phones,
 * then attach an optional stress hypothesis to the word-scoped candidate.
 * An unavailable hypothesis leaves stress_mora at zero without discarding
 * the reading. Canonical phonetic forms retain their own encoded accent.
 * Return and untouched-output semantics match rjp_independent_kana_word. */
int rjp_independent_kana_word_with_stress(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result);

/* Separate research variant: in addition to the above, test a general
 * English final-y /i:/ length hypothesis when an independent CMUdict entry
 * supplies the phones. The unknown-word fallback keeps its prior reading.
 * It avoids lengthening a possible e+i sequence and leaves phonetic
 * canonical forms untouched. This is not a native frontend or a guarantee
 * that every English spelling has a long Japanese vowel. */
int rjp_independent_kana_word_with_final_y(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result);

/* Separate source-only study combining final-y and final-ier length
 * hypotheses. The latter requires an English CMUdict pronunciation ending
 * in /er/ and a generated Kana reading ending in an a-vowel. The existing
 * APIs and the active frontend do not select this candidate automatically. */
int rjp_independent_kana_word_with_final_vowels(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result);

/* Separate research candidate: start with the primary model and accept the
 * second model only when its otherwise identical final ク/プ/ト has an extra
 * preceding ッ. Long and separately written preceding vowels are excluded.
 * Both predictions must originate from their models. Canonical and fallback
 * readings are preserved. This narrow consensus is not a general Japanese
 * pronunciation or accent guarantee and is not an active frontend. */
int rjp_independent_kana_word_with_stop_consensus(const RjpKanaModel *primary,
    const RjpKanaModel *secondary,const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *word,size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result);
#endif
