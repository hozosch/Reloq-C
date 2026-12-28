/* Bind one adapter's typed entry points to the common phone pass. */
#ifndef RELOQ61_PHONE_BINDINGS_H
#define RELOQ61_PHONE_BINDINGS_H
int32_t RELOQ61_PHONE(set_syll_offset_vals)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_SYLLABLE_TIME);}
int32_t RELOQ61_PHONE(set_phone_offset_vals)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_PHONE_TIME);}
int32_t RELOQ61_PHONE(insert_syll_level_vals)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_SYLLABLE_LEVEL);}
int32_t RELOQ61_PHONE(final_voiced_release)(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_voiced_release(state,&phones,p1,p2);}
int32_t RELOQ61_PHONE(modulate_nas_AV)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_NASAL_LEVEL);}
int32_t RELOQ61_PHONE(modulate_noise)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_NOISE);}
int32_t RELOQ61_PHONE(do_pt_voicing)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_POINT_VOICE);}
int32_t RELOQ61_PHONE(con_vals)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_CONSONANT);}
int32_t RELOQ61_PHONE(nucleus_vals)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_VOWEL);}
int32_t RELOQ61_PHONE(get_nuc_AV)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_VOWEL_LEVEL);}
int32_t RELOQ61_PHONE(assign_acoustic_vals)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_ASSIGN_PHONE);}
int32_t RELOQ61_PHONE(insert_acoustic_vals)(void *state,int32_t p0)
{return reloq61_phone_step(state,&phones,p0,RELOQ61_RENDER_PHONE);}
#undef RELOQ61_PHONE
#endif
