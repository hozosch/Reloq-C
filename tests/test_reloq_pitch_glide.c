#include "reloq_pitch_glide.h"
#include "reloq_intonation.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

static int near(double a,double b) { return fabs(a-b)<1e-9; }

int main(void)
{
    struct reloq_intonation c=reloq_default_intonation();
    assert(reloq_intonation_target(c,1550,1200)==1550);
    c.range_percent=50;
    assert(reloq_intonation_target(c,1550,1200)==1375);
    assert(reloq_intonation_target(c,900,1200)==1050);
    c.range_percent=0;
    assert(reloq_intonation_target(c,1550,1200)==1200);
    c.range_percent=200;
    assert(reloq_intonation_target(c,1550,1200)==1900);
    assert(reloq_intonation_target(c,500,1200)==10);
    c.minimum_hz=90;c.maximum_hz=150;
    assert(reloq_intonation_target(c,0,1200)==0);
    assert(reloq_intonation_target(c,500,1200)==900);
    assert(reloq_intonation_target(c,1550,1200)==1500);
    c.minimum_hz=160;
    assert(reloq_intonation_target(c,1400,1200)==1500);
    struct reloq_pitch_glide g={0};
    assert(near(reloq_pitch_glide_value(&g,1.0,40),1.0));
    /* Start an octave rise; at halfway log-frequency gives half an octave. */
    assert(near(reloq_pitch_glide_value(&g,2.0,40),1.0));
    reloq_pitch_glide_advance(&g,20,40);
    assert(near(reloq_pitch_glide_value(&g,2.0,40),sqrt(2.0)));
    /* An overlapping change starts at the reached value, without a jump. */
    assert(near(reloq_pitch_glide_value(&g,0.5,40),sqrt(2.0)));
    reloq_pitch_glide_advance(&g,40,40);
    assert(near(reloq_pitch_glide_value(&g,0.5,40),0.5));
    reloq_pitch_glide_advance(&g,100,40);
    assert(near(reloq_pitch_glide_value(&g,0.5,40),0.5));
    puts("Pitch glide: exact endpoints, logarithmic midpoint and interrupted ramp passed");
    return 0;
}
