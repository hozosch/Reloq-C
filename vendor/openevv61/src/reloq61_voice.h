#ifndef RELOQ61_VOICE_H
#define RELOQ61_VOICE_H
#include <stdint.h>

/* Byte offsets in each adapter's state. The first voice can be selected
 * by dialect. The remaining seven voices occupy one contiguous bank. */
struct reloq61_voice_layout {
    uint16_t active,first_formant,primary,other_presets;
    uint16_t selection[4];
};
enum reloq61_voice_stage {RELOQ61_SIZE,RELOQ61_RANGE,RELOQ61_NARROW};
int32_t reloq61_voice_filter(void *,const struct reloq61_voice_layout *,
    enum reloq61_voice_stage,int32_t,int32_t);
int32_t reloq61_voice_level(void *,const struct reloq61_voice_layout *);
int32_t reloq61_voice_word(void *,const struct reloq61_voice_layout *);
int32_t reloq61_voice_preset(void *,const struct reloq61_voice_layout *,int32_t,const int32_t [8]);
int32_t reloq61_voice_formants(void *,const struct reloq61_voice_layout *);
int32_t reloq61_voice_synthesis(void *,const struct reloq61_voice_layout *);
#endif
