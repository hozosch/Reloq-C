/* Prefer the nominal sense after an adjectival past participle. Read the
 * native word and character projections without changing their cursors,
 * fences, pronunciation dictionaries or caller-visible source positions. */
#ifndef RELOQ61_ENGLISH_PARTICIPLE_H
#define RELOQ61_ENGLISH_PARTICIPLE_H
#include "delta.h"
#include <string.h>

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

static inline int reloq61_english_participle_noun_context(void *state)
{
    delta_state *d=state;
    if(!d||!d->vars||deltaErrorThrown(d))return 0;
    int32_t start=0,end=0;
    memcpy(&start,(const unsigned char *)state+DG_BASE+584,4);
    memcpy(&end,(const unsigned char *)state+DG_BASE+592,4);
    if(!start||!end)return 0;

    /* English word category 24 is verb-or-adjective and subcategory 7 is
     * a past participle, including irregulars such as seen and heard. */
    int32_t at=start,node=0;
    for(unsigned steps=0;at&&steps<1024;++steps) {
        node=vgetsc(d,1,0,at,4);
        if(!node||node==at)return 0;
        if(!(*EVV_AT(const int32_t *,node)&2))break;
        at=node;node=0;
    }
    if(!node)return 0;
    void *fields=TFLDS(EVV_AT(void *,node));
    if(*(const unsigned char *)delta_record_field(&vstmtbl[4],1,fields)!=24 ||
       *(const unsigned char *)delta_record_field(&vstmtbl[4],2,fields)!=7)return 0;

    /* Require adjacent words: punctuation or inline controls may separate
     * a participle from an unrelated verb in the next phrase. */
    at=start;int c=reloq61_english_context_character(d,&at,1),space=0;
    while(c==' '||c=='\t'){space=1;c=reloq61_english_context_character(d,&at,1);}
    if(!space||c<'a'||c>'z')return 0;
    char previous[64];size_t n=0;
    while(c>='a'&&c<='z') {
        if(n+1>=sizeof previous)return 0;
        previous[n++]=(char)c;c=reloq61_english_context_character(d,&at,1);
    }
    previous[n]=0;
    /* Help can govern a bare infinitive: "helped record music". */
    if(!strcmp(previous,"depleh"))return 0;

    return 1;
}
#endif
