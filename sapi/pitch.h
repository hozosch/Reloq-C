#ifndef RELOQ_SAPI_PITCH_H
#define RELOQ_SAPI_PITCH_H
#include <math.h>

/* NVDA's SAPI5 driver maps slider positions 0, 50 and 100 to MiddleAdj
 * -25, 0 and +25. Scale each half in native ECI units around the saved
 * profile pitch. Clamp before arithmetic, even for extreme XML values. */
static int sapi_native_pitch(int base,long adjustment)
{
    if(adjustment<=-25)return 0;
    if(adjustment>=25)return 100;
    int span=adjustment<0?base:100-base;
    return base+(int)lround(span*adjustment/25.0);
}

/* Exact Hz mode follows SAPI 5.4's 24 steps per octave. Fifteen octaves
 * already cover the entire 1..24000 Hz range. */
static int sapi_hertz_pitch(int base,long adjustment)
{
    if(adjustment>=360)return 24000;
    if(adjustment<=-360)return 1;
    double wanted=base*exp2(adjustment/24.0);
    if(wanted<=1.0)return 1;
    if(wanted>=24000.0)return 24000;
    return (int)lround(wanted);
}
#endif
