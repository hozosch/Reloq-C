/* Direct token minimum selection for this language. */
#include "reloq61_input_counts.h"
static const struct reloq61_input_layout layout={
    .normalized_end=1260, .counted_through=1268,
    .input_count=1210, .normalized_count=1222,
    .minimum_mode=3370, .ordinary_mode=3362,
    .short_minimum=1932, .long_minimum=1936
};
int32_t reloq_itit61_set_min_token_vals(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    (void)p0;
    return reloq61_input_minimum(state,p1,p2,p3,&layout);
}

/* Character and syllable projections use the shared direct reader. */
int32_t reloq_itit61_count_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count(state,p1,p2,p3,1);}
int32_t reloq_itit61_count_cumulative_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_accumulate_checked(state,p1,p2,p3,1);}
int32_t reloq_itit61_count_sylls(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count_checked(state,p1,p2,p3,7);}

/* Input accounting uses the same direct record reader as German and US English. */
int32_t reloq_itit61_count_normalized_inp(void *state,int32_t p0)
{(void)p0;return reloq61_input_normalized(state,&layout);}
int32_t reloq_itit61_count_unnormalized_inp(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_unnormalized(state,p1,p2,&layout);}
int32_t reloq_itit61_count_input(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_input_total(state,p1,&layout);}
