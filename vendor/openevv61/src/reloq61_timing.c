/* Shared planning of the onset, nucleus and coda of one syllable. */
#include "reloq61_timing.h"
#include "reloq61_duration_math.h"
#include "reloq61_scalar_state.h"
#include "delta_rules_c.h"

/* The duration track uses whole milliseconds. The target uses 1/10000
 * ms. Keep fractional time until the final division. */
enum { MILLISECONDS=8, TICKS_PER_MS=10000 };
static void timing_range(delta_state *d,const delta_loc *a,const delta_loc *b)
{
    delta_token first={.value=a->value},last={.value=b->value};
    lpta_rpta_loadp(d,&first,&last);
}
static int measure_ms(delta_state *d,const delta_loc *a,const delta_loc *b)
{
    delta_loc ms={.kind=DK_SHORT2};
    timing_range(d,a,b);
    dur_expr(d,MILLISECONDS,&ms);
    return ms.field;
}
static int16_t whole_ms(int64_t ticks)
{
    return (int16_t)((ticks+(ticks>0?1:-1))/TICKS_PER_MS);
}

/* Reserve the existing consonants and any already timed vowel components.
 * Give the available time to the first phone of the nucleus. If the
 * surrounding phones exhaust the target, scale the span proportionally
 * and make space for the shortest permitted vowel. */
static int plan_nucleus(delta_state *d,const struct reloq61_timing *t)
{
    const struct reloq61_segment_layout *layout=t->segments;
    unsigned char *g=(unsigned char *)d+DG_BASE;
    /* Sync and fixed-point locations start four bytes before their values. */
    delta_loc *nucleus=(delta_loc *)(g+264-4),*nucleus_end=(delta_loc *)(g+272-4);
    delta_loc *left=(delta_loc *)(g+280-4),*right=(delta_loc *)(g+288-4);
    delta_loc *split=(delta_loc *)(g+layout->phone_boundary-4);
    delta_loc *target=(delta_loc *)(g+t->target-4);
    int16_t minimum;
    int32_t speed;
    memcpy(&minimum,g+layout->minimum,sizeof minimum);
    memcpy(&speed,g+layout->speed_before,sizeof speed);
    int outside=measure_ms(d,left,nucleus);
    outside+=measure_ms(d,nucleus_end,right);
    if(t->non_vowels)t->non_vowels(d,EVV_REF(d));
    delta_token first={.value=nucleus->value};
    lpta_loadp(d,&first);
    if(!setscan_r(d,layout->phone_stream)&&!advance_tok(d))
        split->value=EVV_AT(delta_vars *,d->vars)->scan_ptr;
    int total=measure_ms(d,left,right);
    if(t->adjust)t->adjust(d,target,0);
    t->focus(d,EVV_REF(d),EVV_REF(target));
    if(layout->cjk_timing)speed=reloq61_cjk_duration_factor(d,speed);
    target->value=delta_scale_percent(target->value,speed);
    if(t->adjust)t->adjust(d,target,1);
    delta_loc vowel={.kind=DK_SHORT2,.field=minimum};
    if(target->value<(int32_t)total*TICKS_PER_MS&&total>0) {
        /* Round the compression ratio to 1/10000 of one percent. */
        int32_t ratio=delta_muldiv(target->value,100,total,1);
        int32_t scaled=delta_muldiv(total,ratio,100,1);
        delta_loc ms={.kind=DK_SHORT2,.field=whole_ms(scaled)};
        timing_range(d,left,right);
        if(dur_ass61(d,MILLISECONDS,&ms,0))return 94;
        ms.field=(int16_t)(measure_ms(d,left,right)-minimum);
        timing_range(d,left,right);
        if(dur_ass61(d,MILLISECONDS,&ms,0))return 94;
    } else {
        delta_token last={.value=nucleus_end->value};
        lpta_loadp(d,&first);
        int has_timing=1;
        if(!setscan_r(d,MILLISECONDS)) {
            lpta_loadp(d,&last);
            has_timing=test_ptr(d)!=0;
        }
        if(has_timing)outside+=measure_ms(d,nucleus,nucleus_end);
        vowel.field=whole_ms((int64_t)target->value-outside*TICKS_PER_MS);
    }
    timing_range(d,nucleus,split);
    if(insert_2ptv(d,MILLISECONDS,&vowel,0))return 94;
    t->minimums(d,EVV_REF(d),EVV_REF(left),EVV_REF(right));
    return 0;
}

/* Map the two existing boundaries onto the duration track. Between two
 * real phones there may also be extra timing points, for which the short
 * minimum is appropriate. Measure each interval exactly once. */
static int32_t duration_boundary(delta_state *d,int32_t ref)
{
    delta_loc result={.kind=DK_SYNC};
    lpta_loadpn(d,EVV_AT(const delta_token *,ref));
    lpta_mover(d,MILLISECONDS);
    lpta_storep(d,&result);
    return result.value;
}
static int clamp_intervals(delta_state *d,const struct reloq61_timing *t,
                           int32_t left,int32_t right)
{
    const struct reloq61_segment_layout *layout=t->segments;
    const unsigned char *g=(const unsigned char *)d+DG_BASE;
    int16_t minimum,short_minimum;
    memcpy(&minimum,g+layout->minimum,sizeof minimum);
    memcpy(&short_minimum,g+layout->short_minimum,sizeof short_minimum);
    int32_t at=duration_boundary(d,left),end=duration_boundary(d,right);
    if(!at||!end)return 94;
    /* Same upper bound as a native record walk in delta.c. */
    for(unsigned steps=0;at!=end&&steps<200000;++steps) {
        int32_t node=vgetsc(d,0,0,at,MILLISECONDS);
        if(!node||node==at)return 94;
        if(*EVV_AT(const int32_t *,node)&2) {at=node;continue;}
        int32_t next=EVV_AT(const int32_t *,node)[1]&~3;
        if(!next||next==at)return 94;
        int16_t duration;
        void *record=TFLDS(EVV_AT(void *,node));
        memcpy(&duration,delta_record_field(&vstmtbl[MILLISECONDS],0,record),sizeof duration);
        if(duration<minimum) {
            delta_token first={.value=at},last={.value=next};
            lpta_loadp(d,&first);
            int16_t limit=!setscan_r(d,layout->phone_stream)&&!advanc(d)?
                short_minimum:minimum;
            if(duration<limit) {
                delta_loc ms={.kind=DK_SHORT2,.field=limit};
                lpta_rpta_loadp(d,&first,&last);
                if(insert_2ptv(d,MILLISECONDS,&ms,0))return 94;
            }
        }
        at=next;
    }
    return at==end?0:94;
}

/* Insertions can trigger provider recovery. Keep that boundary local to
 * the two operations that edit the duration track. */
static int32_t edit_track(void *state,const struct reloq61_timing *t,int32_t left,int32_t right)
{
    delta_state *d=state;
    if(!d||!d->vars||deltaErrorThrown(d))return 94;
    delta_rule_block *scope=evv_frame_push(sizeof *scope);
    if(!scope)return 94;
    memset(scope,0,sizeof *scope);
    volatile int entered=0,status=94;
    if(EVV_LAND_SAVE((intptr_t)scope->landing))goto done;
    if(ventproc(d,&scope->rec,scope->fence[0],scope->fence[1],
                scope->fence[2],scope->landing))goto done;
    entered=1;
    fence(d,0,NULL);
    EVV_AT(delta_vars *,d->vars)->testing=0;
    status=left?clamp_intervals(d,t,left,right):plan_nucleus(d,t);
done:
    if(entered&&vretproc(d,status?94:1))status=94;
    evv_land_forget((uintptr_t)scope,(uintptr_t)scope+sizeof *scope);
    evv_frame_pop(scope);
    return status;
}

int32_t reloq61_distribute_duration(void *state,const struct reloq61_timing *t)
{return edit_track(state,t,0,0);}
int32_t reloq61_minimum_durations(void *state,const struct reloq61_timing *t,int32_t left,int32_t right)
{return left&&right?edit_track(state,t,left,right):94;}

static int read_operand(delta_state *d,delta_loc *dst,int32_t ref,int16_t type)
{
    return !ref||get_parm(d,dst,EVV_AT(delta_loc *,ref),type);
}

/* A shortening operation has a lower bound. A lengthening operation
 * has an upper bound. The limit is supplied in whole milliseconds. */
int32_t reloq61_duration_limit(void *state,const struct reloq61_timing *t,
    int32_t ratio_arg,int32_t limit_arg)
{
    if(!reloq_scalar_begin(state))return 94;
    delta_loc ratio={0},limit={0};
    if(read_operand(state,&ratio,ratio_arg,DK_FIXED)||
       read_operand(state,&limit,limit_arg,DK_SHORT2))return reloq_scalar_finish(state,94);
    unsigned char *field=(unsigned char *)state+DG_BASE+t->target;
    int32_t value,bound=(int32_t)limit.field*TICKS_PER_MS;
    memcpy(&value,field,sizeof value);
    value=delta_muldiv(value,ratio.value,TICKS_PER_MS,1);
    if(ratio.value<TICKS_PER_MS?value<bound:value>bound)value=bound;
    memcpy(field,&value,sizeof value);
    return reloq_scalar_finish(state,0);
}

int32_t reloq61_duration_pause(void *state,int32_t out)
{
    if(!reloq_scalar_begin(state))return 94;
    delta_loc ms={0};
    if(read_operand(state,&ms,out,DK_SHORT2))return reloq_scalar_finish(state,94);
    EVV_AT(delta_loc *,out)->field=1;
    return reloq_scalar_finish(state,0);
}

int32_t reloq61_duration_scale(void *state,int32_t first,int32_t last,int32_t percent)
{
    if(!reloq_scalar_begin(state))return 94;
    delta_state *d=state;
    delta_loc scale={0};
    if(!first||!last||read_operand(d,&scale,percent,DK_SHORT2))return reloq_scalar_finish(state,94);
    /* No token edits occur here. Borrow the existing, registered syncs
     * instead of registering temporary pointers for this calculation. */
    const delta_loc *left=EVV_AT(const delta_loc *,first),*right=EVV_AT(const delta_loc *,last);
    delta_tpos before=d->lpta,after=d->rpta;
    int duration=measure_ms(d,left,right);
    int16_t scaled=whole_ms((int64_t)duration*scale.field*100);
    delta_loc ms={.kind=DK_SHORT2,.field=scaled>0?scaled:1};
    timing_range(d,left,right);
    int status=dur_ass61(d,MILLISECONDS,&ms,0);
    d->lpta=before;d->rpta=after;
    return reloq_scalar_finish(d,status?94:0);
}

int reloq61_timing_selected(void *state,const struct reloq61_timing *t)
{
    const unsigned char *g=(const unsigned char *)state+DG_BASE;
    int16_t language,selected;
    memcpy(&language,g+t->language,sizeof language);
    memcpy(&selected,g+t->selected,sizeof selected);
    return language==selected;
}

int32_t reloq61_assign_phones(void *state,const struct reloq61_timing *t)
{
    if(!reloq_scalar_begin(state))return 94;
    if(reloq61_timing_selected(state,t)) {
        const unsigned char *g=(const unsigned char *)state+DG_BASE;
        /* These four sync locations have the same record positions in
         * every adapter, including languages with a separate phone stream. */
        int32_t onset=EVV_REF(g+248-4),end=EVV_REF(g+256-4);
        int32_t nucleus=EVV_REF(g+264-4),coda=EVV_REF(g+272-4);
        int32_t ref=EVV_REF(state);
        t->consonants(state,ref,onset,nucleus);
        t->consonants(state,ref,coda,end);
        t->vowels(state,ref);
    }
    return reloq_scalar_finish(state,deltaErrorThrown(state)?94:0);
}
