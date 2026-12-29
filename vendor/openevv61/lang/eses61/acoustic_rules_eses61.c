/* Native anatomy endpoints use the common bounded C arithmetic. */
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"
#include "delta_rules_eses61.h"
#include "reloq61_rule_calls_eses61.h"
#include "reloq61_catalan.h"
#include "reloq_voice_filter.h"
#include "reloq61_segment_rules.h"

static const struct reloq61_segment_layout segments={
    .voice=3108,.frequency_scale=3086,.upper_poles=3026,
    .force_voicing=2036,.point_voicing=1096,.av_stream=938,.af_stream=946,
    .pole_stream=906,.zero_stream=910,.phone_boundary=720,
    .phone_begin=1048,.phone_end=1056,.phone_duration=2076,
    .speed_before=464,.speed_after=472,.nucleus=184,.unscaled=478,
    .minimum=2246,.short_minimum=2250,.short_pause=426,.pause=418,.pause_duration=3074,
    .focus=3386,.neutral=3362,.previous_focus=3374,.syllable_count=1790,
    .first_count=222,.stress=374,.ordinary_stress=354,.word_type=210,
    .phone_stream=4,.pause_phone=34,.pause_class=9,.nucleus_class=1,
    .speed_field=0,.cjk_timing=0
};
#define RELOQ61_SEGMENT(name) reloq_eses61_##name
#include "reloq61_segment_bindings.h"

/* The Castilian, Aragonese and Catalan voices share this segment layout.
 * A short occupies the first half of a four-byte cell. Leave its tag alone. */
static int castilian_mode(const unsigned char *fields)
{
    enum { selected=2186,castilian=2210 };
    return memcmp(fields+selected,fields+castilian,sizeof(int16_t))==0;
}

static void set_target(unsigned char *fields,unsigned offset,int16_t value)
{
    memcpy(fields+offset,&value,sizeof value);
}

int32_t reloq_eses61_span_ph_L_dur(void *state,int32_t p0)
{
    (void)p0;
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *fields=(unsigned char *)state+DG_BASE;
    if(castilian_mode(fields)) {
        /* Use the full consonant timing for Catalan /ʎ/ as well. A shorter
         * closure leaves little more than the glide into the next vowel. */
        const int32_t duration=35*10000;
        memcpy(fields+segments.phone_duration,&duration,sizeof duration);
        set_target(fields,segments.pause_duration,20);
    }
    return reloq_scalar_finish(state,0);
}

int32_t reloq_eses61_span_ph_L(void *state,int32_t p0)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *fields=(unsigned char *)state+DG_BASE;
    enum { b1=2798,voicing=2818,f1=3002 };
    int castilian=castilian_mode(fields);
    if(castilian&&delta_lang_now()->id==RELOQ61_CATALAN) {
        /* Keep the /ʎ/ release and lateral voicing. Ordinary /l/ can pull
         * F4 down to 2850 Hz near /u/, reinforcing F3. Space the upper
         * formants as in Italian gli and broaden their bandwidths. */
        static const int16_t bandwidth[]={80,100,150,330,520};
        /* Onset and release in Hz for F1-F4 (-1 holds F4), then F5. */
        static const int16_t formants[]={320,320,1730,2020,2660,2660,3600,-1,4000};
        for(unsigned i=0;i<sizeof bandwidth/sizeof *bandwidth;++i)
            set_target(fields,b1+4*i,bandwidth[i]);
        for(unsigned i=0;i<sizeof formants/sizeof *formants;++i)
            set_target(fields,f1+4*i,formants[i]);
        set_target(fields,voicing,50);
    } else {
        set_target(fields,f1,300);
        set_target(fields,f1+4,300);
        if(castilian&&reloq_call_eses61_cast_ph_L(state,p0))
            return reloq_scalar_finish(state,94);
        if(reloq_call_eses61_span_high_pal_Fv(state,p0))
            return reloq_scalar_finish(state,94);
    }
    return reloq_scalar_finish(state,0);
}

int32_t reloq_eses61_addStreamArraySsVal(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{(void)p0;return reloq61_append_acoustic_interval(state,p1,p2,p3,p4);}

int32_t reloq_eses61_do_fric_amps(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9,int32_t p10,int32_t p11)
{
    const int32_t bands[]={p1,p2,p3,p4,p5,p6};
    if(reloq61_frication_bands(state,950,bands,p8,p9,NULL))return 94;
    return reloq_call_eses61_doAF(state,p0,p7,p8,p9,p10,p11);
}

#include "reloq61_timing.h"
#include "reloq61_aragonese.h"
static void adjust_aragonese_target(delta_state *d,delta_loc *target,int scaled)
{
    if(scaled&&delta_lang_now()->id==RELOQ61_ARAGONESE&&
       reloq61_an_initial_aw(d,EVV_REF((unsigned char *)d+DG_BASE+264-4)))
        target->value=(int32_t)((int64_t)target->value*70/100);
}
static const struct reloq61_timing timing={
    .segments=&segments,.target=2700,.language=3370,.selected=3362,
    .consonants=reloq_call_eses61_span_cons_durs,
    .vowels=reloq_call_eses61_assign_span_nuc_durs,
    .transition=reloq_call_eses61_get_span_trans_dur,
    .focus=reloq_call_eses61_stretch_focus,
    .minimums=reloq_call_eses61_apply_min_durs,
    .adjust=adjust_aragonese_target,
    .non_vowels=reloq_call_eses61_which_get_non_vowels,
};
#define RELOQ61_TIMING(name) reloq_eses61_##name
#include "reloq61_timing_bindings.h"

#include "reloq61_voice.h"
static const struct reloq61_voice_layout voice_layout={
    .active=3108,.first_formant=866,.primary=3586,.other_presets=3650
};
#define RELOQ61_VOICE(name) reloq_eses61_##name
#include "reloq61_voice_bindings.h"

#include "reloq61_phone.h"
static const struct reloq61_phone_layout phones={
    .timing=&timing,.first_formant=866,
    .consonant=reloq_call_eses61_span_con_vals,
    .vowel=reloq_call_eses61_stanspan_vals,
    .vowel_level=reloq_call_eses61_get_stanspan_nuc_AV,
    .defaults=reloq_call_eses61_set_seg_default_acoustic_vals,
    .nasal=reloq_call_eses61_do_FTZ_FTP,
    .sonorant=reloq_call_eses61_do_son_amps,
    .obstruent=reloq_call_eses61_do_non_son_amps,
    .release=reloq_call_eses61_do_release,
    .voicing=reloq_call_eses61_doAV,
    .frication=reloq_call_eses61_doAF,
    .resonance=reloq_call_eses61_doF,
    .interval=reloq_call_eses61_addStreamArraySsVal,
    .bandwidth=reloq_call_eses61_add_filtered_val,
};
#define RELOQ61_PHONE(name) reloq_eses61_##name
#include "reloq61_phone_bindings.h"

int32_t reloq_eses61_set_seg_default_acoustic_vals(void *state,int32_t p0)
{(void)p0;return reloq61_phone_defaults(state,&phones);}

int32_t reloq_eses61_modulate_burst(void *state,int32_t p0,int32_t p1)
{return reloq61_phone_burst(state,&phones,p0,p1);}

#include "reloq61_contour.h"
#define RELOQ61_STEP(name) reloq_eses61_##name
#include "reloq61_step_bindings.h"

static const struct reloq61_contour_layout contour_layout={
    .origin=1072,.last_time=3052,.baseline=3284,
    .extent=3292,.next_time=3344,.initial_extent=3536
};
#define RELOQ61_CONTOUR(name) reloq_eses61_##name
#include "reloq61_contour_bindings.h"

#define RELOQ61_MELODY(name) reloq_eses61_##name
#define RELOQ61_TONE(name) reloq_call_eses61_##name
#define RELOQ61_MELODY_FIELDS 1130,1298,1972,1072,3136
#include "reloq61_melody_bindings.h"
