#include "reloq_headsize_blend.h"
#include <assert.h>
#include <complex.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static double complex pole(double frequency,double width,double rate,double at)
{
    const double pi=3.14159265358979323846;
    double r=exp(-pi*width/rate),a=2*r*cos(2*pi*frequency/rate),b=-r*r;
    double complex z=cexp(-I*2*pi*at/rate);
    return (1-a-b)/(1-a*z-b*z*z);
}
static double low_notch(double zero_width)
{
    return 20*log10(cabs(pole(250,90,8000,250)/pole(250,zero_width,8000,250)));
}
static void setup(float c[62])
{
    memset(c,0,62*sizeof *c);
    c[2]=50;c[17]=3900;c[18]=495;
    c[31]=c[33]=250;c[32]=90;c[34]=15;
}
int main(void)
{
    float c[62];double previous=low_notch(15);
    for(int head=25;head<=30;++head) {
        setup(c);(void)reloq_headsize_blend(0,head,8000,c);
        double notch=low_notch(c[34]);
        assert(notch>=previous-1e-5 && notch<=0.0);
        previous=notch;
    }
    assert(previous>-1.0); /* head 31 has a cancelling, zero-dB pole/zero pair */
    setup(c);(void)reloq_headsize_blend(0,31,8000,c);assert(c[34]==15);
    setup(c);c[2]=0;(void)reloq_headsize_blend(0,30,8000,c);assert(c[34]==15);
    setup(c);(void)reloq_headsize_blend(1,30,8000,c);assert(c[34]==15);
    setup(c);(void)reloq_headsize_blend(0,30,11025,c);assert(c[34]==15);
    puts("8-kHz lower resonance: low notch approaches the upper model without changing unvoiced controls");
    return 0;
}
