#ifndef RELOQ61_VOICE_CONTROLS_H
#define RELOQ61_VOICE_CONTROLS_H
#include <stdint.h>

/* Byte offsets in each language's existing state, relative to DG_BASE.
 * The two pitch fields trade places in the Brazilian Portuguese record. */
struct reloq61_voice_layout {
    uint16_t voice,active_voice,streams,duration,level,maximum_gain;
    uint8_t pitch_field,inflection_field,word_volume;
};
enum reloq61_control {
    RELOQ61_TRACT=5, RELOQ61_HEAD, RELOQ61_PITCH, RELOQ61_INFLECTION,
    RELOQ61_ROUGHNESS, RELOQ61_BREATH, RELOQ61_SPEED, RELOQ61_VOLUME
};
int32_t reloq61_set_control(void *,const struct reloq61_voice_layout *,
    enum reloq61_control,int32_t);
int32_t reloq61_silence(void *,const struct reloq61_voice_layout *,int32_t,int32_t);
#endif
