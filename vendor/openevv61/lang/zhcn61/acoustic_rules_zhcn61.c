/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "reloq61_spr_output.h"
#include "delta_rules_zhcn61.h"
#include "reloq61_rule_calls_zhcn61.h"
#include "reloq_voice_filter.h"
int32_t reloq_zhcn61_run_filters(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    delta_loc stream={0},value={0};
    if(!state||!p1||!p2||get_parm(state,&stream,EVV_AT(delta_loc *,p1),DK_SHORT2)||
       get_parm(state,&value,EVV_AT(delta_loc *,p2),DK_SHORT2))return 94;
    const unsigned char *fields=(const unsigned char *)state+DG_BASE;
    int16_t rate,female,head,scale,f4a,f4b,f5a,f5b;
    memcpy(&rate,fields+3120+10,2);memcpy(&female,fields+3120+12,2);
    memcpy(&head,fields+3120+14,2);memcpy(&scale,fields+3098,2);
    memcpy(&f4a,fields+3038,2);memcpy(&f4b,fields+3042,2);
    memcpy(&f5a,fields+3046,2);memcpy(&f5b,fields+3050,2);
    const struct reloq_voice_filter model={head,female,rate,scale,
        (f4a>0||f4b>0?1u<<3:0)|(f5a>0||f5b>0?1u<<4:0)};
    EVV_AT(delta_loc *,p2)->field=(int16_t)reloq_voice_filter_endpoint(&model,
        (unsigned)stream.field,value.field);
    return 0;
}

/* Word tone percentages act on integer targets. Keeping the percentage as
 * one ratio avoids expanding a high female target past signed 32 bits. */
int32_t reloq_zhcn61_chi_word_stress_tone(void *state,int32_t p0,int32_t p1)
{
    (void)p0;
    delta_loc tone={0};uint16_t stress;
    if(!reloq_scalar_begin(state)||!p1||
       get_parm(state,&tone,EVV_AT(delta_loc *,p1),DK_SHORT2))return 94;
    memcpy(&stress,(const char *)state+DG_BASE+222,sizeof stress);
    static const unsigned percent[]={95,95,100,110,120,120};
    int value=tone.field;
    if(stress<sizeof percent/sizeof *percent)
        value=(int)((int64_t)value*percent[stress]/100);
    EVV_AT(delta_loc *,p1)->field=(int16_t)value;
    return reloq_scalar_finish(state,0);
}

/* Mandarin /s/ can put its entire noise source on band four. Copy its
 * own target to band three only when the smaller voice cannot play it.
 * The /s/ in an affricate already has lower bands. Both scripts use
 * this planner. */
static int16_t sibilant_band(void *state,int16_t stream,int16_t value)
{
    if(stream!=24||value!=0)return value;
    const unsigned char *fields=(const unsigned char *)state+DG_BASE;
    int16_t rate,gender,head;
    memcpy(&rate,fields+3130,2);memcpy(&gender,fields+3132,2);
    memcpy(&head,fields+3134,2);
    if(reloq_voice_native_poles(gender,head,rate)!=3)return value;
    int32_t at;memcpy(&at,fields+712,4);
    struct reloq61_spr_phone phone;
    if(!reloq61_spr_phone_at(state,at,&phone)||reloq61_spr_feature(state,&phone,0)!=13)
        return value;
    int16_t fourth;memcpy(&fourth,fields+2866,2);
    return fourth>0?fourth:value;
}

int32_t reloq_zhcn61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_filtered_interval(state,p1,p2,p3,p4,sibilant_band);}

int32_t reloq_zhcn61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,958,bands,p8,p9,NULL))return 94;
    return reloq_call_zhcn61_doAF(state,p0,p7,p8,p9,p10,p11);
}
