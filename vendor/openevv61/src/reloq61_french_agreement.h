/* French numeral agreement at the boundary immediately following "un". */
#ifndef RELOQ61_FRENCH_AGREEMENT_H
#define RELOQ61_FRENCH_AGREEMENT_H

#include "delta.h"

/* The language has already classified the following unit and supplied its
 * suffix spelling. For a half, the end of "un" precedes the second word.
 * Both callers pass a tracked token so insertions can move its position. */
static inline void reloq61_french_agree_one(delta_state *state,
                                             const delta_token *end_of_one,
                                             int16_t gender, int16_t feminine,
                                             const uint8_t *suffix)
{
    if (gender != feminine) return;
    rpta_loadp(state, end_of_one);
    insert_l(state, 1, 2, suffix, 0);
}

#endif
