#include "independent_japanese_kana_word.h"
#include "reloq_japanese_romaji.h"
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define MAX_WORD 4096u

static int small(unsigned cp)
{
    return cp==0x30a1u||cp==0x30a3u||cp==0x30a5u||cp==0x30a7u||cp==0x30a9u||
           cp==0x30e3u||cp==0x30e5u||cp==0x30e7u||cp==0x30eeu||
           cp==0x30f5u||cp==0x30f6u;
}
static int special(unsigned cp)
{ return small(cp)||cp==0x30c3u||cp==0x30f3u||cp==0x30fcu; }

/* Conservative word-shape guard. This only inspects synthesized candidate
 * readings; ordinary Japanese input never passes through this function. */
static int valid_kana(const unsigned char *p,size_t n)
{
    if(!n||n%3)return 0;
    unsigned previous=0;
    for(size_t i=0;i<n;i+=3) {
        if(p[i]!=0xe3||p[i+1]<0x82||p[i+1]>0x83||p[i+2]<0x80||p[i+2]>0xbf)return 0;
        unsigned cp=((unsigned)(p[i]&15u)<<12)|((unsigned)(p[i+1]&63u)<<6)|(p[i+2]&63u);
        if(!((cp>=0x30a1u&&cp<=0x30fau)||cp==0x30fcu))return 0;
        if(!previous&&special(cp))return 0;
        if(small(cp)&&special(previous))return 0;
        if(cp==0x30fcu&&(previous==0x30fcu||previous==0x30c3u||previous==0x30f3u))return 0;
        if(previous==0x30c3u&&special(cp))return 0;
        previous=cp;
    }
    return previous!=0x30c3u;
}

static unsigned full_kana(unsigned cp)
{
    if(cp==0x30a1u||cp==0x30a3u||cp==0x30a5u||cp==0x30a7u||cp==0x30a9u||
       cp==0x30e3u||cp==0x30e5u||cp==0x30e7u||cp==0x30eeu)return cp+1u;
    if(cp==0x30f5u)return 0x30abu;
    if(cp==0x30f6u)return 0x30b1u;
    return cp;
}

/* A romaji fallback may contain isolated length or small-kana marks on
 * unusual letter runs. Repair only that generated fallback in place; do not
 * reinterpret ordinary Japanese source text or turn the word into letter
 * names. Each input and output code point remains three UTF-8 bytes. */
static int repair_fallback(unsigned char *p,size_t *length)
{
    size_t input=*length,used=0;unsigned previous=0;
    if(!input||input%3)return 0;
    for(size_t i=0;i<input;i+=3) {
        if(p[i]!=0xe3||p[i+1]<0x82||p[i+1]>0x83||p[i+2]<0x80||p[i+2]>0xbf)return 0;
        unsigned cp=((unsigned)(p[i]&15u)<<12)|((unsigned)(p[i+1]&63u)<<6)|(p[i+2]&63u);
        if(!((cp>=0x30a1u&&cp<=0x30fau)||cp==0x30fcu))return 0;
        if(small(cp)&&(!previous||special(previous)))cp=full_kana(cp);
        if(cp==0x30f3u&&(!previous||previous==0x30c3u))cp=0x30ccu;
        if(cp==0x30fcu&&(!previous||previous==0x30fcu||
                          previous==0x30c3u||previous==0x30f3u))continue;
        if(cp==0x30c3u&&(!previous||previous==0x30c3u||i+3==input))continue;
        p[used++]=0xe3;
        p[used++]=(unsigned char)(0x80u|((cp>>6)&63u));
        p[used++]=(unsigned char)(0x80u|(cp&63u));
        previous=cp;
    }
    if(!used)return 0;
    p[used]=0;*length=used;return valid_kana(p,used);
}

/* The current Japanese analyzer loses the onset of these three foreign-yoon
 * combinations. Keep the existing source-documented workaround scoped to
 * synthesized foreign readings; source Japanese text remains untouched. */
static void adapt_foreign_yoon(unsigned char *p,size_t n)
{
    static const unsigned char u[]={0xe3,0x82,0xa6};
    for(size_t i=0;i+6<=n;i+=3) {
        if(memcmp(p+i,u,3))continue;
        if(p[i+3]==0xe3&&p[i+4]==0x82) {
            if(p[i+5]==0xa3)p[i+5]=0xa4; /* ィ -> イ */
            else if(p[i+5]==0xa7)p[i+5]=0xa8; /* ェ -> エ */
            else if(p[i+5]==0xa9)p[i+5]=0xaa; /* ォ -> オ */
        }
    }
}

int rjp_independent_kana_word(const RjpKanaModel *model,const char *word,
    size_t length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result)
{
    if(!written||!result)return 0;
    *written=0;memset(result,0,sizeof *result);
    if(!word||!length||length>MAX_WORD||input_end<=input_start||!output)return 0;
    for(size_t i=0;i<length;++i) {
        unsigned char c=(unsigned char)word[i];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')))return 0;
    }
    unsigned char canonical[256];size_t n=0;
    int status=reloq_japanese_canonical_family_lookup((const unsigned char *)word,
                                                       length,canonical,sizeof canonical,&n);
    if(status==1) {
        *written=n;*result=(RjpKanaWord){input_start,input_end,RJP_KANA_SOURCE_CANONICAL,RJP_KANA_PHONETIC,0};
        if(capacity<=n)return -1;
        memcpy(output,canonical,n+1);return 1;
    }
    if(status<0)return 0;
    unsigned char *reading=NULL;int origin=RJP_KANA_SOURCE_NONE;
    if(model) {
        char dummy=0;size_t required=0;
        status=rjp_kana_predict(model,word,length,&dummy,0,&required);
        if(status==-1&&required<SIZE_MAX) {
            reading=malloc(required+1);
            if(!reading)return 0;
            status=rjp_kana_predict(model,word,length,(char *)reading,required+1,&n);
            if(status==1&&valid_kana(reading,n))origin=RJP_KANA_SOURCE_MODEL;
            else {free(reading);reading=NULL;}
        }
    }
    if(!reading) {
        if(length>(SIZE_MAX-1)/12)return 0;
        size_t size=length*12+1;
        reading=malloc(size);
        if(!reading)return 0;
        n=0;status=reloq_japanese_romaji((const unsigned char *)word,length,reading,size,&n);
        if(status!=1||(!valid_kana(reading,n)&&!repair_fallback(reading,&n))) {
            free(reading);return 0;
        }
        origin=RJP_KANA_SOURCE_ROMAJI;
    }
    adapt_foreign_yoon(reading,n);
    *written=n;*result=(RjpKanaWord){input_start,input_end,origin,RJP_KANA_READING,0};
    if(capacity<=n){free(reading);return -1;}
    memcpy(output,reading,n+1);free(reading);return 1;
}
