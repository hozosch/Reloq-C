/* Shared language-state initialisation. Offsets adapt the existing records. */
#include "reloq61_language_initialization.h"
static const struct reloq61_language_initialization layout={
    .voice=3574, .pitch_inflection=3136, .pitch_midline=3128,
    .pitch_window=3524, .pitch_base=3516, .output_file=2526,
    .word_origin=2048, .symbolic_flag=2418, .symbolic_first=2480,
    .symbolic_second=2496, .symbolic_extra=0, .symbolic_extra_policy=0,
    .symbolic_mode=0, .symbolic_ordinary=0, .stream_mode=3366, .stream_ordinary=3354
};
int32_t reloq_ptbr_set_voice_param_constants(void *state,int32_t p0)
{(void)p0;return reloq61_init_voices(state,&layout);}
int32_t reloq_ptbr_set_f0_wind_and_base(void *state,int32_t p0)
{(void)p0;return reloq61_init_pitch_window(state,&layout);}
int32_t reloq_ptbr_increment_output_file_number(void *state,int32_t p0)
{(void)p0;return reloq61_init_output_file(state,&layout);}
int32_t reloq_ptbr_init_syll_acoustic_vars(void *state,int32_t p0)
{(void)p0;return reloq61_init_syllable_acoustics(state);}
int32_t reloq_ptbr_init_current_word_ptrs(void *state,int32_t p0)
{(void)p0;return reloq61_init_word_pointers(state,&layout);}
int32_t reloq_ptbr_init_symbolic_vars(void *state,int32_t p0)
{(void)p0;return reloq61_init_symbolic(state,&layout);}
int32_t reloq_ptbr_set_syll_stream_word_ptrs(void *state,int32_t p0)
{(void)p0;return reloq61_init_syllable_word_pointers(state,&layout);}
