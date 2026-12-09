/* Written for the independently sourced Japanese research frontend.
 * Unknown-token grouping was checked against MeCab's public implementation;
 * see data/japanese_independent/MECAB-COPYING for its upstream notices. */
#include "independent_japanese_analyzer.h"
#include "independent_japanese_unknown.h"
#include <limits.h>
#include <stdlib.h>
#include <string.h>

#define MAX_TEXT 8192u
#define MAX_CANDIDATES 1000000u
#define GROUP_LIMIT 24u

typedef struct { uint32_t start, end, next_nonspace; RjpCharacterInfo info; } Character;

void rjp_analyzer_dispose(RjpAnalyzer *a)
{
    if (!a) return;
    free(a->characters); free(a->candidates); free(a->metadata); free(a->path);
    reloq_jp_lattice_dispose(&a->lattice);
    memset(a, 0, sizeof *a);
}

static size_t grow(size_t old, size_t need)
{
    size_t cap = old ? old : 32;
    while (cap < need) {
        if (cap > SIZE_MAX / 2) return need;
        cap *= 2;
    }
    return cap;
}

/* Reject overlong forms, isolated continuations, surrogate code points and
 * values beyond Unicode, rather than silently changing the source text. */
static int scalar(const unsigned char *s, size_t left, uint32_t *value, size_t *width)
{
    uint32_t cp;
    size_t n;
    if (!left) return 0;
    if (s[0] < 0x80) { *value = s[0]; *width = 1; return 1; }
    if (s[0] >= 0xc2 && s[0] <= 0xdf) { cp = s[0] & 31u; n = 2; }
    else if (s[0] >= 0xe0 && s[0] <= 0xef) { cp = s[0] & 15u; n = 3; }
    else if (s[0] >= 0xf0 && s[0] <= 0xf4) { cp = s[0] & 7u; n = 4; }
    else return 0;
    if (n > left) return 0;
    for (size_t i = 1; i < n; ++i) {
        if ((s[i] & 0xc0u) != 0x80u) return 0;
        cp = (cp << 6) | (s[i] & 63u);
    }
    if ((n == 3 && cp < 0x800u) || (n == 4 && cp < 0x10000u) ||
        cp > 0x10ffffu || (cp >= 0xd800u && cp <= 0xdfffu)) return 0;
    *value = cp; *width = n;
    return 1;
}

static int reserve_characters(RjpAnalyzer *a, size_t n)
{
    size_t cap;
    void *p;
    if (n <= a->character_capacity) return 1;
    cap = grow(a->character_capacity, n);
    if (cap > SIZE_MAX / sizeof(Character)) return 0;
    p = realloc(a->characters, cap * sizeof(Character));
    if (!p) return 0;
    a->characters = p; a->character_capacity = cap;
    return 1;
}

static int reserve_candidates(RjpAnalyzer *a, size_t n)
{
    size_t cap;
    ReloqJapaneseCandidate *c;
    RjpAnalysisToken *m;
    if (n <= a->candidate_capacity) return 1;
    cap = grow(a->candidate_capacity, n);
    if (cap > MAX_CANDIDATES) cap = MAX_CANDIDATES;
    if (cap < n || cap > SIZE_MAX / sizeof *c || cap > SIZE_MAX / sizeof *m) return 0;
    c = malloc(cap * sizeof *c); m = malloc(cap * sizeof *m);
    if (!c || !m) { free(c); free(m); return 0; }
    if (a->candidate_count) {
        memcpy(c, a->candidates, a->candidate_count * sizeof *c);
        memcpy(m, a->metadata, a->candidate_count * sizeof *m);
    }
    free(a->candidates); free(a->metadata);
    a->candidates = c; a->metadata = m; a->candidate_capacity = cap;
    return 1;
}

static int integer(const char *s, int32_t *out)
{
    int negative = 0;
    uint64_t value = 0, limit;
    if (!s || !*s) return 0;
    if (*s == '-') { negative = 1; ++s; }
    if (!*s) return 0;
    limit = negative ? (uint64_t)INT32_MAX + 1u : INT32_MAX;
    for (; *s; ++s) {
        unsigned digit = (unsigned char)*s - '0';
        if (digit > 9 || value > (limit - digit) / 10u) return 0;
        value = value * 10u + digit;
    }
    *out = negative ? (int32_t)(-(int64_t)value) : (int32_t)value;
    return 1;
}

static int append(RjpAnalyzer *a, const ReloqJapaneseMatrix *matrix,
                  uint32_t start, uint32_t surface_start, uint32_t end,
                  uint32_t left, uint32_t right, int32_t cost,
                  uint32_t record, uint32_t category, uint32_t unknown_index,
                  int is_unknown)
{
    size_t i = a->candidate_count;
    if (left >= matrix->left_count || right >= matrix->right_count) return RJP_ANALYZE_BAD_DATA;
    if (i >= MAX_CANDIDATES) return RJP_ANALYZE_TOO_LARGE;
    if (!reserve_candidates(a, i + 1)) return RJP_ANALYZE_NO_MEMORY;
    a->candidates[i] = (ReloqJapaneseCandidate){start, end, left, right, cost, (uint32_t)i};
    a->metadata[i] = (RjpAnalysisToken){start, surface_start, end, record, category, unknown_index, is_unknown};
    ++a->candidate_count;
    return RJP_ANALYZE_OK;
}

static int append_unknown(RjpAnalyzer *a, const ReloqJapaneseMatrix *matrix,
                          uint32_t start, uint32_t surface_start, uint32_t end,
                          uint32_t category)
{
    size_t n = rjp_unknown_count(category);
    if (!n || n > UINT32_MAX) return RJP_ANALYZE_BAD_DATA;
    for (size_t i = 0; i < n; ++i) {
        const RjpUnknownRow *row = rjp_unknown_row(category, i);
        int result;
        if (!row) return RJP_ANALYZE_BAD_DATA;
        result = append(a, matrix, start, surface_start, end, row->left_id,
                        row->right_id, row->word_cost, 0, category, (uint32_t)i, 1);
        if (result) return result;
    }
    return RJP_ANALYZE_OK;
}

int rjp_analyze(RjpAnalyzer *a, const ReloqJapaneseLexicon *dict,
                const ReloqJapaneseMatrix *matrix, size_t max_key,
                const char *text, size_t bytes, RjpAnalysisToken *tokens,
                size_t capacity, size_t *needed, int64_t *total, size_t *trailing)
{
    Character *chars;
    size_t count = 0, effective, path_length = 0;
    int result;
    if (!a || !dict || !dict->bytes || !matrix || !matrix->bytes || !max_key ||
        (!text && bytes) || (!tokens && capacity) || !needed || !total || !trailing)
        return RJP_ANALYZE_INVALID;
    *needed = 0; *total = 0; *trailing = 0; a->candidate_count = 0;
    if (bytes > MAX_TEXT) return RJP_ANALYZE_TOO_LARGE;
    if (!reserve_characters(a, bytes ? bytes : 1)) return RJP_ANALYZE_NO_MEMORY;
    chars = a->characters;
    for (size_t p = 0; p < bytes;) {
        uint32_t cp; size_t width;
        if (!scalar((const unsigned char *)text + p, bytes - p, &cp, &width))
            return RJP_ANALYZE_INVALID_UTF8;
        chars[count].start = (uint32_t)p; chars[count].end = (uint32_t)(p + width);
        if (!rjp_character_info(cp, &chars[count].info)) return RJP_ANALYZE_INVALID_UTF8;
        ++count; p += width;
    }
    effective = count;
    /* The independent source defines SPACE by the same class as U+0020. */
    RjpCharacterInfo space;
    if (!rjp_character_info(0x20, &space)) return RJP_ANALYZE_BAD_DATA;
    while (effective && (chars[effective - 1].info.mask & space.mask)) --effective;
    *trailing = bytes - (effective ? chars[effective - 1].end : 0);
    {
        size_t next = effective;
        for (size_t i = effective; i-- > 0;) {
            if (!(chars[i].info.mask & space.mask)) next = i;
            chars[i].next_nonspace = (uint32_t)next;
        }
    }
    for (size_t p = 0; p < effective; ++p) {
        size_t first = chars[p].next_nonspace, known_before = a->candidate_count;
        const RjpCharacterInfo *info;
        uint32_t start = chars[p].start, surface;
        if (first == effective) continue;
        surface = chars[first].start;
        info = &chars[first].info;
        for (size_t end = first; end < effective; ++end) {
            size_t length = chars[end].end - surface;
            ReloqJapaneseLexiconRange range;
            if (length > max_key) break;
            if (!reloq_jp_lexicon_find(dict, text + surface, length, &range)) continue;
            for (uint32_t j = 0; j < range.count; ++j) {
                ReloqJapaneseLexiconRow row;
                int32_t left, right, cost;
                if (!reloq_jp_lexicon_row(dict, range, j, &row) ||
                    !integer(row.field[0], &left) || !integer(row.field[1], &right) ||
                    !integer(row.field[2], &cost) || left < 0 || right < 0)
                    return RJP_ANALYZE_BAD_DATA;
                result = append(a, matrix, start, surface, chars[end].end,
                                (uint32_t)left, (uint32_t)right, cost,
                                range.first + j, 0, 0, 0);
                if (result) return result;
            }
        }
        if (a->candidate_count == known_before || info->invoke) {
            size_t group_end = 0;
            if (info->group) {
                size_t end = first + 1;
                uint32_t prior_mask = info->mask;
                /* Once a group is longer than the reference grouping limit,
                 * its endpoint cannot duplicate any of the short candidates
                 * described by the source's four-bit length field. */
                while (end < effective && end - (first + 1) <= GROUP_LIMIT &&
                       (prior_mask & chars[end].info.mask)) {
                    prior_mask = chars[end].info.mask; ++end;
                }
                if (end - (first + 1) <= GROUP_LIMIT) {
                    group_end = end;
                    result = append_unknown(a, matrix, start, surface,
                                            chars[end - 1].end, info->primary);
                    if (result) return result;
                }
            }
            for (size_t n = 1, end = first + 1; n <= info->length && end <= effective; ++n) {
                if (end != group_end) {
                    result = append_unknown(a, matrix, start, surface,
                                            chars[end - 1].end, info->primary);
                    if (result) return result;
                }
                if (end == effective || !(info->mask & chars[end].info.mask)) break;
                ++end;
            }
            if (a->candidate_count == known_before) {
                result = append_unknown(a, matrix, start, surface,
                                        chars[first].end, info->primary);
                if (result) return result;
            }
        }
    }
    if (a->path_capacity < effective) {
        size_t cap = grow(a->path_capacity, effective);
        size_t *p;
        if (cap > SIZE_MAX / sizeof *p) return RJP_ANALYZE_NO_MEMORY;
        p = realloc(a->path, cap * sizeof *p);
        if (!p) return RJP_ANALYZE_NO_MEMORY;
        a->path = p; a->path_capacity = cap;
    }
    result = reloq_jp_lattice_solve(&a->lattice,
                 effective ? chars[effective - 1].end : 0, a->candidates,
                 a->candidate_count, reloq_jp_matrix_connection, (void *)matrix,
                 a->path, a->path_capacity, &path_length, total);
    if (result == RELOQ_JP_LATTICE_NO_MEMORY) return RJP_ANALYZE_NO_MEMORY;
    if (result == RELOQ_JP_LATTICE_NO_PATH) return RJP_ANALYZE_NO_PATH;
    if (result != RELOQ_JP_LATTICE_OK) return RJP_ANALYZE_BAD_DATA;
    *needed = path_length;
    if (capacity < path_length) return RJP_ANALYZE_SMALL_BUFFER;
    for (size_t i = 0; i < path_length; ++i) tokens[i] = a->metadata[a->path[i]];
    return RJP_ANALYZE_OK;
}
