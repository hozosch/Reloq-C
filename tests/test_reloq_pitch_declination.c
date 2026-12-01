#include "reloq61_pitch_declination.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
static int enabled;
static int percent=100;
int reloq61_pitch_declination_percent(void) {return percent;}
int reloq61_pitch_smoothing_enabled(void) {return enabled;}
int main(void)
{
    assert(reloq61_german_pitch_limit_exp(900)==900);
    assert(reloq61_pitch_limit_exp(900)==900);
    assert(reloq61_english_pitch_limit_exp(900)==900);
    enabled=1;
    assert(reloq61_german_pitch_limit_exp(-500)==-500);
    assert(reloq61_german_pitch_limit_exp(0)==0);
    assert(reloq61_german_pitch_limit_exp(100)==100);
    assert(reloq61_german_pitch_limit_exp(407)==407);
    assert(reloq61_german_pitch_limit_exp(408)==408);
    assert(reloq61_german_pitch_limit_exp(900)==408);
    assert(fabs(exp(-reloq61_german_pitch_limit_exp(900)/10000.0)-0.96)<0.0001);
    assert(reloq61_pitch_limit_exp(900)==100);
    assert(reloq61_english_pitch_limit_exp(900)==0);
    enabled=0;
    for(percent=0;percent<100;++percent) {
        int32_t cap=reloq61_percent_pitch_limit_exp(1000000);
        assert(cap>=0 && reloq61_percent_pitch_limit_exp(-200)==-200);
        assert(reloq61_german_pitch_limit_exp(1000000)==cap);
        assert(reloq61_english_pitch_limit_exp(1000000)==cap);
        assert(fabs((1-exp(-cap/10000.0))*100-percent)<0.006);
    }
    percent=4;assert(reloq61_percent_pitch_limit_exp(100000)==408);
    percent=0;assert(reloq61_percent_pitch_limit_exp(100000)==0);
    percent=100;assert(reloq61_percent_pitch_limit_exp(100000)==100000);
    puts("Pitch decline percentage and legacy limits passed");
    return 0;
}
