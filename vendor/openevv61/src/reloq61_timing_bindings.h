/* Typed duration entry points shared by native and traced dispatch.
 * Each adapter defines its timing layout and its own public symbols. */
#ifndef RELOQ61_TIMING_BINDINGS_H
#define RELOQ61_TIMING_BINDINGS_H
#include "reloq61_scalar_state.h"

int32_t RELOQ61_TIMING(assign_cons_durs)(void *state,int32_t p0,int32_t start,int32_t end)
{
    if(!reloq_scalar_begin(state)||!start||!end)return 94;
    if(reloq61_timing_selected(state,&timing))
        timing.consonants(state,p0,start,end);
    return reloq_scalar_finish(state,deltaErrorThrown(state)?94:0);
}
int32_t RELOQ61_TIMING(assign_nuc_durs)(void *state,int32_t p0)
{
    if(!reloq_scalar_begin(state))return 94;
    if(reloq61_timing_selected(state,&timing))timing.vowels(state,p0);
    return reloq_scalar_finish(state,deltaErrorThrown(state)?94:0);
}
int32_t RELOQ61_TIMING(assign_phone_durs)(void *state,int32_t p0)
{(void)p0;return reloq61_assign_phones(state,&timing);}

int32_t RELOQ61_TIMING(get_trans_dur)(void *state,int32_t p0,int32_t out)
{
    if(!reloq_scalar_begin(state)||!out)return 94;
    if(reloq61_timing_selected(state,&timing))timing.transition(state,p0,out);
    return reloq_scalar_finish(state,deltaErrorThrown(state)?94:0);
}
int32_t RELOQ61_TIMING(get_pause_trans_dur)(void *state,int32_t p0,int32_t out)
{(void)p0;return reloq61_duration_pause(state,out);}

int32_t RELOQ61_TIMING(setdur)(void *state,int32_t p0,int32_t ratio,int32_t bound)
{(void)p0;return reloq61_duration_limit(state,&timing,ratio,bound);}

int32_t RELOQ61_TIMING(scale_transdur)(void *state,int32_t p0,int32_t start,int32_t end,int32_t percent)
{(void)p0;return reloq61_duration_scale(state,start,end,percent);}

int32_t RELOQ61_TIMING(distribute_nucdur)(void *state,int32_t p0)
{(void)p0;return reloq61_distribute_duration(state,&timing);}

int32_t RELOQ61_TIMING(apply_min_durs)(void *state,int32_t p0,int32_t start,int32_t end)
{(void)p0;return reloq61_minimum_durations(state,&timing,start,end);}

#undef RELOQ61_TIMING
#endif
