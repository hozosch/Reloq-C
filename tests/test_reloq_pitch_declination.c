#include "reloq61_pitch_declination.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
int main(void)
{
    assert(reloq61_german_pitch_limit_exp(-500)==-500);
    assert(reloq61_german_pitch_limit_exp(0)==0);
    assert(reloq61_german_pitch_limit_exp(100)==100);
    assert(reloq61_german_pitch_limit_exp(407)==407);
    assert(reloq61_german_pitch_limit_exp(408)==408);
    assert(reloq61_german_pitch_limit_exp(900)==408);
    assert(fabs(exp(-reloq61_german_pitch_limit_exp(900)/10000.0)-0.96)<0.0001);
    assert(reloq61_pitch_limit_exp(900)==100);
    assert(reloq61_english_pitch_limit_exp(900)==0);
    puts("German OpenEVV declination capped near 4%; other language limits retained");
    return 0;
}
