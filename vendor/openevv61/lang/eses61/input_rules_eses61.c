/* Direct token minimum selection for this language. */
#include "reloq61_input_counts.h"
static const struct reloq61_input_layout layout={
    .token_count_mode=3386,
    .normalized_end=1252, .counted_through=1260,
    .input_count=1200, .normalized_count=1212,
    .minimum_mode=3370, .ordinary_mode=3362,
    .short_minimum=1924, .long_minimum=1928
};
int32_t reloq_eses61_set_min_token_vals(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    (void)p0;
    return reloq61_input_minimum_spanish(state,p1,p2,p3,&layout);
}

/* Character and syllable projections use the shared direct reader. */
int32_t reloq_eses61_count_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count(state,p1,p2,p3,1);}
int32_t reloq_eses61_count_cumulative_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_accumulate_checked(state,p1,p2,p3,1);}
int32_t reloq_eses61_count_sylls(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count_checked(state,p1,p2,p3,7);}

/* Input accounting uses the same direct record reader as German and US English. */
int32_t reloq_eses61_count_normalized_inp(void *state,int32_t p0)
{(void)p0;return reloq61_input_normalized(state,&layout);}
int32_t reloq_eses61_count_unnormalized_inp(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_unnormalized(state,p1,p2,&layout);}
int32_t reloq_eses61_count_input(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_input_total(state,p1,&layout);}

/* Word and single-character ranges share the direct record reader. */
int32_t reloq_eses61_single_chars_count_inp(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_input_single(state,p1,p2,p3,p4,&layout);}
int32_t reloq_eses61_num_words_in_range(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_words_for_field(state,p1,p2,p3,2);}
int32_t reloq_eses61_num_tokens_in_range(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_tokens_for_field(state,p1,p2,p3,&layout,2);}

int32_t reloq_eses61_space(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_space(state,p1,p2);}
int32_t reloq_eses61_inside_orig_inp_token(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_input_inside(state,p1,2);}
int32_t reloq_eses61_mark_uppercase(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_uppercase(state,p1,p2);}
