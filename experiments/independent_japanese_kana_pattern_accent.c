#include "independent_japanese_kana_pattern_accent.h"
#include <stdint.h>
#include <string.h>

#define MAX_MORAE 255u

typedef struct { uint64_t key;uint16_t observations,votes;uint8_t offset; } RjpKanaAccentRule;
#include "independent_japanese_kana_accent_data.inc"

static int small(unsigned cp)
{
    return cp==0x30a1u||cp==0x30a3u||cp==0x30a5u||cp==0x30a7u||cp==0x30a9u||
           cp==0x30e3u||cp==0x30e5u||cp==0x30e7u||cp==0x30eeu||
           cp==0x30f5u||cp==0x30f6u;
}
static int special(unsigned cp)
{ return small(cp)||cp==0x30c3u||cp==0x30f3u||cp==0x30fcu; }

static const RjpKanaAccentRule *lookup(uint64_t key)
{
    size_t lo=0,hi=sizeof source_accent_rules/sizeof *source_accent_rules;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        if(source_accent_rules[mid].key<key)lo=mid+1;else hi=mid;
    }
    return lo<sizeof source_accent_rules/sizeof *source_accent_rules&&
        source_accent_rules[lo].key==key?source_accent_rules+lo:NULL;
}

int rjp_kana_source_accent(const char *kana,size_t length,RjpKanaAccentHint *hint)
{
    if(!hint)return 0;
    memset(hint,0,sizeof *hint);
    if(!kana||!length||length%3)return 0;
    uint16_t groups[MAX_MORAE];unsigned char starts[MAX_MORAE];
    size_t n=0,mora=0;unsigned previous=0;int may_attach=0;
    for(size_t i=0;i<length;i+=3) {
        const unsigned char *p=(const unsigned char *)kana+i;
        if(p[0]!=0xe3||p[1]<0x82||p[1]>0x83||p[2]<0x80||p[2]>0xbf)return 0;
        unsigned cp=((unsigned)(p[0]&15u)<<12)|((unsigned)(p[1]&63u)<<6)|(p[2]&63u);
        if(!((cp>=0x30a1u&&cp<=0x30fau)||cp==0x30fcu))return 0;
        if(small(cp)) {
            if(!may_attach||!n)return 0;
            groups[n-1]=(uint16_t)(groups[n-1]|(cp-0x30a0u));
            may_attach=0;previous=cp;continue;
        }
        if(cp==0x30fcu||cp==0x30f3u||cp==0x30c3u) {
            if(!mora||mora>=MAX_MORAE||
               (previous==0x30c3u&&special(cp))||
               (cp==0x30fcu&&(previous==0x30fcu||previous==0x30f3u))||
               (cp==0x30c3u&&i+3==length))return 0;
            ++mora;may_attach=0;previous=cp;continue;
        }
        if(n>=MAX_MORAE||mora>=MAX_MORAE)return 0;
        ++mora;groups[n]=(uint16_t)((cp-0x30a0u)<<7);starts[n]=(unsigned char)mora;
        ++n;may_attach=1;previous=cp;
    }
    if(!n)return 0;
    static const unsigned char widths[]={3,3,2,2,1,1,0,0};
    for(unsigned level=0;level<sizeof widths/sizeof *widths;++level) {
        size_t count=widths[level],first=n>count?n-count:0;
        uint64_t packed=0;
        if(count)for(size_t i=first;i<n;++i)packed=(packed<<14)|groups[i];
        uint64_t key=((uint64_t)level<<61)|((uint64_t)n<<53)|
            ((uint64_t)((level&1u)?0:mora)<<45)|packed;
        const RjpKanaAccentRule *rule=lookup(key);
        if(rule&&rule->offset<n) {
            hint->stress_mora=starts[n-1-rule->offset];
            hint->observations=rule->observations;hint->votes=rule->votes;hint->level=level;
            return 1;
        }
    }
    return 0;
}
