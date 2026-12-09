/* Direct Chinese token and syllable minimum selection. */
#include "reloq61_input_counts.h"
static const struct reloq61_input_layout layout={
    .minimum_mode=3382, .ordinary_mode=3374,
    .short_minimum=1946, .long_minimum=1950
};
int32_t reloq_zhcn61_set_min_token_vals(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    (void)p0;
    return reloq61_input_minimum_east_asian(state,p1,p2,p3,&layout,3398,RELOQ61_MINIMUM_CHINESE);
}
int32_t reloq_zhcn61_set_chi_min_syll_vals(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    (void)p0;
    return reloq61_input_minimum_east_asian_special(state,p1,p2,p3,&layout,RELOQ61_MINIMUM_CHINESE);
}

/* Character and syllable projections use the shared direct reader. */
int32_t reloq_zhcn61_count_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count(state,p1,p2,p3,1);}
int32_t reloq_zhcn61_count_cumulative_chars(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_accumulate_checked(state,p1,p2,p3,1);}
int32_t reloq_zhcn61_count_sylls(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_input_count_checked(state,p1,p2,p3,7);}
