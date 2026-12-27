#include "reloq_headsize_blend.h"
#include "reloq_voice_filter.h"
#include <math.h>

static float transition(int head,int boundary)
{
    if(head<=boundary-5||head>boundary)return 0;
    float t=(head-(boundary-5))/6.0f;
    return 1.0f-t*t*(3.0f-2.0f*t);
}

unsigned reloq_headsize_reference_formants(int gender,int head,float rate)
{
    if(rate<16000)return 0;
    int boundary=reloq_voice_small_head_limit(gender);
    return head>boundary||transition(head,boundary)>0?5u:4u;
}

/* At the 8-kHz male boundary the native source offset jumps by three
 * level units. Ease only the voiced excitation over the lower five sizes;
 * consonant excitation retains the pre-smoothing source and channel. */
long reloq_headsize_8k_voice_adjustment(int gender,int head,float rate)
{
    if(rate!=8000||gender||head<=25||head>30)return 0;
    float t=(head-25)/5.0f;
    t=t*t*(3.0f-2.0f*t);
    return -(long)lroundf(3.0f*t);
}

/* Bound a DC-normalised upper pole close to the old Nyquist while it is
 * blended in. Outside the five-step transition it remains exactly native. */
static double pole_peak(double f,double b,double rate)
{
    const double pi=3.14159265358979323846;
    double r=exp(-pi*b/rate),x=2*r*cos(2*pi*f/rate),y=-r*r;
    if(r<1e-8)return 1;
    double u=-x*(1-y)/(4*y);
    if(u< -1)u=-1;
    if(u>1)u=1;
    double den=(1+y)*(1+y)+x*x-2*x*(1-y)*u-4*y*u*u;
    return fabs(1-x-y)/sqrt(fmax(den,1e-24));
}
float reloq_headsize_blend(int gender,int head,float rate,float c[62])
{
    const float male_band=rate>=11025&&!gender?transition(head,40):0;
    if(male_band>0)c[20]*=expf(-logf(8.0f)*(1-male_band));
    if(rate==8000&&gender)return 0;
    const int boundary=reloq_voice_small_head_limit(gender);
    float bypass=transition(head,boundary);
    if(bypass<=0)return 0;
    if(rate==8000 && !gender && c[2]>0 && c[31]>0 &&
       fabsf(c[31]-c[33])<1.0f && c[34]>0 && c[34]<c[32]) {
        /* The three-pole 8-kHz model narrows the tracheal zero from its
         * pole's bandwidth, creating an abrupt low-frequency notch at
         * 31/30. Approach the four-pole cancellation in the same five
         * lower head sizes, while leaving unvoiced frication untouched. */
        float voice=fminf(1.0f,c[2]/20.0f);
        c[34]+=(c[32]-c[34])*(1.0f-bypass)*voice;
    }
    /* The female endpoint can already have pronounced upper resonances.
     * Approach it slightly more conservatively to avoid an overshoot. */
    if(gender&&rate>=11025)bypass=1.0f-(1.0f-bypass)*0.9f;
    if(gender&&rate>=11025) {
        c[18]*=expf(-logf(1.6f)*(1-bypass));
        if(c[2]>0)c[3]=fminf(100,c[3]*(1.0f+(15.0f/85.0f)*(1-bypass)));
    }
    const int f=rate==8000?17:19,b=f+1;
    const double reference=rate==8000?8000:11025;
    double frequency=fmax(0,c[f]);
    frequency+=(fmin(frequency,reference*.475)-frequency)*bypass;
    c[f]=(float)frequency;
    double width=fmax(100,c[b]);
    double natural=pole_peak(frequency,width,reference);
    if(!isfinite(natural))natural=1e12;
    /* At 8 kHz the fourth pole is near Nyquist. Approach its native
     * bandwidth gradually instead of keeping it broad at the boundary,
     * while still bounding the introduced resonance. */
    double cap=rate==8000?exp(log(2.0)*bypass+log(41.0)*(1-bypass)):
        exp(log(fmax(1.5,natural))*(1-bypass)+log(1.5)*bypass);
    if(natural>cap) {
        double high=reference*4;
        for(int k=0;k<16;++k) {
            double middle=(width+high)*.5;
            if(pole_peak(frequency,middle,reference)>cap)width=middle;
            else high=middle;
        }
        c[b]=(float)high;
    }
    return bypass;
}
