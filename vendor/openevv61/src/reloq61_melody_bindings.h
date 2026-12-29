#ifndef RELOQ61_MELODY_BINDINGS_H
#define RELOQ61_MELODY_BINDINGS_H
#include "reloq61_melody.h"
static const struct reloq61_melody melody={
    RELOQ61_MELODY_FIELDS,
    RELOQ61_TONE(add_f0_for_new_voice), RELOQ61_TONE(init_phrase_inton_vars),
    RELOQ61_TONE(init_word_inton_vars), RELOQ61_TONE(init_syll_inton_vars),
    RELOQ61_TONE(phr_initial_F0), RELOQ61_TONE(is_target_syll),
    RELOQ61_TONE(prenucl_f0), RELOQ61_TONE(nucl_f0), RELOQ61_TONE(postnucl_f0),
    RELOQ61_TONE(first_postnucl_accent), RELOQ61_TONE(insert_target_t3),
    RELOQ61_TONE(insert_phrase_final_tones), RELOQ61_TONE(add_f0_for_next_voice),
    RELOQ61_TONE(phrase_tone), RELOQ61_TONE(insert_preset_phrase_tone),
    RELOQ61_TONE(boundary_tone)
};

int32_t RELOQ61_MELODY(generate_intonation)(void *state,int32_t p0)
{
    return reloq61_melody_run(state,p0,&melody,0);
}

int32_t RELOQ61_MELODY(insert_phrase_final_tones)(void *state,int32_t p0)
{
    return reloq61_melody_run(state,p0,&melody,1);
}
#undef RELOQ61_MELODY_FIELDS
#undef RELOQ61_TONE
#undef RELOQ61_MELODY
#endif
