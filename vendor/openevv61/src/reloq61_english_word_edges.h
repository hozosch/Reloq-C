#ifndef RELOQ61_ENGLISH_WORD_EDGES_H
#define RELOQ61_ENGLISH_WORD_EDGES_H
#include <stdint.h>
int32_t reloq61_english_time_seconds_begin(void *,int32_t);
int32_t reloq61_english_onset(void *,int32_t);
int32_t reloq61_english_coda(void *,int32_t);
int32_t reloq61_english_syllable_onset(void *,int32_t);
void reloq61_english_trans_syllable(void *,int32_t);
int32_t reloq61_english_previous_syllable(void *,int32_t);
void reloq61_english_explicit_syllable(void *,int32_t,int32_t,int32_t);
#endif
