/* A single sibilant band must not cancel itself when the small voice model
 * changes from four to five frication channels. */
#include "reloq_core.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>

static double level(float bypass,int endpoint)
{
    struct reloq_core_voiced_frame_state *s=calloc(1,sizeof *s);
    assert(s && !reloq_core_voiced_frame_initialize(s,11025,100,4,6,0));
    struct reloq_core_voiced_frame f={0};
    f.noise.duration_ms=20;f.noise.af_level=62;
    f.noise.tract.highest_formant=endpoint==0?4:5;
    f.noise.tract.top_pole_bypass=bypass;
    for(int i=0;i<8;++i) {
        f.noise.tract.oral[i].frequency_hz=500+400*i;
        f.noise.tract.oral[i].bandwidth_hz=250;
        f.noise.af_bandwidths[i]=500;
    }
    f.noise.tract.oral[2].frequency_hz=2860;
    f.noise.tract.oral[3].frequency_hz=5170;
    f.noise.tract.oral[4].frequency_hz=endpoint==2?4840:4290;
    f.noise.af_levels[3]=endpoint==2?0:48;
    f.noise.af_levels[4]=50;
    float output[221],af[221],scratch[221];unsigned char mask[221];size_t count;
    double power=0;size_t total=0;
    for(int frame=0;frame<6;++frame) {
        assert(!reloq_core_voiced_frame_render(s,&f,output,af,scratch,mask,NULL,221,&count));
        if(frame)for(size_t i=0;i<count;++i){power+=output[i]*output[i];++total;}
    }
    free(s);assert(total && power>0);return sqrt(power/total);
}
int main(void)
{
    const float bypass[]={.9259259f,.7407407f,.5f,.2592593f,.0740741f};
    double previous=level(0,0);
    for(unsigned i=0;i<sizeof bypass/sizeof *bypass;++i) {
        double current=level(bypass[i],1);
        double jump=fabs(20*log10(current/previous));
        assert(jump<2.0);previous=current;
    }
    double final=level(0,2);
    assert(fabs(20*log10(final/previous))<1.0);
    puts("Head-size frication: no cancellation hole across six adjacent sizes");
    return 0;
}
