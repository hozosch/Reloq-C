/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "reloq61_spr_output.h"
#include "delta_rules_zhcn61.h"
#include "reloq61_rule_calls_zhcn61.h"
#include "reloq_voice_filter.h"
#include "reloq61_segment_rules.h"

static const struct reloq61_segment_layout segments={
    .voice=3120,.frequency_scale=3098,.upper_poles=3038,
    .force_voicing=2058,.point_voicing=1104,.av_stream=946,.af_stream=954,
    .pole_stream=914,.zero_stream=918,.phone_boundary=720,
    .phone_begin=1056,.phone_end=1064,.phone_duration=2096,
    .speed_before=464,.speed_after=472,.nucleus=184,.unscaled=478,
    .minimum=2266,.short_minimum=2270,.short_pause=426,.pause=418,.pause_duration=3086,
    .phone_stream=2,.pause_phone=46,.pause_class=9,.nucleus_class=1,
    .speed_field=0,.cjk_timing=1
};
#define RELOQ61_SEGMENT(name) reloq_zhcn61_##name
#include "reloq61_segment_bindings.h"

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

#include "reloq61_timing.h"
static const struct reloq61_timing timing={
    .segments=&segments,.target=2712,.language=3398,.selected=3374,
    .consonants=reloq_call_zhcn61_chi_cons_durs,
    .vowels=reloq_call_zhcn61_assign_chi_nuc_durs,
    .transition=reloq_call_zhcn61_get_chi_trans_dur,
    .focus=reloq_call_zhcn61_stretch_focus,
    .minimums=reloq_call_zhcn61_apply_min_durs,
    .non_vowels=reloq_call_zhcn61_which_get_non_vowels,
};
#define RELOQ61_TIMING(name) reloq_zhcn61_##name
#include "reloq61_timing_bindings.h"

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3120,.first_formant=874,.primary=3626,.other_presets=3658,
    .selection={3398,3374}
};
#define RELOQ61_VOICE(name) reloq_zhcn61_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_phone.h"
static const struct reloq61_phone_layout phones={
    .timing=&timing,.first_formant=874,
    .consonant=reloq_call_zhcn61_chi_con_vals,
    .vowel=reloq_call_zhcn61_stanchi_vals,
    .vowel_level=reloq_call_zhcn61_get_stanchi_nuc_AV,
    .defaults=reloq_call_zhcn61_set_seg_default_acoustic_vals,
    .nasal=reloq_call_zhcn61_do_FTZ_FTP,
    .sonorant=reloq_call_zhcn61_do_son_amps,
    .obstruent=reloq_call_zhcn61_do_non_son_amps,
    .release=reloq_call_zhcn61_do_release,
    .voicing=reloq_call_zhcn61_doAV,
    .frication=reloq_call_zhcn61_doAF,
    .resonance=reloq_call_zhcn61_doF,
    .interval=reloq_call_zhcn61_addStreamArraySsVal,
    .bandwidth=reloq_call_zhcn61_add_filtered_val,
};
#define RELOQ61_PHONE(name) reloq_zhcn61_##name
#include "reloq61_phone_bindings.h"

int32_t reloq_zhcn61_set_seg_default_acoustic_vals(void *state,int32_t p0)
{(void)p0;return reloq61_phone_defaults(state,&phones);}

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_zhcn61_##name
#include "reloq61_step_bindings.h"
