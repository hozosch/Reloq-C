/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "delta_rules_frca61.h"
#include "reloq61_rule_calls_frca61.h"
#include "reloq_voice_filter.h"
#include "reloq61_segment_rules.h"

static const struct reloq61_segment_layout segments={
    .voice=3208,.frequency_scale=3186,.upper_poles=3126,
    .force_voicing=2136,.point_voicing=1192,.av_stream=1034,.af_stream=1042,
    .pole_stream=1002,.zero_stream=1006,.phone_boundary=720,
    .phone_begin=1144,.phone_end=1152,.phone_duration=2176,
    .speed_before=464,.speed_after=472,.nucleus=184,.unscaled=478,
    .minimum=2346,.short_minimum=2350,.short_pause=426,.pause=418,.pause_duration=3174,
    .focus=3486,.neutral=3462,.previous_focus=3474,.syllable_count=1890,
    .first_count=222,.stress=374,.ordinary_stress=354,.word_type=210,
    .phone_stream=2,.pause_phone=48,.pause_class=7,.nucleus_class=1,
    .speed_field=0,.cjk_timing=0
};
#define RELOQ61_SEGMENT(name) reloq_frca61_##name
#include "reloq61_segment_bindings.h"

int32_t reloq_frca61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

int32_t reloq_frca61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,1046,bands,p8,p9,NULL))return 94;
    return reloq_call_frca61_doAF(state,p0,p7,p8,p9,p10,p11);
}

#include "reloq61_timing.h"
static const struct reloq61_timing timing={
    .segments=&segments,.target=2800,.language=3474,.selected=3462,
    .consonants=reloq_call_frca61_fren_cons_durs,
    .vowels=reloq_call_frca61_assign_fren_nuc_durs,
    .transition=reloq_call_frca61_get_fren_trans_dur,
    .focus=reloq_call_frca61_stretch_focus,
    .minimums=reloq_call_frca61_apply_min_durs,
    .non_vowels=reloq_call_frca61_which_get_non_vowels,
};
#define RELOQ61_TIMING(name) reloq_frca61_##name
#include "reloq61_timing_bindings.h"

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3208,.first_formant=962,.primary=3686,.other_presets=3750,
    .selection={3474,3462,2318,2286}
};
#define RELOQ61_VOICE(name) reloq_frca61_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_phone.h"
static const struct reloq61_phone_layout phones={
    .timing=&timing,.first_formant=962,
    .consonant=reloq_call_frca61_fren_con_vals,
    .vowel=reloq_call_frca61_stanfren_vals,
    .vowel_level=reloq_call_frca61_get_stanfren_nuc_AV,
    .defaults=reloq_call_frca61_set_seg_default_acoustic_vals,
    .nasal=reloq_call_frca61_do_FTZ_FTP,
    .sonorant=reloq_call_frca61_do_son_amps,
    .obstruent=reloq_call_frca61_do_non_son_amps,
    .release=reloq_call_frca61_do_release,
    .voicing=reloq_call_frca61_doAV,
    .frication=reloq_call_frca61_doAF,
    .resonance=reloq_call_frca61_doF,
    .interval=reloq_call_frca61_addStreamArraySsVal,
    .bandwidth=reloq_call_frca61_add_filtered_val,
};
#define RELOQ61_PHONE(name) reloq_frca61_##name
#include "reloq61_phone_bindings.h"

int32_t reloq_frca61_set_seg_default_acoustic_vals(void *state,int32_t p0)
{(void)p0;return reloq61_phone_defaults(state,&phones);}

int32_t reloq_frca61_modulate_burst(void *state,int32_t p0,int32_t p1)
{return reloq61_phone_burst(state,&phones,p0,p1);}

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_frca61_##name
#include "reloq61_step_bindings.h"

static const struct reloq61_contour_layout contour_layout={
    .origin=1168,.last_time=3152,.baseline=3384,
    .extent=3392,.next_time=3444,.initial_extent=3636
};
#define RELOQ61_CONTOUR(name) reloq_frca61_##name
#include "reloq61_contour_bindings.h"

#define RELOQ61_MELODY(name) reloq_frca61_##name
#define RELOQ61_TONE(name) reloq_call_frca61_##name
#define RELOQ61_MELODY_FIELDS 1226,1394,2072,1168,3236
#include "reloq61_melody_bindings.h"
