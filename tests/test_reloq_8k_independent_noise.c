/* The new voiced pole and gain must not alter an unvoiced 8-kHz consonant. */
#include "reloq_core.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void)
{
    struct reloq_core_voiced_frame_state *old=calloc(1,sizeof *old),
        *separate=calloc(1,sizeof *separate);
    assert(old && separate);
    assert(!reloq_core_voiced_frame_initialize(old,8000,100,7,6,0));
    assert(!reloq_core_voiced_frame_initialize(separate,8000,100,7,6,0));
    struct reloq_core_voiced_frame a={0},b;
    a.noise.duration_ms=20;
    a.noise.af_level=60;
    a.noise.tract.highest_formant=3;
    for(int i=0;i<8;++i) {
        a.noise.tract.oral[i].frequency_hz=500+500*i;
        a.noise.tract.oral[i].bandwidth_hz=150+50*i;
        a.noise.af_bandwidths[i]=500;
    }
    a.noise.af_levels[2]=48;
    a.noise.af_levels[3]=50;
    b=a;
    b.noise.tract.highest_formant=4;
    b.noise.tract.top_pole_bypass=.2f;
    b.noise.max_fricative_formants=3;
    b.voice_level_adjustment=-2;
    float output_a[160],raw_a[160],scratch_a[160];
    float output_b[160],raw_b[160],scratch_b[160];
    uint8_t mask_a[160],mask_b[160];size_t na=0,nb=0;
    assert(!reloq_core_voiced_frame_render(old,&a,output_a,raw_a,scratch_a,mask_a,NULL,160,&na));
    assert(!reloq_core_voiced_frame_render(separate,&b,output_b,raw_b,scratch_b,mask_b,NULL,160,&nb));
    assert(na==160 && nb==na);
    assert(old->noise.fricatives.active_formants==3);
    assert(separate->noise.fricatives.active_formants==3);
    assert(!memcmp(output_a,output_b,na*sizeof(float)));
    /* Aspiration is a separate noise source that enters the serial tract.
     * A newly added voiced pole must not colour an unvoiced stop onset. */
    assert(!reloq_core_voiced_frame_initialize(old,8000,100,7,6,0));
    assert(!reloq_core_voiced_frame_initialize(separate,8000,100,7,6,0));
    a.noise.af_level=0;a.noise.ah_level=47;
    b=a;b.noise.tract.highest_formant=4;
    b.noise.tract.top_pole_bypass=.2f;b.noise.max_fricative_formants=3;
    assert(!reloq_core_voiced_frame_render(old,&a,output_a,raw_a,scratch_a,mask_a,NULL,160,&na));
    assert(!reloq_core_voiced_frame_render(separate,&b,output_b,raw_b,scratch_b,mask_b,NULL,160,&nb));
    assert(na==160 && nb==na && !memcmp(output_a,output_b,na*sizeof(float)));
    free(old);free(separate);
    puts("8-kHz frication and unvoiced aspiration retain the original three-pole paths");
    return 0;
}
