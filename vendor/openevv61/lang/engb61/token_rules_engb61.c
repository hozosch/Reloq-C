/* Shared per-token control state, with language-specific record offsets. */
#include "reloq61_language_initialization.h"
static const struct reloq61_token_reset layout={
    .first=1758, .active=1762, .carry=1766,
    .pending=1466, .previous=1462,
    .clear={1466,1522,1550,1750,1674,1390,1642,1470,1378,1658}, .clear_count=10
};
int32_t reloq_engb61_reset_token_vars(void *state,int32_t p0,int32_t p1)
{(void)p0;(void)p1;return reloq61_reset_token(state,&layout);}
