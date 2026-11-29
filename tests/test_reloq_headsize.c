/* Verify the upper resonance on actual frequency grids, not PCM limiting. */
#include "reloq_headsize.h"
#include <assert.h>
#include <complex.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static double maximum_gain(double frequency,double width,double rate)
{
    const double pi=3.14159265358979323846;
    double r=exp(-pi*width/rate),b=2*r*cos(2*pi*frequency/rate),c=-r*r,a=1-b-c;
    double maximum=0;
    for(int i=0;i<=4096;++i) {
        double complex z=cexp(-I*pi*i/4096.0);
        double gain=cabs(a/(1-b*z-c*z*z));
        if(gain>maximum)maximum=gain;
    }
    return maximum;
}

static void frame(float c[62],int head,int gender,int rate)
{
    memset(c,0,62*sizeof *c);
    c[2]=60;c[3]=gender?(head<=40?(rate==8000?70:85):(rate==8000?85:100)):56;
    c[15]=3000;c[17]=rate==8000?3900:4200;c[19]=4600;
    c[18]=rate==8000?1000:gender&&head<=40?480:300;
    c[20]=!gender&&head<=40?2080:gender?500:260;
}

int main(void)
{
    int checked=0;
    for(int gender=0;gender<=1;++gender)for(int rate=8000;rate<=48000;rate=rate==8000?11025:rate==11025?16000:rate==16000?48000:48000+1) {
        int threshold=gender?40:30;
        int previous=reloq_headsize_source_offset(gender,0,rate);
        double previous_peak=0,previous_noise_width=0;
        double previous_headroom=reloq_headsize_headroom(gender,0,rate);
        for(int head=0;head<=100;++head) {
            int offset=reloq_headsize_source_offset(gender,head,rate);
            assert(abs(offset-previous)<=1);previous=offset;
            double headroom=reloq_headsize_headroom(gender,head,rate);
            assert(headroom>=.7499 && headroom<=1 && fabs(headroom-previous_headroom)<.06);
            if((!gender && (rate!=8000 || head>=20)) ||
               (gender && (rate==8000 || head<=22 || head>=50)))assert(headroom==1);
            previous_headroom=headroom;
            float c[62],before[62];frame(c,head,gender,rate);memcpy(before,c,sizeof c);
            reloq_headsize_smooth(head,gender,(float)rate,c);
            if(head>=50)assert(!memcmp(before,c,sizeof c));
            int pole=rate==8000?17:19;
            double ref=rate==8000?8000:11025;
            double peak=maximum_gain(c[pole],c[pole+1],ref);
            assert(isfinite(peak));
            if(head<=threshold)assert(peak<=1.501);
            if(head==threshold+1)assert(peak/previous_peak<1.2);
            if(rate==8000 && head==threshold+1)
                assert(c[46]>previous_noise_width*.97f);
            if(head==41 && gender)assert(fabs(c[3]-100)<.01 || rate==8000);
            previous_peak=peak;previous_noise_width=c[46];++checked;
        }
    }
    assert(reloq_headsize_source_offset(1,29,8000)==5);
    assert(reloq_headsize_headroom(1,30,11025)==.75f);
    assert(reloq_headsize_headroom(1,40,11025)==reloq_headsize_headroom(1,41,11025));
    assert(fabs(reloq_headsize_headroom(0,0,8000)-.8)<.0001);
    assert(reloq_headsize_headroom(0,20,8000)==1);
    printf("Head-size upper resonance and source transitions: %d cases, bounded before PCM conversion\n",checked);
    return 0;
}
