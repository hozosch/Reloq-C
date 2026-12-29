/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "delta_rules_engb61.h"
#include "reloq61_rule_calls_engb61.h"
#include "reloq_voice_filter.h"
#include "reloq61_segment_rules.h"

static const struct reloq61_segment_layout segments={
    .voice=3196,.frequency_scale=3174,.upper_poles=3114,
    .force_voicing=2132,.point_voicing=1192,.av_stream=1034,.af_stream=1042,
    .pole_stream=1002,.zero_stream=1006,.phone_boundary=720,
    .phone_begin=1144,.phone_end=1152,.phone_duration=2172,
    .speed_before=464,.speed_after=472,.nucleus=184,.unscaled=478,
    .minimum=2342,.short_minimum=2346,.short_pause=426,.pause=418,.pause_duration=3162,
    .focus=3474,.neutral=3450,.previous_focus=3462,.syllable_count=1886,
    .first_count=222,.stress=374,.ordinary_stress=354,.word_type=210,
    .phone_stream=2,.pause_phone=51,.pause_class=9,.nucleus_class=1,
    .speed_field=10,.cjk_timing=0
};
#define RELOQ61_SEGMENT(name) reloq_engb61_##name
#include "reloq61_segment_bindings.h"

int32_t reloq_engb61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

int32_t reloq_engb61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,1046,bands,p8,p9,NULL))return 94;
    return reloq_call_engb61_doAF(state,p0,p7,p8,p9,p10,p11);
}

#include "reloq61_timing.h"
static const struct reloq61_timing timing={
    .segments=&segments,.target=2788,.language=3454,.selected=3450,
    .consonants=reloq_call_engb61_eng_cons_durs,
    .vowels=reloq_call_engb61_assign_eng_nuc_durs,
    .transition=reloq_call_engb61_get_eng_trans_dur,
    .focus=reloq_call_engb61_stretch_focus,
    .minimums=reloq_call_engb61_apply_min_durs,
};
#define RELOQ61_TIMING(name) reloq_engb61_##name
#include "reloq61_timing_bindings.h"

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3196,.first_formant=962,.primary=3670,.other_presets=3734
};
#define RELOQ61_VOICE(name) reloq_engb61_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_phone.h"
static const struct reloq61_phone_layout phones={
    .timing=&timing,.first_formant=962,
    .dialect=2282,.selected_dialect=2298,
    .consonant=reloq_call_engb61_eng_con_vals,
    .vowel=reloq_call_engb61_UK_vals,
    .vowel_level=reloq_call_engb61_get_UK_nuc_AV,
    .defaults=reloq_call_engb61_set_seg_default_acoustic_vals,
    .nasal=reloq_call_engb61_do_FTZ_FTP,
    .sonorant=reloq_call_engb61_do_son_amps,
    .obstruent=reloq_call_engb61_do_non_son_amps,
    .release=reloq_call_engb61_do_release,
    .voicing=reloq_call_engb61_doAV,
    .frication=reloq_call_engb61_doAF,
    .resonance=reloq_call_engb61_doF,
    .interval=reloq_call_engb61_addStreamArraySsVal,
    .bandwidth=reloq_call_engb61_add_filtered_val,
};
#define RELOQ61_PHONE(name) reloq_engb61_##name
#include "reloq61_phone_bindings.h"

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_engb61_##name
#include "reloq61_step_bindings.h"

static const struct reloq61_contour_layout contour_layout={
    .origin=1168,.last_time=3140,.baseline=3372,
    .extent=3380,.next_time=3432,.initial_extent=3620
};
#define RELOQ61_CONTOUR(name) reloq_engb61_##name
#include "reloq61_contour_bindings.h"

#define RELOQ61_MELODY(name) reloq_engb61_##name
#define RELOQ61_TONE(name) reloq_call_engb61_##name
#define RELOQ61_MELODY_FIELDS 1226,1394,2068,1168,3224
#include "reloq61_melody_bindings.h"
