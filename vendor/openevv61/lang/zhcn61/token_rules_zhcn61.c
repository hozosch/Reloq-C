/* Shared per-token control state, with language-specific record offsets. */
#include "reloq61_language_initialization.h"
static const struct reloq61_token_reset layout={
    .first=1678, .active=1682, .carry=1686,
    .pending=1386, .previous=1382,
    .clear={1386,1442,1470,1670,1594,1310,1562,1390,1298,1578}, .clear_count=10
};
int32_t reloq_zhcn61_reset_token_vars(void *state,int32_t p0,int32_t p1)
{(void)p0;(void)p1;return reloq61_reset_token(state,&layout);}
