/* Typed adapter for the voice rules, also used by named diagnostic calls. */
#ifndef RELOQ61_VOICE_BINDINGS_H
#define RELOQ61_VOICE_BINDINGS_H
#include "reloq61_voice.h"
int32_t RELOQ61_VOICE(size_filter)(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_voice_filter(state,&voice_layout,RELOQ61_SIZE,p1,p2);}
int32_t RELOQ61_VOICE(filter_by_range)(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_voice_filter(state,&voice_layout,RELOQ61_RANGE,p1,p2);}
int32_t RELOQ61_VOICE(eightkHz_filter)(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_voice_filter(state,&voice_layout,RELOQ61_NARROW,p1,p2);}
int32_t RELOQ61_VOICE(adjust_AV_for_fem_voice)(void *state,int32_t p0)
{(void)p0;return reloq61_voice_level(state,&voice_layout);}
int32_t RELOQ61_VOICE(set_word_default_acoustic_vals)(void *state,int32_t p0)
{(void)p0;return reloq61_voice_word(state,&voice_layout);}
int32_t RELOQ61_VOICE(get_formant_voice_vals)(void *state,int32_t p0,int32_t p1,
    int32_t p2,int32_t p3,int32_t p4,int32_t p5,int32_t p6,int32_t p7,int32_t p8,int32_t p9)
{
    const int32_t outputs[]={p2,p3,p4,p5,p6,p7,p8,p9};
    (void)p0;return reloq61_voice_preset(state,&voice_layout,p1,outputs);
}
int32_t RELOQ61_VOICE(set_num_formants)(void *state,int32_t p0)
{(void)p0;return reloq61_voice_formants(state,&voice_layout);}
int32_t RELOQ61_VOICE(set_klattparms)(void *state,int32_t p0)
{(void)p0;return reloq61_voice_synthesis(state,&voice_layout);}
#undef RELOQ61_VOICE
#endif
