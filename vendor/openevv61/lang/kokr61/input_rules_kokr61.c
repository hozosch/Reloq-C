/* Direct Korean token minimum selection. */
#include "reloq61_input_counts.h"
static const struct reloq61_input_layout layout={
    .token_count_mode=3422,
    .normalized_end=1268, .counted_through=1276,
    .input_count=1216, .normalized_count=1228,
    .minimum_mode=3406, .ordinary_mode=3398,
    .short_minimum=1952, .long_minimum=1956
};
int32_t reloq_kokr61_set_min_token_vals(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    (void)p0;
    return reloq61_input_minimum_east_asian(state,p1,p2,p3,&layout,3426,RELOQ61_MINIMUM_KOREAN);
}
int32_t reloq_kokr61_set_kor_min_token_vals(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    (void)p0;
    return reloq61_input_minimum_east_asian_special(state,p1,p2,p3,&layout,RELOQ61_MINIMUM_KOREAN);
}

/* Character and syllable projections use the shared direct reader. */
int32_t reloq_kokr61_count_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count(state,p1,p2,p3,1);}
int32_t reloq_kokr61_count_cumulative_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_accumulate_checked(state,p1,p2,p3,1);}
int32_t reloq_kokr61_count_sylls(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count_checked(state,p1,p2,p3,7);}

/* Input accounting uses the same direct record reader as German and US English. */
int32_t reloq_kokr61_count_normalized_inp(void *state,int32_t p0)
{(void)p0;return reloq61_input_normalized(state,&layout);}
int32_t reloq_kokr61_count_unnormalized_inp(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_unnormalized(state,p1,p2,&layout);}
int32_t reloq_kokr61_count_input(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_input_total(state,p1,&layout);}

/* Word and single-character ranges share the direct record reader. */
int32_t reloq_kokr61_single_chars_count_inp(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_input_single(state,p1,p2,p3,p4,&layout);}
int32_t reloq_kokr61_num_words_in_range(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_words_for_field(state,p1,p2,p3,4);}
int32_t reloq_kokr61_num_tokens_in_range(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_tokens_for_field(state,p1,p2,p3,&layout,4);}

int32_t reloq_kokr61_space(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_space(state,p1,p2);}
int32_t reloq_kokr61_inside_orig_inp_token(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_input_inside(state,p1,4);}
int32_t reloq_kokr61_mark_uppercase(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_uppercase(state,p1,p2);}
