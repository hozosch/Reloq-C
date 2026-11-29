/* Restoring a parallel noise pole must not add a voiced pole or a zero-width
 * resonance; the numeric ECI path leaves the new option disabled. */
#include "reloq_core.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static void check(float rate,long tract_count,int requested)
{
    struct reloq_core_voiced_frame_state original,extended;
    assert(!reloq_core_voiced_frame_initialize(&original,rate,100,4,6,0));
    assert(!reloq_core_voiced_frame_initialize(&extended,rate,100,4,6,0));
    struct reloq_core_voiced_frame frame={0};
    frame.noise.duration_ms=5;frame.noise.af_level=60;
    frame.noise.tract.highest_formant=tract_count;
    for(int i=0;i<8;++i) {
        frame.noise.tract.oral[i].frequency_hz=500+500*i;
        frame.noise.tract.oral[i].bandwidth_hz=300;
        frame.noise.af_bandwidths[i]=500;
    }
    frame.noise.af_levels[requested-1]=50;
    frame.noise.af_bandwidths[requested-1]=0;
    float out_a[256],out_b[256],raw[256],scratch[256];
    uint8_t mask[256];size_t used=0;
    assert(!reloq_core_voiced_frame_render(&original,&frame,out_a,raw,scratch,mask,NULL,256,&used));
    assert(original.noise.fricatives.active_formants==tract_count);
    assert(original.noise.tract.highest_formant==tract_count);
    frame.noise.minimum_fricative_formants=requested;
    assert(!reloq_core_voiced_frame_render(&extended,&frame,out_b,raw,scratch,mask,NULL,256,&used));
    assert(extended.noise.fricatives.active_formants==requested);
    assert(extended.noise.tract.highest_formant==tract_count);
    assert(extended.noise.fricatives.stages[requested-1].enabled>0);
    /* A zero bandwidth makes an undamped resonator; the restored pole must
     * instead have finite, strictly decaying feedback coefficients. */
    assert(extended.noise.fricatives.stages[requested-1].previous_gain> -1.0f);
    assert(extended.noise.fricatives.stages[requested-1].previous_gain<0.0f);
    double power=0;for(size_t i=0;i<used;++i)power+=out_b[i]*out_b[i];
    assert(isfinite(power)&&power>0);
    assert(memcmp(out_a,out_b,used*sizeof *out_a)!=0);
    frame.noise.minimum_fricative_formants=9;
    assert(reloq_core_voiced_frame_render(&extended,&frame,out_b,raw,scratch,mask,NULL,256,&used)==-1);
}

int main(void)
{
    check(8000,3,4);check(11025,4,5);
    puts("Restored noise bands stay independent of the voiced tract and have bounded damping");
    return 0;
}
