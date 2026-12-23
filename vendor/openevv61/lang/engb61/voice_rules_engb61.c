/* Bind the common voice controls to the engb61 state layout. */
#include "reloq61_voice_controls.h"

static const struct reloq61_voice_layout layout={
    .voice=2376,.active_voice=3196,.streams=958,
    .duration=2452,.level=2458,.maximum_gain=3660,
    .pitch_field=10,.inflection_field=9,.word_volume=0
};

int32_t reloq_engb61_apply_vocal_tract_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_TRACT,p1);}

int32_t reloq_engb61_apply_head_size_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_HEAD,p1);}

int32_t reloq_engb61_apply_pitch_baseline_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_PITCH,p1);}

int32_t reloq_engb61_apply_pitch_fluct_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_INFLECTION,p1);}

int32_t reloq_engb61_apply_roughness_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_ROUGHNESS,p1);}

int32_t reloq_engb61_apply_breathiness_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_BREATH,p1);}

int32_t reloq_engb61_apply_speed_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_SPEED,p1);}

int32_t reloq_engb61_apply_volume_val(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_set_control(state,&layout,RELOQ61_VOLUME,p1);}

int32_t reloq_engb61_define_all_params_for_silence(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3,int32_t p4)
{
    (void)p0;(void)p1;(void)p2;
    return reloq61_silence(state,&layout,p3,p4);
}
