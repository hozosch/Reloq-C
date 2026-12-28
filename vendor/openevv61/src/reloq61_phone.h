/* The acoustic pass works on the same phone projection as duration planning.
 * The layout keeps the language's own allophones and output filters in use. */
#ifndef RELOQ61_PHONE_H
#define RELOQ61_PHONE_H
#include "reloq61_timing.h"

typedef int32_t (*reloq61_phone_rule)(void *,int32_t);
typedef int32_t (*reloq61_phone_level)(void *,int32_t,int32_t,int32_t,int32_t,int32_t,int32_t);
struct reloq61_phone_layout {
    const struct reloq61_timing *timing;
    uint16_t first_formant,dialect,selected_dialect;
    reloq61_phone_rule consonant,vowel,vowel_level,defaults;
    reloq61_phone_rule nasal,sonorant,obstruent,release;
    reloq61_phone_level voicing,frication;
    int32_t (*resonance)(void *,int32_t,int32_t,int32_t,int32_t);
    int32_t (*interval)(void *,int32_t,int32_t,int32_t,int32_t,int32_t);
    int32_t (*bandwidth)(void *,int32_t,int32_t,int32_t,int32_t,int32_t,int32_t,int32_t);
};
enum reloq61_phone_step {
    RELOQ61_SYLLABLE_TIME,RELOQ61_PHONE_TIME,RELOQ61_SYLLABLE_LEVEL,
    RELOQ61_NASAL_LEVEL,RELOQ61_NOISE,RELOQ61_POINT_VOICE,
    RELOQ61_CONSONANT,RELOQ61_VOWEL,RELOQ61_VOWEL_LEVEL,
    RELOQ61_ASSIGN_PHONE,RELOQ61_RENDER_PHONE
};
int32_t reloq61_phone_step(void *,const struct reloq61_phone_layout *,int32_t,enum reloq61_phone_step);
int32_t reloq61_voiced_release(void *,const struct reloq61_phone_layout *,int32_t,int32_t);
int32_t reloq61_phone_defaults(void *,const struct reloq61_phone_layout *);
int32_t reloq61_phone_burst(void *,const struct reloq61_phone_layout *,int32_t,int32_t);
#endif
