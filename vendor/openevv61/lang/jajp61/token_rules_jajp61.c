/* Shared per-token control state, with language-specific record offsets. */
#include "reloq61_language_initialization.h"
static const struct reloq61_token_reset layout={
    .first=1674, .active=1678, .carry=1682,
    .pending=1382, .previous=1378,
    .clear={1382,1438,1466,1666,1590,1306,1558,1386,1294,1574}, .clear_count=10
};
int32_t reloq_jajp61_reset_token_vars(void *state,int32_t p0,int32_t p1)
{(void)p0;(void)p1;return reloq61_reset_token(state,&layout);}
