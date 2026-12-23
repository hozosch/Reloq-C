#include "pitch.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>

int main(void)
{
    /* NVDA sends percent / 2 - 25 (integer division). Exercise every
     * slider position, including the duplicate odd positions. */
    for(int base=0;base<=100;++base){
        int previous=0;
        for(int percent=0;percent<=100;++percent){
            int pitch=sapi_native_pitch(base,percent/2-25);
            assert(pitch>=previous&&pitch<=100);
            if(percent%2)assert(pitch==previous);
            if(percent==0)assert(pitch==0);
            if(percent==50)assert(pitch==base);
            if(percent==100)assert(pitch==100);
            previous=pitch;
        }
        assert(sapi_native_pitch(base,LONG_MIN)==0);
        assert(sapi_native_pitch(base,LONG_MAX)==100);
    }
    /* Reed, a higher profile and a manually selected centre. */
    assert(sapi_native_pitch(65,-10)==39);
    assert(sapi_native_pitch(65,10)==79);
    assert(sapi_native_pitch(93,-10)==56);
    assert(sapi_native_pitch(93,10)==96);
    assert(sapi_native_pitch(30,-10)==18);
    assert(sapi_native_pitch(30,10)==58);
    assert(sapi_hertz_pitch(150,0)==150);
    assert(sapi_hertz_pitch(150,10)==200);
    assert(sapi_hertz_pitch(150,-10)==112);
    assert(sapi_hertz_pitch(150,24)==300);
    assert(sapi_hertz_pitch(150,-24)==75);
    assert(sapi_hertz_pitch(1,216)==512);
    assert(sapi_hertz_pitch(24000,-216)==47);
    assert(sapi_hertz_pitch(1,LONG_MAX)==24000);
    assert(sapi_hertz_pitch(24000,LONG_MIN)==1);
    puts("SAPI pitch: full ECI range around all 101 bases, Hz octave and limits passed");
    return 0;
}
