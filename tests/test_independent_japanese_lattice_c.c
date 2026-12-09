/* Standalone safety checks for the experimental lattice search. */
#include <stdint.h>
#include <stdio.h>
#include "independent_japanese_lattice.h"

#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "Japanese lattice C check failed at %d\n", __LINE__); \
    return 1; \
} } while (0)

static int edge(void *context, uint32_t right, uint32_t left, int32_t *cost)
{
    (void)context;
    if (right > 3 || left > 3 || !cost) return 0;
    *cost = (right == 2 && left == 2) ? 100 : (int32_t)right - (int32_t)left;
    return 1;
}

static uint32_t random_value(uint32_t *state)
{
    *state = *state * 1664525u + 1013904223u;
    return *state;
}

int main(void)
{
    ReloqJapaneseLatticeWorkspace work = {0};
    ReloqJapaneseCandidate nodes[64];
    size_t path[64], needed = 0;
    int64_t total = 0;
    uint32_t seed = 81072026u;
    CHECK(reloq_jp_lattice_solve(&work, 0, NULL, 0, edge, NULL, NULL, 0,
                                 &needed, &total) == RELOQ_JP_LATTICE_OK);
    CHECK(!needed && total == 0);
    CHECK(reloq_jp_lattice_solve(NULL, 1, nodes, 0, edge, NULL, path, 64,
                                 &needed, &total) == RELOQ_JP_LATTICE_INVALID);
    CHECK(reloq_jp_lattice_solve(&work, 1, NULL, 1, edge, NULL, path, 64,
                                 &needed, &total) == RELOQ_JP_LATTICE_INVALID);
    CHECK(reloq_jp_lattice_solve(&work, 1, nodes, 0, edge, NULL, NULL, 1,
                                 &needed, &total) == RELOQ_JP_LATTICE_INVALID);
    for (unsigned iteration = 0; iteration < 3000; ++iteration) {
        uint32_t size = 1u + random_value(&seed) % 16u;
        size_t count = random_value(&seed) % 65u;
        for (size_t i = 0; i < count; ++i) {
            uint32_t start = random_value(&seed) % size;
            nodes[i].start = start;
            nodes[i].end = start + 1u + random_value(&seed) % (size - start);
            nodes[i].left_id = random_value(&seed) % 4u;
            nodes[i].right_id = random_value(&seed) % 4u;
            nodes[i].word_cost = (int32_t)(random_value(&seed) % 2001u) - 1000;
            nodes[i].payload = (uint32_t)i;
        }
        int status = reloq_jp_lattice_solve(&work, size, nodes, count, edge, NULL,
                                             path, 64, &needed, &total);
        CHECK(status == RELOQ_JP_LATTICE_OK || status == RELOQ_JP_LATTICE_NO_PATH);
        if (status == RELOQ_JP_LATTICE_OK) {
            uint32_t position = 0;
            CHECK(needed <= count);
            for (size_t i = 0; i < needed; ++i) {
                CHECK(path[i] < count && nodes[path[i]].start == position);
                position = nodes[path[i]].end;
            }
            CHECK(position == size);
        }
    }
    reloq_jp_lattice_dispose(&work);
    CHECK(!work.positions_capacity && !work.candidates_capacity);
    puts("Independent Japanese lattice: invalid arguments, random buffers and workspace cleanup passed");
    return 0;
}
