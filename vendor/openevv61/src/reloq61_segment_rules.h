/* Language bindings describe only the layout of the existing voice state. */
#ifndef RELOQ61_SEGMENT_RULES_H
#define RELOQ61_SEGMENT_RULES_H
#include "reloq61_acoustic_output.h"
#include <stdint.h>
struct reloq61_segment_layout {
    uint16_t voice,force_voicing,point_voicing;
    uint16_t av_stream,af_stream,pole_stream,zero_stream,phone_boundary,phone_end;
    uint16_t speed_before,speed_after,nucleus,unscaled;
    uint16_t minimum,short_minimum,short_pause,pause,pause_duration;
    uint16_t focus,neutral,previous_focus,syllable_count,first_count;
    uint16_t stress,ordinary_stress,word_type;
    uint16_t phone_begin,phone_duration;
    uint16_t frequency_scale,upper_poles;
    uint8_t phone_stream,pause_phone,pause_class,nucleus_class;
    uint8_t speed_field,cjk_timing; /* zero speed_field means no local speed flag */
};
int32_t reloq61_segment_point(void *,int32_t,int32_t,int32_t,int32_t,int32_t);
int32_t reloq61_segment_voicing(void *,const struct reloq61_segment_layout *,int32_t,int32_t,int32_t,int32_t,int32_t);
typedef int (*reloq61_voicing_intercept)(void *,int16_t,int16_t,int32_t,int32_t);
int32_t reloq61_segment_voicing_custom(void *,const struct reloq61_segment_layout *,
    int32_t,int32_t,int32_t,int32_t,int32_t,int,reloq61_voicing_intercept);
int32_t reloq61_segment_voicing_gain(void *,const struct reloq61_segment_layout *,int32_t,int32_t,int32_t,int32_t,int32_t,int);
int32_t reloq61_segment_frication(void *,const struct reloq61_segment_layout *,int32_t,int32_t,int32_t,int32_t,int32_t);
int32_t reloq61_segment_frication_gain(void *,const struct reloq61_segment_layout *,int32_t,int32_t,int32_t,int32_t,int32_t,int);
int32_t reloq61_segment_frication_gain_default(void *,const struct reloq61_segment_layout *,int32_t,int32_t,int32_t,int32_t,int32_t,int,int);
int32_t reloq61_segment_nasal_zero(void *,const struct reloq61_segment_layout *,reloq61_endpoint_filter,int32_t,int32_t,int32_t,int32_t,int32_t);
int32_t reloq61_segment_nasal_pole(void *,const struct reloq61_segment_layout *,reloq61_endpoint_filter,int32_t,int32_t,int32_t,int32_t,int32_t);
int32_t reloq61_segment_formant(void *,const struct reloq61_segment_layout *,reloq61_endpoint_filter,int32_t,int32_t,int32_t);
int32_t reloq61_segment_stretch(void *,const struct reloq61_segment_layout *,int32_t);
int32_t reloq61_segment_speed(void *,const struct reloq61_segment_layout *,int32_t,int32_t);
int32_t reloq61_segment_duration(void *,const struct reloq61_segment_layout *,int32_t,int32_t,int32_t,int32_t);
int32_t reloq61_segment_duration_with(void *,const struct reloq61_segment_layout *,int32_t,int32_t,int32_t,int32_t,
    int32_t (*)(void *,int16_t,int32_t,int32_t,int32_t));
#endif
