/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "delta_rules_itit61.h"
#include "reloq61_rule_calls_itit61.h"
#include "reloq_voice_filter.h"
#include "reloq61_segment_rules.h"

static const struct reloq61_segment_layout segments={
    .voice=3108,.frequency_scale=3086,.upper_poles=3026,
    .force_voicing=2044,.point_voicing=1104,.av_stream=944,.af_stream=952,
    .pole_stream=912,.zero_stream=916,.phone_boundary=720,
    .phone_begin=1056,.phone_end=1064,.phone_duration=2084,
    .speed_before=464,.speed_after=472,.nucleus=184,.unscaled=478,
    .minimum=2254,.short_minimum=2258,.short_pause=426,.pause=418,.pause_duration=3074,
    .focus=3386,.neutral=3362,.previous_focus=3374,.syllable_count=1798,
    .first_count=222,.stress=374,.ordinary_stress=354,.word_type=210,
    .phone_stream=2,.pause_phone=34,.pause_class=10,.nucleus_class=1,
    .speed_field=0,.cjk_timing=0
};
#define RELOQ61_SEGMENT(name) reloq_itit61_##name
#include "reloq61_segment_bindings.h"

int32_t reloq_itit61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

int32_t reloq_itit61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,956,bands,p8,p9,NULL))return 94;
    return reloq_call_itit61_doAF(state,p0,p7,p8,p9,p10,p11);
}

#include "reloq61_timing.h"
static const struct reloq61_timing timing={
    .segments=&segments,.target=2700,.language=3382,.selected=3362,
    .consonants=reloq_call_itit61_ital_cons_durs,
    .vowels=reloq_call_itit61_assign_ital_nuc_durs,
    .transition=reloq_call_itit61_get_ital_trans_dur,
    .focus=reloq_call_itit61_stretch_focus,
    .minimums=reloq_call_itit61_apply_min_durs,
    .non_vowels=reloq_call_itit61_which_get_non_vowels,
};
#define RELOQ61_TIMING(name) reloq_itit61_##name
#include "reloq61_timing_bindings.h"

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3108,.first_formant=872,.primary=3578,.other_presets=3642
};
#define RELOQ61_VOICE(name) reloq_itit61_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_phone.h"
static const struct reloq61_phone_layout phones={
    .timing=&timing,.first_formant=872,
    .consonant=reloq_call_itit61_ital_con_vals,
    .vowel=reloq_call_itit61_stanital_vals,
    .vowel_level=reloq_call_itit61_get_stanital_nuc_AV,
    .defaults=reloq_call_itit61_set_seg_default_acoustic_vals,
    .nasal=reloq_call_itit61_do_FTZ_FTP,
    .sonorant=reloq_call_itit61_do_son_amps,
    .obstruent=reloq_call_itit61_do_non_son_amps,
    .release=reloq_call_itit61_do_release,
    .voicing=reloq_call_itit61_doAV,
    .frication=reloq_call_itit61_doAF,
    .resonance=reloq_call_itit61_doF,
    .interval=reloq_call_itit61_addStreamArraySsVal,
    .bandwidth=reloq_call_itit61_add_filtered_val,
};
#define RELOQ61_PHONE(name) reloq_itit61_##name
#include "reloq61_phone_bindings.h"

int32_t reloq_itit61_set_seg_default_acoustic_vals(void *state,int32_t p0)
{(void)p0;return reloq61_phone_defaults(state,&phones);}

int32_t reloq_itit61_modulate_burst(void *state,int32_t p0,int32_t p1)
{return reloq61_phone_burst(state,&phones,p0,p1);}

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_itit61_##name
#include "reloq61_step_bindings.h"

static const struct reloq61_contour_layout contour_layout={
    .origin=1080,.last_time=3052,.baseline=3284,
    .extent=3292,.next_time=3344,.initial_extent=3528
};
#define RELOQ61_CONTOUR(name) reloq_itit61_##name
#include "reloq61_contour_bindings.h"

#define RELOQ61_MELODY(name) reloq_itit61_##name
#define RELOQ61_TONE(name) reloq_call_itit61_##name
#define RELOQ61_MELODY_FIELDS 1138,1306,1980,1080,3136
#include "reloq61_melody_bindings.h"
