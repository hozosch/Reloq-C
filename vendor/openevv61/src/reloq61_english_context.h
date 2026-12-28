/* Read the English character projection without moving the scanner. */
#ifndef RELOQ61_ENGLISH_CONTEXT_H
#define RELOQ61_ENGLISH_CONTEXT_H
#include "delta.h"

static inline int reloq61_english_context_character(delta_state *d,int32_t *position,int back)
{
    static const unsigned char alphabet[]={
#include "reloq61_english_alphabet.inc"
    };
    for(unsigned steps=0;*position&&steps<1024;++steps) {
        int32_t node=vgetsc(d,back,0,*position,1);
        if(!node || node==*position)return -1;
        if(*EVV_AT(const int32_t *,node)&2){*position=node;continue;}
        const void *fields=TFLDS(EVV_AT(void *,node));
        unsigned name=*(const unsigned char *)delta_record_field(&vstmtbl[1],0,(void *)fields);
        *position=*EVV_AT(const int32_t *,node+(back?0:4))&~3;
        if(name>=sizeof alphabet)return -1;
        unsigned char c=alphabet[name];
        return c>='A'&&c<='Z'?c+('a'-'A'):c;
    }
    return -1;
}

#endif
