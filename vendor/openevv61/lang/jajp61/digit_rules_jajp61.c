/* Language entrypoints for shared input digit conversion. */
#include "reloq61_digit_input.h"

int32_t reloq_jajp61_token_to_number(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_token_number(state,p1,p2);}

int32_t reloq_jajp61_token_to_digit(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_input_token_digit(state,p1,p2);}
