#include "reloq_core.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    const struct reloq_core_clock clock=reloq_core_clock_for_rate(8000);
    struct reloq_core_voiced_formants f={0};
    f.highest_formant=4;
    f.nasal_pole=(struct reloq_core_formant){280,90};f.nasal_zero=f.nasal_pole;
    f.tracheal_pole=(struct reloq_core_formant){250,90};f.tracheal_zero=f.tracheal_pole;
    const float hz[]={500,1500,2400,3400},bw[]={70,100,150,700};
    for(int i=0;i<4;++i)f.oral[i]=(struct reloq_core_formant){hz[i],bw[i]};
    struct reloq_core_voiced_bank banks[3];memset(banks,0,sizeof banks);
    for(int i=0;i<3;++i) {
        f.top_pole_bypass=i*.5f;
        assert(!reloq_core_voiced_bank_configure(&banks[i],&clock,&f,1,0));
    }
    float x[3][512];
    for(int i=0;i<512;++i)for(int j=0;j<3;++j)
        x[j][i]=(i==0?1.0f:0.0f)+(i==121?0.5f:0.0f);
    for(int j=0;j<3;++j)assert(!reloq_core_voiced_bank_process(&banks[j],x[j],512));
    for(int i=0;i<512;++i)assert(fabsf(x[1][i]-(x[0][i]+x[2][i])*.5f)<1e-5f);
    puts("Serial transition: common-source halfway blend and filter histories verified");
    return 0;
}
