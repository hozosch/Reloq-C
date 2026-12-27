/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "delta_rules_frca61.h"
#include "reloq61_rule_calls_frca61.h"
#include "reloq_voice_filter.h"
int32_t reloq_frca61_run_filters(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    delta_loc stream={0},value={0};
    if(!state||!p1||!p2||get_parm(state,&stream,EVV_AT(delta_loc *,p1),DK_SHORT2)||
       get_parm(state,&value,EVV_AT(delta_loc *,p2),DK_SHORT2))return 94;
    const unsigned char *fields=(const unsigned char *)state+DG_BASE;
    int16_t rate,female,head,scale,f4a,f4b,f5a,f5b;
    memcpy(&rate,fields+3208+10,2);memcpy(&female,fields+3208+12,2);
    memcpy(&head,fields+3208+14,2);memcpy(&scale,fields+3186,2);
    memcpy(&f4a,fields+3126,2);memcpy(&f4b,fields+3130,2);
    memcpy(&f5a,fields+3134,2);memcpy(&f5b,fields+3138,2);
    const struct reloq_voice_filter model={head,female,rate,scale,
        (f4a>0||f4b>0?1u<<3:0)|(f5a>0||f5b>0?1u<<4:0)};
    EVV_AT(delta_loc *,p2)->field=(int16_t)reloq_voice_filter_endpoint(&model,
        (unsigned)stream.field,value.field);
    return 0;
}

int32_t reloq_frca61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

int32_t reloq_frca61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,1046,bands,p8,p9,NULL))return 94;
    return reloq_call_frca61_doAF(state,p0,p7,p8,p9,p10,p11);
}
