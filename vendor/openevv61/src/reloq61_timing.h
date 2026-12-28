/* Syllable timing operates on a phone projection and a millisecond track.
 * Each adapter supplies record offsets and typed calls into its own language. */
#ifndef RELOQ61_TIMING_H
#define RELOQ61_TIMING_H
#include "reloq61_segment_rules.h"
#include "delta.h"
struct reloq61_timing {
    const struct reloq61_segment_layout *segments;
    uint16_t target,language,selected;
    int32_t (*consonants)(void *,int32_t,int32_t,int32_t);
    int32_t (*vowels)(void *,int32_t);
    int32_t (*transition)(void *,int32_t,int32_t);
    int32_t (*non_vowels)(void *,int32_t);
    int32_t (*focus)(void *,int32_t,int32_t);
    int32_t (*minimums)(void *,int32_t,int32_t,int32_t);
    void (*adjust)(delta_state *,delta_loc *,int);
};
int32_t reloq61_minimum_durations(void *,const struct reloq61_timing *,int32_t,int32_t);
int32_t reloq61_distribute_duration(void *,const struct reloq61_timing *);
int32_t reloq61_duration_limit(void *,const struct reloq61_timing *,int32_t,int32_t);
int32_t reloq61_duration_scale(void *,int32_t,int32_t,int32_t);
int32_t reloq61_duration_pause(void *,int32_t);
int reloq61_timing_selected(void *,const struct reloq61_timing *);
int32_t reloq61_assign_phones(void *,const struct reloq61_timing *);
#endif
