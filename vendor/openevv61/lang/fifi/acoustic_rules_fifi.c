/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "delta_rules_fifi.h"
#include "reloq61_rule_calls_fifi.h"
#include "reloq_voice_filter.h"
#include "reloq61_segment_rules.h"

static const struct reloq61_segment_layout segments={
    .voice=3092,.frequency_scale=3070,.upper_poles=3010,
    .force_voicing=2036,.point_voicing=1096,.av_stream=938,.af_stream=946,
    .pole_stream=906,.zero_stream=910,.phone_boundary=720,
    .phone_begin=1048,.phone_end=1056,.phone_duration=2076,
    .speed_before=464,.speed_after=472,.nucleus=184,.unscaled=478,
    .minimum=2246,.short_minimum=2250,.short_pause=426,.pause=418,.pause_duration=3058,
    .focus=3370,.neutral=3346,.previous_focus=3358,.syllable_count=1790,
    .first_count=222,.stress=374,.ordinary_stress=354,.word_type=210,
    .phone_stream=2,.pause_phone=36,.pause_class=7,.nucleus_class=1,
    .speed_field=9,.cjk_timing=0
};
#define RELOQ61_SEGMENT(name) reloq_fifi_##name
#include "reloq61_segment_bindings.h"

int32_t reloq_fifi_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

int32_t reloq_fifi_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,950,bands,p8,p9,NULL))return 94;
    return reloq_call_fifi_doAF(state,p0,p7,p8,p9,p10,p11);
}

#include "reloq61_timing.h"
static const struct reloq61_timing timing={
    .segments=&segments,.target=2684,.language=3386,.selected=3346,
    .consonants=reloq_call_fifi_fin_cons_durs,
    .vowels=reloq_call_fifi_assign_fin_nuc_durs,
    .transition=reloq_call_fifi_get_fin_trans_dur,
    .focus=reloq_call_fifi_stretch_focus,
    .minimums=reloq_call_fifi_apply_min_durs,
    .non_vowels=reloq_call_fifi_which_get_non_vowels,
};
#define RELOQ61_TIMING(name) reloq_fifi_##name
#include "reloq61_timing_bindings.h"

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3092,.first_formant=866,.primary=3558,.other_presets=3622
};
#define RELOQ61_VOICE(name) reloq_fifi_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_phone.h"
static const struct reloq61_phone_layout phones={
    .timing=&timing,.first_formant=866,
    .consonant=reloq_call_fifi_fin_con_vals,
    .vowel=reloq_call_fifi_stanfin_vals,
    .vowel_level=reloq_call_fifi_get_stanfin_nuc_AV,
    .defaults=reloq_call_fifi_set_seg_default_acoustic_vals,
    .nasal=reloq_call_fifi_do_FTZ_FTP,
    .sonorant=reloq_call_fifi_do_son_amps,
    .obstruent=reloq_call_fifi_do_non_son_amps,
    .release=reloq_call_fifi_do_release,
    .voicing=reloq_call_fifi_doAV,
    .frication=reloq_call_fifi_doAF,
    .resonance=reloq_call_fifi_doF,
    .interval=reloq_call_fifi_addStreamArraySsVal,
    .bandwidth=reloq_call_fifi_add_filtered_val,
};
#define RELOQ61_PHONE(name) reloq_fifi_##name
#include "reloq61_phone_bindings.h"

int32_t reloq_fifi_modulate_burst(void *state,int32_t p0,int32_t p1)
{return reloq61_phone_burst(state,&phones,p0,p1);}

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_fifi_##name
#include "reloq61_step_bindings.h"

static const struct reloq61_contour_layout contour_layout={
    .origin=1072,.last_time=3036,.baseline=3268,
    .extent=3276,.next_time=3328,.initial_extent=3508
};
#define RELOQ61_CONTOUR(name) reloq_fifi_##name
#include "reloq61_contour_bindings.h"

#define RELOQ61_MELODY(name) reloq_fifi_##name
#define RELOQ61_TONE(name) reloq_call_fifi_##name
#define RELOQ61_MELODY_FIELDS 1130,1298,1972,1072,3120
#include "reloq61_melody_bindings.h"
