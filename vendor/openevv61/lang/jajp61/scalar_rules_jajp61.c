/* Shared language-state initialisation. Offsets adapt the existing records. */
#include "reloq61_language_initialization.h"
static const struct reloq61_language_initialization layout={
    .voice=3590, .pitch_inflection=3144, .pitch_midline=3152,
    .pitch_window=3540, .pitch_base=3532, .output_file=2542,
    .word_origin=2064, .symbolic_flag=2434, .symbolic_first=2496,
    .symbolic_second=2512, .symbolic_extra=0, .symbolic_extra_policy=0,
    .symbolic_mode=0, .symbolic_ordinary=0, .stream_mode=3382, .stream_ordinary=3370
};
int32_t reloq_jajp61_set_voice_param_constants(void *state,int32_t p0)
{(void)p0;return reloq61_init_voices(state,&layout);}
int32_t reloq_jajp61_set_f0_wind_and_base(void *state,int32_t p0)
{(void)p0;return reloq61_init_pitch_window(state,&layout);}
int32_t reloq_jajp61_increment_output_file_number(void *state,int32_t p0)
{(void)p0;return reloq61_init_output_file(state,&layout);}
int32_t reloq_jajp61_init_syll_acoustic_vars(void *state,int32_t p0)
{(void)p0;return reloq61_init_syllable_acoustics(state);}
int32_t reloq_jajp61_init_current_word_ptrs(void *state,int32_t p0)
{(void)p0;return reloq61_init_word_pointers(state,&layout);}
int32_t reloq_jajp61_init_symbolic_vars(void *state,int32_t p0)
{(void)p0;return reloq61_init_symbolic(state,&layout);}
int32_t reloq_jajp61_set_syll_stream_word_ptrs(void *state,int32_t p0)
{(void)p0;return reloq61_init_syllable_word_pointers(state,&layout);}
