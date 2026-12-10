/* General English word pronunciation sources for Japanese research. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_WORD_H
#define RELOQ_INDEPENDENT_JAPANESE_WORD_H
#include "independent_japanese_cmu.h"
#include "independent_japanese_oov.h"
#include "independent_japanese_general.h"

enum { RJP_WORD_NONE=0, RJP_WORD_CMUDICT=1, RJP_WORD_MODEL=2,
       RJP_WORD_CANONICAL=3, RJP_WORD_ROMAJI=4 };
enum { RJP_WORD_PHONETIC=1, RJP_WORD_KANA=2 };

/* Choose the first CMUdict pronunciation if present; otherwise apply the
 * independent letter-context model. Returns 1 = produced, 0 = invalid input
 * or no candidate, -1 = insufficient buffer. On failure output is untouched;
 * for -1, written gives the required length. Source reports CMUdict/model.
 * Casing, acronyms, user dictionaries and phrase context are caller decisions. */
int rjp_english_word_arpabet(const RjpCmuIndex *index,const RjpOovModel *model,
                            const char *word,size_t length,char *output,
                            size_t capacity,size_t *written,int *source);

/* End-to-end experimental word candidate: independent canonical forms,
 * CMUdict or the general fallback model, then Japanese phonotactics. A
 * source-based romaji fallback handles any model result without phones.
 * kind identifies an internal phonetic annotation or UTF-8 kana. Returns
 * 1 = produced, 0 = invalid input, -1 = insufficient buffer; output is not
 * modified on failure. Acronyms, user dictionaries, and phrase context
 * remain caller decisions. This function is not yet a production frontend. */
int rjp_independent_latin_word(const RjpCmuIndex *index,const RjpOovModel *model,
                               const char *word,size_t length,unsigned flags,
                               char *output,size_t capacity,size_t *written,
                               int *source,int *kind);
#endif
