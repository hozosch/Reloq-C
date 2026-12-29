/* Shared, direct C acoustic queue submission. */
#include <stdint.h>
#include "reloq61_acoustic_output.h"
#include "delta_rules_enus61.h"
#include "reloq61_rule_calls_enus61.h"
int32_t reloq_enus61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

#include "reloq61_scalar_state.h"
#include "reloq_voice_filter.h"

/* The active typed model can change through inline controls. Reading its
 * values for this endpoint preserves that behavior without retaining any
 * model-dependent output between requests. */
int16_t reloq_enus61_filter_endpoint(void *state,int16_t stream,int16_t value)
{
    const unsigned char *fields=(const unsigned char *)state+DG_BASE;
    int16_t rate,gender,head,scale,f4a,f4b,f5a,f5b;
    memcpy(&rate,fields+3196+10,2);memcpy(&gender,fields+3196+12,2);
    memcpy(&head,fields+3196+14,2);memcpy(&scale,fields+3174,2);
    memcpy(&f4a,fields+3114,2);memcpy(&f4b,fields+3118,2);
    memcpy(&f5a,fields+3122,2);memcpy(&f5b,fields+3126,2);
    struct reloq_voice_filter model={head,gender,rate,scale,
        (f4a>0||f4b>0?1u<<3:0)|(f5a>0||f5b>0?1u<<4:0)};
    return (int16_t)reloq_voice_filter_endpoint(&model,(unsigned)stream,value);
}

int32_t reloq_enus61_add_filtered_val(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6)
{
    (void)p0;(void)p5;(void)p6;
    /* The two position operands were registered but never read or changed.
     * Only stream, value and native begin/end time belong to this operation. */
    return reloq61_append_filtered_interval(state,p1,p2,p3,p4,reloq_enus61_filter_endpoint);
}

int32_t reloq_enus61_run_filters(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;delta_state *d=state;delta_loc stream={0},value={0};
    if(!d||!p1||!p2||get_parm(d,&stream,EVV_AT(delta_loc *,p1),DK_SHORT2)||
       get_parm(d,&value,EVV_AT(delta_loc *,p2),DK_SHORT2))return 94;
    EVV_AT(delta_loc *,p2)->field=reloq_enus61_filter_endpoint(d,stream.field,value.field);
    return 0;
}

#include "reloq61_segment_rules.h"
int32_t reloq_enus61_doF(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    static const struct reloq61_segment_layout timing={
        .phone_duration=2172,.phone_begin=1144,.phone_end=1152};
    (void)p0;
    return reloq61_segment_formant(state,&timing,reloq_enus61_filter_endpoint,p1,p2,p3);
}

int32_t reloq_enus61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,1046,bands,p8,p9,NULL))return 94;
    return reloq_call_enus61_doAF(state,p0,p7,p8,p9,p10,p11);
}

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3196,.first_formant=962,.primary=3670,.other_presets=3734
};
#define RELOQ61_VOICE(name) reloq_enus61_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_enus61_##name
#include "reloq61_step_bindings.h"

static const struct reloq61_contour_layout contour_layout={
    .origin=1168,.last_time=3140,.baseline=3372,
    .extent=3380,.next_time=3432,.initial_extent=3620
};
#define RELOQ61_CONTOUR(name) reloq_enus61_##name
#include "reloq61_contour_bindings.h"

#define RELOQ61_MELODY(name) reloq_enus61_##name
#define RELOQ61_TONE(name) reloq_call_enus61_##name
#define RELOQ61_MELODY_FIELDS 1226,1394,2068,1168,3224
#include "reloq61_melody_bindings.h"
