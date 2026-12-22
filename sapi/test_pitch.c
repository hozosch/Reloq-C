#include "pitch.h"
#include <assert.h>
#include <stdio.h>
#include <limits.h>

static int nearest(int base,long adjustment)
{
    if(!adjustment)return base;
    double target=reloq_voice_pitch_f0_scale(base)*pow(2.0,adjustment/24.0);
    int best=0;double error=HUGE_VAL;
    for(int i=0;i<=100;++i){double d=fabs(log(reloq_voice_pitch_f0_scale(i)/target));
        if(d<error){error=d;best=i;}}
    return best;
}
int main(void)
{
    for(int base=0;base<=100;++base)
        for(long adjustment=-200;adjustment<=200;++adjustment)
            assert(sapi_native_pitch(base,adjustment)==nearest(base,adjustment));
    for(int base=0;base<=100;++base){
        assert(sapi_native_pitch(base,0)==base);
        assert(sapi_native_pitch(base,LONG_MIN)==0);
        assert(sapi_native_pitch(base,LONG_MAX)==100);
    }
    assert(sapi_native_pitch(65,10)==74);
    assert(sapi_native_pitch(65,-10)==55);
    assert(sapi_hertz_pitch(150,0)==150);
    assert(sapi_hertz_pitch(150,10)==200);
    assert(sapi_hertz_pitch(150,-10)==112);
    assert(sapi_hertz_pitch(150,24)==300);
    assert(sapi_hertz_pitch(150,-24)==75);
    assert(sapi_hertz_pitch(1,216)==512);
    assert(sapi_hertz_pitch(24000,-216)==47);
    assert(sapi_hertz_pitch(1,LONG_MAX)==24000);
    assert(sapi_hertz_pitch(24000,LONG_MIN)==1);
    puts("SAPI pitch: nearest native F0, 24 steps per octave and Hz limits passed");
    return 0;
}
