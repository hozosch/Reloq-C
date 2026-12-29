/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "delta_rules_jajp61.h"
#include "reloq61_rule_calls_jajp61.h"
#include "reloq_voice_filter.h"
#include "reloq61_segment_rules.h"

static const struct reloq61_segment_layout segments={
    .voice=3116,.frequency_scale=3094,.upper_poles=3034,
    .force_voicing=2054,.point_voicing=1100,.av_stream=942,.af_stream=950,
    .pole_stream=910,.zero_stream=914,.phone_boundary=720,
    .phone_begin=1052,.phone_end=1060,.phone_duration=2092,
    .speed_before=464,.speed_after=472,.nucleus=184,.unscaled=478,
    .minimum=2262,.short_minimum=2266,.short_pause=426,.pause=418,.pause_duration=3082,
    .focus=3394,.neutral=3370,.previous_focus=3382,.syllable_count=1802,
    .first_count=222,.stress=374,.ordinary_stress=354,.word_type=210,
    .phone_stream=2,.pause_phone=25,.pause_class=7,.nucleus_class=2,
    .speed_field=10,.cjk_timing=1
};
#define RELOQ61_SEGMENT(name) reloq_jajp61_##name
#include "reloq61_segment_bindings.h"

int32_t reloq_jajp61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

int32_t reloq_jajp61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,954,bands,p8,p9,NULL))return 94;
    return reloq_call_jajp61_doAF(state,p0,p7,p8,p9,p10,p11);
}

#include "reloq61_timing.h"
static const struct reloq61_timing timing={
    .segments=&segments,.target=2708,.language=3406,.selected=3370,
    .consonants=reloq_call_jajp61_jap_cons_durs,
    .vowels=reloq_call_jajp61_assign_jap_nuc_durs,
    .transition=reloq_call_jajp61_get_jap_trans_dur,
    .focus=reloq_call_jajp61_stretch_focus,
    .minimums=reloq_call_jajp61_apply_min_durs,
};
#define RELOQ61_TIMING(name) reloq_jajp61_##name
#include "reloq61_timing_bindings.h"

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3116,.first_formant=870,.primary=3878,.other_presets=3654,
    .selection={3406,3370}
};
#define RELOQ61_VOICE(name) reloq_jajp61_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_phone.h"
static const struct reloq61_phone_layout phones={
    .timing=&timing,.first_formant=870,
    .consonant=reloq_call_jajp61_jap_con_vals,
    .vowel=reloq_call_jajp61_stanjap_vals,
    .vowel_level=reloq_call_jajp61_get_stanjap_nuc_AV,
    .defaults=reloq_call_jajp61_set_seg_default_acoustic_vals,
    .nasal=reloq_call_jajp61_do_FTZ_FTP,
    .sonorant=reloq_call_jajp61_do_son_amps,
    .obstruent=reloq_call_jajp61_do_non_son_amps,
    .release=reloq_call_jajp61_do_release,
    .voicing=reloq_call_jajp61_doAV,
    .frication=reloq_call_jajp61_doAF,
    .resonance=reloq_call_jajp61_doF,
    .interval=reloq_call_jajp61_addStreamArraySsVal,
    .bandwidth=reloq_call_jajp61_add_filtered_val,
};
#define RELOQ61_PHONE(name) reloq_jajp61_##name
#include "reloq61_phone_bindings.h"

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_jajp61_##name
#include "reloq61_step_bindings.h"

static const struct reloq61_contour_layout contour_layout={
    .origin=1076,.last_time=3060,.baseline=3292,
    .extent=3300,.next_time=3352,.initial_extent=3540
};
#define RELOQ61_CONTOUR(name) reloq_jajp61_##name
#include "reloq61_contour_bindings.h"
