/* Shared language-state initialisation. Offsets adapt the existing records. */
#include "reloq61_language_initialization.h"
static const struct reloq61_language_initialization layout={
    .voice=3686, .pitch_inflection=3236, .pitch_midline=3244,
    .pitch_window=3636, .pitch_base=3628, .output_file=2634,
    .word_origin=2148, .symbolic_flag=2526, .symbolic_first=2588,
    .symbolic_second=2604, .symbolic_extra=4128, .symbolic_extra_policy=2,
    .symbolic_mode=3474, .symbolic_ordinary=3462, .stream_mode=0, .stream_ordinary=0
};
int32_t reloq_frfr61_set_voice_param_constants(void *state,int32_t p0)
{(void)p0;return reloq61_init_voices(state,&layout);}
int32_t reloq_frfr61_set_f0_wind_and_base(void *state,int32_t p0)
{(void)p0;return reloq61_init_pitch_window(state,&layout);}
int32_t reloq_frfr61_increment_output_file_number(void *state,int32_t p0)
{(void)p0;return reloq61_init_output_file(state,&layout);}
int32_t reloq_frfr61_init_syll_acoustic_vars(void *state,int32_t p0)
{(void)p0;return reloq61_init_syllable_acoustics(state);}
int32_t reloq_frfr61_init_current_word_ptrs(void *state,int32_t p0)
{(void)p0;return reloq61_init_word_pointers(state,&layout);}
int32_t reloq_frfr61_init_symbolic_vars(void *state,int32_t p0)
{(void)p0;return reloq61_init_symbolic(state,&layout);}
