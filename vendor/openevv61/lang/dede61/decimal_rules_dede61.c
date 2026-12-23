/* Language entrypoints for shared decimal operations. */
#include "reloq61_decimal.h"
#include "delta.h"

int32_t reloq_dede61_modulus(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_decimal_remainder(state,p1,p2,p3);}

int32_t reloq_dede61_strip_last_digit(void *state,int32_t p0,int32_t p1,int32_t p2)
{(void)p0;return reloq61_decimal_split(state,p1,p2,RELOQ61_GERMAN_TEN_THOUSANDTHS);}

int32_t reloq_dede61_string_to_number(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_decimal_read(state,p1,p2,p3,DK_LONG);}

int32_t reloq_dede61_string_to_short(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{(void)p0;return reloq61_decimal_read(state,p1,p2,p3,DK_SHORT2);}
