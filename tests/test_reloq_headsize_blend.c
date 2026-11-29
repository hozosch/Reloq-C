#include "reloq_headsize_blend.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static void initial(float c[62])
{
    memset(c,0,62*sizeof *c);
    c[2]=60;c[3]=85;c[15]=2900;c[17]=3800;c[18]=330;
    c[19]=4600;c[20]=260;
}
int main(void)
{
    const int samples[]={8000,11025,16000,48000};
    unsigned checked=0;
    for(unsigned i=0;i<sizeof samples/sizeof *samples;++i)for(int gender=0;gender<=1;++gender) {
        float prev=1;
        int boundary=gender?40:30;
        for(int h=0;h<=100;++h) {
            float c[62],unchanged[62];initial(c);memcpy(unchanged,c,sizeof c);
            float bypass=reloq_headsize_blend(gender,h,(float)samples[i],c);
            int switch_region=!(gender&&samples[i]==8000)&&h>boundary-5&&h<=boundary;
            int width_region=!gender&&samples[i]>=11025&&h>35&&h<=40;
            if(!switch_region&&!width_region)assert(!memcmp(c,unchanged,sizeof c)&&bypass==0);
            if(switch_region) {
                assert(isfinite(bypass)&&bypass>0&&bypass<prev);prev=bypass;
                assert(isfinite(c[19])&&isfinite(c[20]));
                if(gender)assert(c[3]>85&&c[3]<=100);
            } else assert(bypass==0);
            if(samples[i]>=16000)assert(reloq_headsize_reference_formants(gender,h,(float)samples[i])==
                (h>boundary-5?5u:4u));
            ++checked;
        }
    }
    printf("Head-size blend: %u bounds, monotonicity and unaffected-voice checks\n",checked);
    return 0;
}
