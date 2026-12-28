#ifndef RELOQ_VOICE_FILTER_H
#define RELOQ_VOICE_FILTER_H
#include <stdint.h>

/* The acoustic planner and the output stage must agree about the last
 * usable noise band. At 8 kHz the voiced path may temporarily blend in
 * a fourth pole, but the reduced frication bank still ends at three. */
static inline int reloq_voice_small_head_limit(int female)
{return female ? 40 : 30;}

static inline unsigned reloq_voice_native_poles(int female,int head,int rate)
{
    unsigned poles=head<=reloq_voice_small_head_limit(female)?4u:5u;
    return rate==8000?poles-1:poles;
}

/* A scalar endpoint operation, before interpolation. The text/phone planner
 * supplies the two upper-pole ownership bits; the filter needs no language
 * machine, token arena, callback, allocation or saved instruction state. */
struct reloq_voice_filter {
    int head_size, female, sample_rate, scale_percent;
    unsigned explicit_poles;
};
/* Individual stages for explicit language-rule calls. The caller chooses
 * the stages. For ordinary synthesis the combined endpoint does so. */
int32_t reloq_voice_filter_size(const struct reloq_voice_filter *,unsigned,int32_t);
int32_t reloq_voice_filter_range(const struct reloq_voice_filter *,unsigned,int32_t);
int32_t reloq_voice_filter_narrow(const struct reloq_voice_filter *,unsigned,int32_t);
/* Native acoustic parameter numbers: F1-F5=1..5, B3=8, B4=9, B5=10.
 * All other endpoints pass through unchanged. */
int32_t reloq_voice_filter_endpoint(const struct reloq_voice_filter *model,
    unsigned parameter,int32_t value);
#endif
