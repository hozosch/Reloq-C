/* Context-sensitive English phonetic corrections, shared by both dialects. */
#ifndef RELOQ61_ENGLISH_PHONETICS_H
#define RELOQ61_ENGLISH_PHONETICS_H
#include <stdint.h>

/* Restore the ordinary /S/ noise target for the exceptional /t.S.r/ path. */
void reloq61_english_shr_noise(void *state);

/* Give adjacent schwas next to /w/ their own neutral oral-tract target. */
void reloq61_english_schwa_timbre(void *state);

/* Keep the ordinary s/z noise colour before the native r transition. */
void reloq61_english_s_z_r(void *state);

/* Undo the US /aw/ voicing boost when the next phone is /r/ or /y/. */
void reloq61_english_aw_level(void *state);
/* Move the existing s+k burst earlier without changing its voiced tail. */
struct reloq61_english_sk_scope {
    void *state;
    int32_t stop, closure_begin, closure_end;
    int closure_known;
};
struct reloq61_english_sk_scope reloq61_english_sk_scope(
    struct reloq61_english_sk_scope next);
struct reloq61_english_sr_scope {
    void *state;
    int32_t following_r;
    uint16_t streams;
};
struct reloq61_english_sr_scope reloq61_english_sr_scope(
    struct reloq61_english_sr_scope next);
void reloq61_english_sr_interval(void *state,int16_t stream,int16_t value,
    int32_t *begin,int32_t *end);

#endif
