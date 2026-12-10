/* Independent C reader for a CMUdict-only letter-context model.
 * Model and algorithm provenance: data/japanese_latin_g2p/README.md.
 * This research path does not read legacy Japanese or English rule tables. */
#include "independent_japanese_oov.h"
#include <limits.h>
#include <string.h>

#define HEADER_SIZE 72u
#define RULE_SIZE 9u
#define MAX_WORD 4096u
static const unsigned char source_sha256[32]={
    0x82,0x70,0x1a,0xae,0xf2,0x12,0x8d,0x1b,0x25,0xde,0x90,0xca,0x3b,0xb7,0x8e,0xda,
    0xd4,0x91,0xa0,0x8e,0xb6,0x5e,0x07,0xf1,0x35,0xa5,0x0d,0x85,0x4b,0x8f,0xf6,0x4b
};
static const unsigned char lefts[9]={4,3,3,2,2,1,1,0,0};
static const unsigned char rights[9]={4,4,3,3,2,2,1,1,0};

static uint32_t get32(const unsigned char *p)
{ return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24); }
static uint64_t get64(const unsigned char *p)
{ return (uint64_t)get32(p)|((uint64_t)get32(p+4)<<32); }

int rjp_oov_init(RjpOovModel *model,const void *bytes,size_t size)
{
    const unsigned char *p=bytes;uint32_t nr,nl,np,ra,la,pa,total;
    if(!model)return 0;
    memset(model,0,sizeof *model);
    if(!p||size<HEADER_SIZE||memcmp(p,"RJPOOV01",8)||get32(p+8)!=1||
       memcmp(p+40,source_sha256,sizeof source_sha256))return 0;
    nr=get32(p+12);nl=get32(p+16);np=get32(p+20);
    ra=get32(p+24);la=get32(p+28);pa=get32(p+32);total=get32(p+36);
    if(!nr||nr>100000||!nl||nl>256||!np||np>255||ra!=HEADER_SIZE||
       (uint64_t)ra+(uint64_t)nr*RULE_SIZE!=la||
       (uint64_t)la+(uint64_t)nl*2u!=pa||
       (uint64_t)pa+(uint64_t)np*4u!=total||(size_t)total!=size)return 0;
    uint64_t previous=0;
    for(uint32_t i=0;i<nr;++i) {
        const unsigned char *r=p+ra+(size_t)i*RULE_SIZE;
        uint64_t key=get64(r);
        if((i&&key<=previous)||(key>>60)>8||r[8]>=nl)return 0;
        previous=key;
    }
    for(uint32_t i=0;i<nl;++i) {
        const unsigned char *l=p+la+(size_t)i*2u;
        if(l[0]>np||l[1]>np||(!l[0]&&l[1]))return 0;
    }
    for(uint32_t i=0;i<np;++i) {
        const unsigned char *s=p+pa+(size_t)i*4u;size_t n=0;
        while(n<4&&s[n])++n;
        if(!n||n>3)return 0;
        for(size_t j=0;j<n;++j)
            if(!((s[j]>='A'&&s[j]<='Z')||(j+1==n&&s[j]>='0'&&s[j]<='2')))return 0;
        for(size_t j=n;j<4;++j)if(s[j])return 0;
    }
    model->bytes=p;model->size=size;model->rules=nr;model->labels=nl;
    model->phones=np;model->rule_at=ra;model->label_at=la;model->phone_at=pa;
    return 1;
}

static unsigned char char_id(unsigned char c)
{
    if(c>='A'&&c<='Z')c=(unsigned char)(c+('a'-'A'));
    if(c>='a'&&c<='z')return (unsigned char)(c-'a'+1);
    return c=='\''?27:0;
}

static uint64_t context_key(const char *word,size_t length,size_t at,unsigned level)
{
    unsigned l=lefts[level],r=rights[level];uint64_t key=level;
    for(int delta=-(int)l;delta<=(int)r;++delta) {
        unsigned char id=28;
        if((delta>=0&&(size_t)delta<length-at)||
           (delta<0&&(size_t)(-delta)<=at)) {
            size_t pos=delta<0?at-(size_t)(-delta):at+(size_t)delta;
            id=char_id((unsigned char)word[pos]);
        }
        key=(key<<5)|id;
    }
    return key|((uint64_t)level<<60);
}

static int find_label(const RjpOovModel *model,uint64_t key,unsigned *label)
{
    size_t lo=0,hi=model->rules;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        const unsigned char *r=model->bytes+model->rule_at+mid*RULE_SIZE;
        uint64_t value=get64(r);
        if(value<key)lo=mid+1;else hi=mid;
    }
    if(lo>=model->rules)return 0;
    const unsigned char *r=model->bytes+model->rule_at+lo*RULE_SIZE;
    if(get64(r)!=key)return 0;
    *label=r[8];return 1;
}

static int word_label(const RjpOovModel *model,const char *word,size_t length,
                      size_t at,unsigned *label)
{
    for(unsigned level=0;level<9;++level)
        if(find_label(model,context_key(word,length,at,level),label))return 1;
    return 0;
}

typedef struct { size_t count, bytes, first_vowel, primary, secondary; } OovStats;

/* Scan twice so output is never partially modified for short buffers. */
static int scan(const RjpOovModel *model,const char *word,size_t length,
                OovStats *stats,char *output)
{
    size_t count=0,used=0;size_t promote=stats->primary;
    if(promote==SIZE_MAX)promote=stats->secondary!=SIZE_MAX?stats->secondary:stats->first_vowel;
    for(size_t i=0;i<length;++i) {
        unsigned label;
        if(!word_label(model,word,length,i,&label))return 0;
        const unsigned char *pair=model->bytes+model->label_at+(size_t)label*2u;
        for(unsigned j=0;j<2&&pair[j];++j) {
            const char *p=(const char *)model->bytes+model->phone_at+(size_t)(pair[j]-1)*4u;
            size_t n=strlen(p);char last=p[n-1];
            if(!output) {
                if(last>='0'&&last<='2') {
                    if(stats->first_vowel==SIZE_MAX)stats->first_vowel=count;
                    if(last=='1'&&stats->primary==SIZE_MAX)stats->primary=count;
                    if(last=='2'&&stats->secondary==SIZE_MAX)stats->secondary=count;
                }
                if(used>SIZE_MAX-n-(count?1u:0u))return 0;
                used+=n+(count?1u:0u);
            } else {
                if(count)output[used++]=' ';
                memcpy(output+used,p,n);
                if(last>='0'&&last<='2') {
                    if(count==promote)output[used+n-1]='1';
                    else if(last=='1')output[used+n-1]='2';
                }
                used+=n;
            }
            ++count;
        }
    }
    if(!output){stats->count=count;stats->bytes=used;}
    else output[used]=0;
    return count!=0;
}

int rjp_oov_predict(const RjpOovModel *model,const char *word,size_t length,
                    char *output,size_t capacity,size_t *written)
{
    if(!written)return 0;
    *written=0;
    if(!model||!model->bytes||!word||!length||length>MAX_WORD||!output)return 0;
    for(size_t i=0;i<length;++i) {
        unsigned char id=char_id((unsigned char)word[i]);
        if(!id||(id==27&&(i==0||i+1==length)))return 0;
    }
    OovStats stats={0,0,SIZE_MAX,SIZE_MAX,SIZE_MAX};
    if(!scan(model,word,length,&stats,NULL))return 0;
    *written=stats.bytes;
    if(capacity<=stats.bytes)return -1;
    return scan(model,word,length,&stats,output)?1:0;
}
