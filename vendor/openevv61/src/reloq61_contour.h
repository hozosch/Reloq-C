#ifndef RELOQ61_CONTOUR_H
#define RELOQ61_CONTOUR_H
#include <stdint.h>

/* Byte offsets into the adapter's existing fixed-point phrase record. */
struct reloq61_contour_layout {
    unsigned origin, last_time, baseline, extent, next_time, initial_extent;
};

int32_t reloq61_contour_step(void *, int32_t, int32_t, int32_t, int32_t, int32_t);
int32_t reloq61_contour_window(void *, const struct reloq61_contour_layout *, int32_t);
int32_t reloq61_contour_position(void *, const struct reloq61_contour_layout *,
                                  int32_t, int32_t);
#endif
