#include "reloq_headsize.h"
#include <math.h>

/* Leave up to 2.5 dB of headroom where the restored parallel bands meet the
 * female small-head tract, and up to 2 dB for extreme male 8-kHz heads. This
 * fixed gain varies smoothly before PCM, not as a peak-triggered limiter. */
float reloq_headsize_headroom(int gender,int head,int sample_rate)
{
    if(!gender && sample_rate==8000 && head<20) {
        double t=(20-head)/20.0;
        t=t*t*(3-2*t);
        return (float)(1.0-.20*t);
    }
    if(!gender || sample_rate<11025 || head<=22 || head>=50)return 1.0f;
    double t=head<30?(head-22)/8.0:head<=42?1.0:(50-head)/8.0;
    t=t*t*(3-2*t);
    return (float)(1.0-.25*t);
}

/* Smooth the old small-model source steps without changing the normal
 * voice or the smallest child preset. Integer dB values remain bounded. */
int reloq_headsize_source_offset(int gender,int head,int sample_rate)
{
    if(!gender) {
        if(sample_rate!=8000 || head>=30)return 4;
        if(head<=25)return 7;
        return 4+(3*(30-head)+2)/5;
    }
    if(sample_rate==8000) {
        if(head<=30)return 5;
        if(head<40)return 5-(2*(head-30)+5)/10;
        return 3;
    }
    if(head<=25)return 5;
    if(head<30)return 3+(2*(30-head)+2)/5;
    return 3;
}

/* Maximum magnitude of a DC-normalized second-order resonator. Its two
 * poles are stable for positive bandwidth; limiting the actual magnitude,
 * rather than only the final PCM, prevents a narrow Nyquist whistle. */
static double upper_pole_peak(double frequency,double bandwidth,double rate)
{
    const double pi=3.14159265358979323846;
    double radius=exp(-pi*bandwidth/rate);
    double b=2*radius*cos(2*pi*frequency/rate),c=-radius*radius;
    double numerator=1-b-c;
    if(radius<1e-8)return 1;
    double u=-b*(1-c)/(4*c);
    if(u< -1)u=-1;
    if(u>1)u=1;
    double denominator=(1+c)*(1+c)+b*b-2*b*(1-c)*u-4*c*u*u;
    return fabs(numerator)/sqrt(fmax(denominator,1e-24));
}

void reloq_headsize_smooth(int head,int gender,float sample_rate,float c[62])
{
    if(head>=50)return;
    const int threshold=gender?40:30;
    double t=head<=threshold?0:(double)(head-threshold)/(50-threshold);
    if(t>1)t=1;
    t=t*t*(3-2*t);
    /* At 8 kHz the inherited fourth noise pole switches from a 1000-Hz
     * bandwidth to 500 Hz at the model boundary. Keep it broad around the
     * transition, then return gradually to the normal model by size 50. */
    if(sample_rate==8000) {
        c[46]=fmaxf(c[46],(float)(1000-650*t));
        c[47]=fmaxf(c[47],(float)(1000-500*t));
    }
    /* The provider also switches these endpoint widths at 40. Undo that
     * step gradually before bounding the newly enabled top resonance. */
    if(!gender && sample_rate>=11025 && head>30 && head<=40)
        c[20]/=(float)exp(log(8.0)*(head-30)/10.0);
    if(gender && sample_rate>=11025 && head>30 && head<=40)
        c[18]/=(float)exp(log(1.6)*(head-30)/10.0);
    if(gender && head>30 && head<=40 && c[2]>0) {
        const float old_open=sample_rate==8000?70.0f:85.0f;
        c[3]=fminf(100.0f,c[3]*(old_open+15.0f*(head-30)/10.0f)/old_open);
    }
    /* Some small male sibilants put F4 above F5 after the old four-pole
     * choice. Restore the ordered upper endpoints before adding F5. */
    if(!gender && head<=30 && sample_rate>=11025 && c[17]>c[19]-100)
        c[17]=fmaxf(c[15]+100,c[19]-250);
    const int f=sample_rate==8000?17:19,b=f+1;
    const double reference=sample_rate==8000?8000.0:11025.0;
    if(c[f]<0)c[f]=0;
    if(c[f]>reference*.475)c[f]=(float)(reference*.475);
    double width=fmax(c[b],100.0);
    c[b]=(float)width;
    double natural=upper_pole_peak(c[f],width,reference);
    if(!isfinite(natural))natural=1e12;
    /* Release the 3.5-dB ceiling gradually towards the unmodified model.
     * This does not limit, clip or buffer the generated PCM. */
    const double limit=exp(log(1.5)*(1-t)+log(fmax(1.5,natural))*t);
    if(natural<=limit)return;
    double high=reference*4;
    for(int i=0;i<16;++i) {
        double mid=(width+high)*.5;
        if(upper_pole_peak(c[f],mid,reference)>limit)width=mid;else high=mid;
    }
    c[b]=(float)high;
}
