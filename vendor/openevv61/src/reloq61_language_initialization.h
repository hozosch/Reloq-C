/* Shared, typed initialisation of the existing language state records. */
#ifndef RELOQ61_LANGUAGE_INITIALIZATION_H
#define RELOQ61_LANGUAGE_INITIALIZATION_H
#include "reloq61_scalar_state.h"

struct reloq61_language_initialization {
    uint16_t voice, pitch_inflection, pitch_midline, pitch_window, pitch_base;
    uint16_t output_file, word_origin;
    uint16_t symbolic_flag, symbolic_first, symbolic_second, symbolic_extra;
    uint16_t symbolic_mode, symbolic_ordinary;
    uint16_t stream_mode, stream_ordinary;
    /* Extra symbolic pointer: 0 none, 1 always, 2 in the matching mode. */
    uint8_t symbolic_extra_policy;
};
struct reloq61_token_reset {
    uint16_t first, active, carry, pending, previous;
    uint16_t clear[11];
    uint8_t clear_count;
};
static inline unsigned char *reloq61_init_fields(void *state)
{return (unsigned char *)state+DG_BASE;}
static inline int16_t reloq61_init_get16(const unsigned char *p,unsigned offset)
{int16_t n;memcpy(&n,p+offset,sizeof n);return n;}
static inline int32_t reloq61_init_get32(const unsigned char *p,unsigned offset)
{int32_t n;memcpy(&n,p+offset,sizeof n);return n;}
static inline void reloq61_init_put16(unsigned char *p,unsigned offset,int16_t n)
{memcpy(p+offset,&n,sizeof n);}
static inline void reloq61_init_put32(unsigned char *p,unsigned offset,int32_t n)
{memcpy(p+offset,&n,sizeof n);}

static inline int32_t reloq61_init_voices(void *state,const struct reloq61_language_initialization *l)
{
    if(!reloq_scalar_begin(state))return 94;
    reloq_scalar_voice_defaults(reloq61_init_fields(state)+l->voice);
    return reloq_scalar_finish(state,0);
}
static inline int32_t reloq61_init_pitch_window(void *state,const struct reloq61_language_initialization *l)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *p=reloq61_init_fields(state);int32_t window,base;
    reloq_scalar_pitch_window(reloq61_init_get16(p,l->pitch_inflection),
        reloq61_init_get32(p,l->pitch_midline),&window,&base);
    reloq61_init_put32(p,l->pitch_window,window);reloq61_init_put32(p,l->pitch_base,base);
    return reloq_scalar_finish(state,0);
}
static inline int32_t reloq61_init_output_file(void *state,const struct reloq61_language_initialization *l)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *p=reloq61_init_fields(state);
    uint16_t n=(uint16_t)reloq61_init_get16(p,l->output_file);
    reloq61_init_put16(p,l->output_file,(int16_t)reloq_scalar_next_file(n));
    return reloq_scalar_finish(state,0);
}
static inline int32_t reloq61_init_syllable_acoustics(void *state)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *p=reloq61_init_fields(state);
    reloq61_init_put16(p,362,reloq61_init_get16(p,386));
    return reloq_scalar_finish(state,0);
}
static inline int32_t reloq61_init_word_pointers(void *state,const struct reloq61_language_initialization *l)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *p=reloq61_init_fields(state);int32_t origin=reloq61_init_get32(p,l->word_origin);
    reloq61_init_put32(p,584,origin);reloq61_init_put32(p,592,origin);
    reloq61_init_put32(p,744,origin);reloq61_init_put32(p,752,origin);
    return reloq_scalar_finish(state,0);
}
static inline int32_t reloq61_init_symbolic(void *state,const struct reloq61_language_initialization *l)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *p=reloq61_init_fields(state);int32_t origin=reloq61_init_get32(p,536);
    reloq61_init_put16(p,l->symbolic_flag,0);
    reloq61_init_put32(p,l->symbolic_first,origin);reloq61_init_put32(p,l->symbolic_second,origin);
    if(l->symbolic_extra_policy==1 || (l->symbolic_extra_policy==2 &&
        reloq61_init_get16(p,l->symbolic_mode)==reloq61_init_get16(p,l->symbolic_ordinary)))
        reloq61_init_put32(p,l->symbolic_extra,origin);
    return reloq_scalar_finish(state,0);
}
static inline int32_t reloq61_init_syllable_word_pointers(void *state,const struct reloq61_language_initialization *l)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *p=reloq61_init_fields(state);
    if(reloq61_init_get16(p,l->stream_mode)!=reloq61_init_get16(p,l->stream_ordinary)) {
        reloq61_init_put32(p,176,reloq61_init_get32(p,160));
        reloq61_init_put32(p,184,reloq61_init_get32(p,168));
    }
    return reloq_scalar_finish(state,0);
}
static inline int32_t reloq61_reset_token(void *state,const struct reloq61_token_reset *l)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *p=reloq61_init_fields(state);
    reloq61_init_put16(p,l->first,0);
    int16_t active=reloq61_init_get16(p,l->active),carry=reloq61_init_get16(p,l->carry);
    int16_t pending=reloq61_init_get16(p,l->pending);
    reloq61_init_put16(p,l->carry,(int16_t)(active==1||(carry==1&&pending==0)));
    reloq61_init_put16(p,l->active,0);
    if(pending)reloq61_init_put16(p,l->previous,pending);
    for(unsigned i=0;i<l->clear_count;++i)reloq61_init_put16(p,l->clear[i],0);
    return reloq_scalar_finish(state,0);
}
#endif
