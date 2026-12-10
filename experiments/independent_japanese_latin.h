/* Independent Latin reading candidates for research Japanese analysis. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_LATIN_H
#define RELOQ_INDEPENDENT_JAPANESE_LATIN_H

#include "independent_japanese_lexicon.h"
#include "independent_japanese_analyzer.h"
#include <stddef.h>
#include <stdint.h>

typedef struct { ReloqJapaneseLexicon words; } RjpLatinIndex;
enum { RJP_LATIN_LOWER = 0, RJP_LATIN_TITLE = 1,
       RJP_LATIN_UPPER = 2, RJP_LATIN_MIXED = 3 };

typedef struct {
    ReloqJapaneseLexiconRange records;
    int casing;
    int romaji_possible;
} RjpLatinMatch;

typedef struct {
    const char *origin, *surface, *kind, *pronunciation, *reading;
    const char *accent, *accent_connection, *part_of_speech;
    const char *source_left_id, *source_right_id, *source_cost, *variant;
    const char *reserved, *raw_source_record;
} RjpLatinCandidate;

/* The index must be the independently compiled Latin-candidate schema; the
 * caller keeps its immutable byte buffer alive until all matches are done. */
int rjp_latin_init(RjpLatinIndex *index, const void *bytes, size_t size);

/* Valid ASCII letters are case-folded only for index lookup. Casing is
 * reported separately, and the original source text is never rewritten.
 * Returns 1 for a valid word, even if records.count is zero, 0 otherwise.
 * No result implies a pronunciation choice or automatic spelling. */
int rjp_latin_find(const RjpLatinIndex *index, const char *word, size_t length,
                   RjpLatinMatch *match);
int rjp_latin_find_token(const RjpLatinIndex *index, const char *text, size_t bytes,
                         const RjpAnalysisToken *token, RjpLatinMatch *match);
int rjp_latin_candidate(const RjpLatinIndex *index, RjpLatinMatch match,
                        uint32_t position, RjpLatinCandidate *candidate);

/* Return an optional independently sourced romaji candidate. 1 = produced,
 * 0 = not a valid romaji word, -1 = insufficient buffer; no output is
 * modified on failure. This does not select or speak the candidate. */
int rjp_latin_romaji_candidate(const char *word, size_t length,
                               char *output, size_t capacity, size_t *written);

/* Optional phonotactic approximation from one CMUdict ARPAbet variant.
 * Returns 1 = produced, 0 = unsupported or ambiguous input, -1 = short
 * output buffer. On failure output is untouched; written reports the required
 * length for -1. This is a candidate, not an accepted speech path. */
int rjp_latin_arpabet_candidate(const char *pronunciation, size_t length,
                                char *output, size_t capacity, size_t *written);

#endif
