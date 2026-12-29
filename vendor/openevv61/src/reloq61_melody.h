#ifndef RELOQ61_MELODY_H
#define RELOQ61_MELODY_H
#include <stdint.h>

typedef int32_t (*reloq61_tone_fn)(void *,int32_t);

struct reloq61_melody {
    unsigned yes, no_accent, nucleus, start, inflection;
    reloq61_tone_fn enter_voice, enter_phrase, enter_word, enter_syllable;
    reloq61_tone_fn initial, target, before, peak, after, tail, transition;
    reloq61_tone_fn finish, leave_voice, phrase, preset, boundary;
};

struct reloq61_request;
const struct reloq61_request *reloq61_melody_observer(void *,int64_t *);
int32_t reloq61_melody_run(void *,int32_t,const struct reloq61_melody *,int);
#endif
