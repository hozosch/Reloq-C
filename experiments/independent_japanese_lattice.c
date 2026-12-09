/* Independently written shortest-path search for a word-candidate lattice. */
#include "independent_japanese_lattice.h"
#include <stdlib.h>
#include <string.h>

#define NONE SIZE_MAX

void reloq_jp_lattice_dispose(ReloqJapaneseLatticeWorkspace *w)
{
    if (!w) return;
    free(w->by_start); free(w->by_end);
    free(w->next_start); free(w->next_end); free(w->previous); free(w->score);
    memset(w, 0, sizeof *w);
}

static size_t grown_capacity(size_t old, size_t need)
{
    size_t value = old ? old : 16;
    while (value < need) {
        if (value > SIZE_MAX / 2) return need;
        value *= 2;
    }
    return value;
}

static int reserve_positions(ReloqJapaneseLatticeWorkspace *w, size_t need)
{
    size_t cap;
    size_t *start, *end;
    if (need <= w->positions_capacity) return 1;
    cap = grown_capacity(w->positions_capacity, need);
    if (cap > SIZE_MAX / sizeof *start) return 0;
    start = malloc(cap * sizeof *start);
    end = malloc(cap * sizeof *end);
    if (!start || !end) { free(start); free(end); return 0; }
    free(w->by_start); free(w->by_end);
    w->by_start = start; w->by_end = end; w->positions_capacity = cap;
    return 1;
}

static int reserve_candidates(ReloqJapaneseLatticeWorkspace *w, size_t need)
{
    size_t cap;
    size_t *start, *end, *previous;
    int64_t *score;
    if (need <= w->candidates_capacity) return 1;
    cap = grown_capacity(w->candidates_capacity, need);
    if (cap > SIZE_MAX / sizeof *start || cap > SIZE_MAX / sizeof *score) return 0;
    start = malloc(cap * sizeof *start); end = malloc(cap * sizeof *end);
    previous = malloc(cap * sizeof *previous); score = malloc(cap * sizeof *score);
    if (!start || !end || !previous || !score) {
        free(start); free(end); free(previous); free(score); return 0;
    }
    free(w->next_start); free(w->next_end); free(w->previous); free(w->score);
    w->next_start = start; w->next_end = end; w->previous = previous;
    w->score = score; w->candidates_capacity = cap;
    return 1;
}

static int add_cost(int64_t base, int32_t part, int64_t *result)
{
    if ((part > 0 && base > INT64_MAX - part) ||
        (part < 0 && base < INT64_MIN - part)) return 0;
    *result = base + part;
    return *result != INT64_MAX; /* Reserved for an unreachable candidate. */
}

int reloq_jp_lattice_solve(ReloqJapaneseLatticeWorkspace *w, size_t text_bytes,
                           const ReloqJapaneseCandidate *nodes, size_t count,
                           ReloqJapaneseConnection connection, void *context,
                           size_t *path, size_t capacity, size_t *needed,
                           int64_t *total_cost)
{
    size_t best = NONE, length = 0;
    int64_t best_cost = INT64_MAX;
    int32_t edge;
    if (!w || !connection || !needed || !total_cost ||
        (!nodes && count) || (!path && capacity) || text_bytes > UINT32_MAX ||
        text_bytes == SIZE_MAX)
        return RELOQ_JP_LATTICE_INVALID;
    *needed = 0;
    *total_cost = 0;
    if (!text_bytes) {
        if (count) return RELOQ_JP_LATTICE_INVALID;
        if (!connection(context, 0, 0, &edge)) return RELOQ_JP_LATTICE_BAD_CONNECTION;
        *total_cost = edge;
        return RELOQ_JP_LATTICE_OK;
    }
    if (!reserve_positions(w, text_bytes + 1) || !reserve_candidates(w, count))
        return RELOQ_JP_LATTICE_NO_MEMORY;
    for (size_t i = 0; i <= text_bytes; ++i) w->by_start[i] = w->by_end[i] = NONE;
    for (size_t i = 0; i < count; ++i) {
        if (nodes[i].start >= nodes[i].end || nodes[i].end > text_bytes)
            return RELOQ_JP_LATTICE_INVALID;
        w->next_start[i] = w->by_start[nodes[i].start];
        w->by_start[nodes[i].start] = i;
        w->next_end[i] = w->by_end[nodes[i].end];
        w->by_end[nodes[i].end] = i;
        w->score[i] = INT64_MAX;
        w->previous[i] = NONE;
    }
    for (size_t pos = 0; pos < text_bytes; ++pos) {
        for (size_t i = w->by_start[pos]; i != NONE; i = w->next_start[i]) {
            int64_t candidate_cost, with_word;
            if (pos == 0) {
                if (!connection(context, 0, nodes[i].left_id, &edge))
                    return RELOQ_JP_LATTICE_BAD_CONNECTION;
                if (!add_cost(edge, nodes[i].word_cost, &with_word))
                    return RELOQ_JP_LATTICE_OVERFLOW;
                w->score[i] = with_word;
            } else {
                for (size_t p = w->by_end[pos]; p != NONE; p = w->next_end[p]) {
                    if (w->score[p] == INT64_MAX) continue;
                    if (!connection(context, nodes[p].right_id, nodes[i].left_id, &edge))
                        return RELOQ_JP_LATTICE_BAD_CONNECTION;
                    if (!add_cost(w->score[p], edge, &candidate_cost) ||
                        !add_cost(candidate_cost, nodes[i].word_cost, &with_word))
                        return RELOQ_JP_LATTICE_OVERFLOW;
                    if (with_word < w->score[i] ||
                        (with_word == w->score[i] && p < w->previous[i])) {
                        w->score[i] = with_word;
                        w->previous[i] = p;
                    }
                }
            }
        }
    }
    for (size_t i = w->by_end[text_bytes]; i != NONE; i = w->next_end[i]) {
        int64_t cost;
        if (w->score[i] == INT64_MAX) continue;
        if (!connection(context, nodes[i].right_id, 0, &edge))
            return RELOQ_JP_LATTICE_BAD_CONNECTION;
        if (!add_cost(w->score[i], edge, &cost)) return RELOQ_JP_LATTICE_OVERFLOW;
        if (cost < best_cost || (cost == best_cost && i < best)) {
            best = i; best_cost = cost;
        }
    }
    if (best == NONE) return RELOQ_JP_LATTICE_NO_PATH;
    for (size_t i = best; i != NONE; i = w->previous[i]) {
        if (++length > count) return RELOQ_JP_LATTICE_INVALID;
    }
    *needed = length;
    *total_cost = best_cost;
    if (capacity < length) return RELOQ_JP_LATTICE_SMALL_BUFFER;
    for (size_t i = best, out = length; i != NONE; i = w->previous[i])
        path[--out] = i;
    return RELOQ_JP_LATTICE_OK;
}
