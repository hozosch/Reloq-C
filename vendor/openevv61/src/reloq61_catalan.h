#ifndef RELOQ61_CATALAN_H
#define RELOQ61_CATALAN_H

#include <stdint.h>
#include <stddef.h>

#define RELOQ61_CATALAN 0x140000
const char *reloq61_ca_entry(const unsigned char *,size_t);
int reloq61_ca_insert_name(void *state);
typedef int (*reloq61_ca_spr_check)(void *,const char *,size_t);
int reloq61_ca_text(const char *,int,int,reloq61_ca_spr_check,void *,char **,size_t **);
void reloq61_ca_set_height(void *state,int32_t token_ref,unsigned phone);
const char *reloq61_ca_special(void *state,int32_t token_ref);

#endif
