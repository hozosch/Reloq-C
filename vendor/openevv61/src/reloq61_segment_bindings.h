/* The acoustic adapter supplies a segment layout and the native name of
 * each entry point. The typed calls and the trace table use the same path. */
#ifndef RELOQ61_SEGMENT_BINDINGS_H
#define RELOQ61_SEGMENT_BINDINGS_H
#include "reloq61_segment_rules.h"
#include "reloq61_scalar_state.h"
#include "reloq_voice_filter.h"

static int16_t segment_setting(const unsigned char *fields,unsigned offset)
{
    int16_t value;
    memcpy(&value,fields+offset,sizeof value);
    return value;
}

/* The active voice and its high formant targets can change within a word.
 * Sample them at the endpoint, before interpolating in the renderer. */
static int16_t segment_filter(void *state,int16_t stream,int16_t value)
{
    const unsigned char *fields=(const unsigned char *)state+DG_BASE;
    const unsigned char *voice=fields+segments.voice;
    const unsigned char *poles=fields+segments.upper_poles;
    struct reloq_voice_filter model={
        .head_size=segment_setting(voice,14),.female=segment_setting(voice,12),
        .sample_rate=segment_setting(voice,10),
        .scale_percent=segment_setting(fields,segments.frequency_scale),
        .explicit_poles=(segment_setting(poles,0)>0||segment_setting(poles,4)>0?1u<<3:0)|
                        (segment_setting(poles,8)>0||segment_setting(poles,12)>0?1u<<4:0)
    };
    return (int16_t)reloq_voice_filter_endpoint(&model,(unsigned)stream,value);
}

int32_t RELOQ61_SEGMENT(run_filters)(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    delta_loc stream={0},value={0};
    if(!state||!p1||!p2||get_parm(state,&stream,EVV_AT(delta_loc *,p1),DK_SHORT2)||
       get_parm(state,&value,EVV_AT(delta_loc *,p2),DK_SHORT2))return 94;
    EVV_AT(delta_loc *,p2)->field=segment_filter(state,stream.field,value.field);
    return 0;
}

int32_t RELOQ61_SEGMENT(addStreamArrayPtVal)(void *state,int32_t p0,int32_t p1,
    int32_t p2,int32_t p3,int32_t p4,int32_t p5)
{(void)p0;return reloq61_segment_point(state,p1,p2,p3,p4,p5);}

int32_t RELOQ61_SEGMENT(add_filtered_val)(void *state,int32_t p0,int32_t p1,
    int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6)
{
    (void)p0;(void)p5;(void)p6;
    return reloq61_append_filtered_interval(state,p1,p2,p3,p4,segment_filter);
}

int32_t RELOQ61_SEGMENT(doF)(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_segment_formant(state,&segments,segment_filter,p1,p2,p3);}

int32_t RELOQ61_SEGMENT(doFNP)(void *state,int32_t p0,int32_t p1,int32_t p2,
    int32_t p3,int32_t p4,int32_t p5)
{(void)p0;return reloq61_segment_nasal_pole(state,&segments,segment_filter,p1,p2,p3,p4,p5);}

int32_t RELOQ61_SEGMENT(doFNZ)(void *state,int32_t p0,int32_t p1,int32_t p2,
    int32_t p3,int32_t p4,int32_t p5)
{(void)p0;return reloq61_segment_nasal_zero(state,&segments,segment_filter,p1,p2,p3,p4,p5);}

int32_t RELOQ61_SEGMENT(doAV)(void *state,int32_t p0,int32_t p1,int32_t p2,
    int32_t p3,int32_t p4,int32_t p5)
{(void)p0;return reloq61_segment_voicing(state,&segments,p1,p2,p3,p4,p5);}

int32_t RELOQ61_SEGMENT(doAF)(void *state,int32_t p0,int32_t p1,int32_t p2,
    int32_t p3,int32_t p4,int32_t p5)
{(void)p0;return reloq61_segment_frication(state,&segments,p1,p2,p3,p4,p5);}

int32_t RELOQ61_SEGMENT(apply_speed_anno)(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_segment_speed(state,&segments,p1,p2);}

int32_t RELOQ61_SEGMENT(stretch_focus)(void *state,int32_t p0,int32_t p1)
{(void)p0;return reloq61_segment_stretch(state,&segments,p1);}

int32_t RELOQ61_SEGMENT(insert_dur)(void *state,int32_t p0,int32_t p1,int32_t p2,
    int32_t p3,int32_t p4)
{(void)p0;return reloq61_segment_duration(state,&segments,p1,p2,p3,p4);}

#undef RELOQ61_SEGMENT
#endif
