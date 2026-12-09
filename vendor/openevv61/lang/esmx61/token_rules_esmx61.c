/* Shared per-token control state, with language-specific record offsets. */
#include "reloq61_language_initialization.h"
static const struct reloq61_token_reset layout={
    .first=1662, .active=1666, .carry=1670,
    .pending=1370, .previous=1366,
    .clear={1370,1426,1454,1654,1578,1294,1546,1374,1282,1562}, .clear_count=10
};
int32_t reloq_esmx61_reset_token_vars(void *state,int32_t p0,int32_t p1)
{(void)p0;(void)p1;return reloq61_reset_token(state,&layout);}
