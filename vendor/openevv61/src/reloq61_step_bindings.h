#ifndef RELOQ61_STEP_BINDINGS_H
#define RELOQ61_STEP_BINDINGS_H
#include "reloq61_contour.h"
int32_t RELOQ61_STEP(f0_step)(void *state,int32_t p0,int32_t p1,int32_t p2,
                               int32_t p3,int32_t p4,int32_t p5)
{
    (void)p0;
    return reloq61_contour_step(state,p1,p2,p3,p4,p5);
}
#undef RELOQ61_STEP
#endif
