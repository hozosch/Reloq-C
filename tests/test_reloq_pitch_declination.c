#include "reloq61_pitch_declination.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
static int enabled;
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
    puts("Original and optional 2.2 pitch-declination limits passed");
    return 0;
}
