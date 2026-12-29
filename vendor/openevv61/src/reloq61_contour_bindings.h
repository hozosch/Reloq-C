#ifndef RELOQ61_CONTOUR_BINDINGS_H
#define RELOQ61_CONTOUR_BINDINGS_H
#include "reloq61_contour.h"
int32_t RELOQ61_CONTOUR(modulate_pwind)(void *state,int32_t p0,int32_t p1)
{
    (void)p0;
    return reloq61_contour_window(state,&contour_layout,p1);
}

int32_t RELOQ61_CONTOUR(valid_f0_posn)(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    return reloq61_contour_position(state,&contour_layout,p1,p2);
}
#undef RELOQ61_CONTOUR
#endif
