/* Language entrypoint for the shared 16-bit scalar calculation. */
#include "reloq61_scalar_state.h"
int32_t reloq_zhcn61_absval(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq_scalar_absval(state,p1,p2);}
