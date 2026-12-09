/* Research-only Japanese segmentation; not part of the speech engine. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_ANALYZER_H
#define RELOQ_INDEPENDENT_JAPANESE_ANALYZER_H

#include "independent_japanese_lattice.h"
#include "independent_japanese_lexicon.h"
#include "independent_japanese_matrix.h"
#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t covered_start, surface_start, end;
    uint32_t record, category, unknown_index;
    int is_unknown;
} RjpAnalysisToken;

typedef struct {
    void *characters;
    size_t character_capacity;
    ReloqJapaneseCandidate *candidates;
    RjpAnalysisToken *metadata;
    size_t candidate_capacity, candidate_count;
    size_t *path;
    size_t path_capacity;
    ReloqJapaneseLatticeWorkspace lattice;
} RjpAnalyzer;

enum {
    RJP_ANALYZE_OK = 0, RJP_ANALYZE_SMALL_BUFFER = 1,
    RJP_ANALYZE_INVALID = 2, RJP_ANALYZE_INVALID_UTF8 = 3,
    RJP_ANALYZE_BAD_DATA = 4, RJP_ANALYZE_NO_MEMORY = 5,
    RJP_ANALYZE_TOO_LARGE = 6, RJP_ANALYZE_NO_PATH = 7
};

/* A separate workspace is required for each simultaneous analysis. The
 * original text, dictionary and matrix remain owned by the caller. */
void rjp_analyzer_dispose(RjpAnalyzer *analyzer);

/* Input must be well-formed UTF-8. Offsets refer to its original bytes;
 * covered_start includes skipped leading SPACE characters. Space at the end
 * is reported separately. Unknown tokens preserve their spelling and have no
 * synthesized pronunciation. max_key is from lexicon_max_key_bytes().
 * The operation makes no decision about pitch, Latin pronunciation or speech.
 * It accepts at most 8192 source bytes and one million candidates. */
int rjp_analyze(RjpAnalyzer *analyzer, const ReloqJapaneseLexicon *dict,
                const ReloqJapaneseMatrix *matrix, size_t max_key,
                const char *text, size_t bytes, RjpAnalysisToken *tokens,
                size_t capacity, size_t *needed, int64_t *total_cost,
                size_t *trailing_bytes);

#endif
