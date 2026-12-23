/* Boundary operations with the native fifi language callbacks. */
#include "delta_rules_fifi.h"
#include "reloq61_rule_calls_fifi.h"
#include "reloq61_boundaries.h"

static const struct reloq61_boundary_language boundaries = {
    .word_end = reloq_call_fifi_end_of_word,
    .punctuate = reloq_call_fifi_single_chars_to_punct,
    .copy = reloq_call_fifi_copy_string,
    .separation_count = 0
};

int32_t reloq_fifi_precedes_number(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    return reloq61_boundary(state, &boundaries, RELOQ_PRECEDES_NUMBER, (const int32_t[]){p1, p2});
}

int32_t reloq_fifi_is_afterslash_char(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    return reloq61_boundary(state, &boundaries, RELOQ_AFTER_SLASH, (const int32_t[]){p1, p2});
}

int32_t reloq_fifi_merge_adjacent_spaces(void *state,int32_t p0,int32_t p1)
{
    (void)p0;
    return reloq61_boundary(state, &boundaries, RELOQ_MERGE_SPACES, (const int32_t[]){p1});
}

int32_t reloq_fifi_insert_space(void *state,int32_t p0,int32_t p1)
{
    (void)p0;
    return reloq61_boundary(state, &boundaries, RELOQ_INSERT_SPACE, (const int32_t[]){p1});
}

int32_t reloq_fifi_separate_tokens(void *state,int32_t p0,int32_t p1)
{
    (void)p0;
    return reloq61_boundary(state, &boundaries, RELOQ_SEPARATE_TOKENS, (const int32_t[]){p1});
}

int32_t reloq_fifi_copy_token(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{
    (void)p0;
    return reloq61_boundary(state, &boundaries, RELOQ_COPY_TOKEN, (const int32_t[]){p1, p2, p3, p4});
}
