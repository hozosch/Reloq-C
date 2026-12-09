/* Research-only shortest-path solver for a Japanese candidate lattice. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_LATTICE_H
#define RELOQ_INDEPENDENT_JAPANESE_LATTICE_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    uint32_t start, end;          /* Half-open source-byte interval. */
    uint32_t left_id, right_id;   /* IDs in the independent cost matrix. */
    int32_t word_cost;
    uint32_t payload;             /* Opaque caller-owned dictionary row ID. */
} ReloqJapaneseCandidate;

/* Return 1 and set cost, or return 0 for an invalid pair. The first ID is
 * the previous word's right context; the second is the next word's left
 * context. ID 0 is the beginning/end boundary. */
typedef int (*ReloqJapaneseConnection)(void *context, uint32_t right_id,
                                       uint32_t left_id, int32_t *cost);

typedef struct {
    size_t *by_start, *by_end, *next_start, *next_end, *previous;
    int64_t *score;
    size_t positions_capacity, candidates_capacity;
} ReloqJapaneseLatticeWorkspace;

enum {
    RELOQ_JP_LATTICE_OK = 0,
    RELOQ_JP_LATTICE_NO_PATH = 1,
    RELOQ_JP_LATTICE_SMALL_BUFFER = 2,
    RELOQ_JP_LATTICE_INVALID = 3,
    RELOQ_JP_LATTICE_NO_MEMORY = 4,
    RELOQ_JP_LATTICE_BAD_CONNECTION = 5,
    RELOQ_JP_LATTICE_OVERFLOW = 6
};

/* Zero-initialize one workspace per active analysis. Storage is retained
 * across calls and released by dispose; workspaces are not shared across
 * concurrent callers. The candidate array and callback are not retained. */
void reloq_jp_lattice_dispose(ReloqJapaneseLatticeWorkspace *workspace);

/* Compute the globally least-cost covering path, including BOS/EOS costs.
 * Candidates may be in any order; each must cover a non-empty interval.
 * On success, path contains original candidate indices in text order. When
 * capacity is too small, no path is written and needed receives the size.
 * Ties are resolved deterministically by candidate index. This function does
 * not tokenize, normalize text, select accent or generate speech. */
int reloq_jp_lattice_solve(ReloqJapaneseLatticeWorkspace *workspace,
                           size_t text_bytes, const ReloqJapaneseCandidate *candidates,
                           size_t count, ReloqJapaneseConnection connection,
                           void *context, size_t *path, size_t capacity,
                           size_t *needed, int64_t *total_cost);

#endif
