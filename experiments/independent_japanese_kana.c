/* Portable reader for the independently sourced kana-context experiment. */
#include "independent_japanese_kana.h"
#include <string.h>

#define HEADER_SIZE 100u
#define RULE_SIZE 10u
#define MAX_WORD 4096u
#define MAX_LABEL_BYTES 48u
static const unsigned char neologd_digest[32]={
    0x47,0x1a,0xe4,0xac,0x07,0x7a,0x7d,0x5f,0x5b,0x40,0xac,0x5c,0x3d,0x09,0x7c,0xdf,
    0x5d,0x65,0x8a,0x71,0xb1,0xcc,0x04,0x2d,0xb5,0xbd,0xb1,0x76,0x79,0x0b,0xa2,0xc5
};
static const unsigned char voicevox_digest[32]={
    0x55,0x4d,0xce,0xc4,0x0d,0x62,0xaf,0xa1,0xa4,0x82,0x17,0x4c,0x62,0xba,0x50,0x3b,
    0x1c,0x9b,0x87,0x52,0x78,0xf3,0x07,0xd9,0x1a,0xfa,0x4c,0x1a,0x47,0x70,0xdb,0xeb
};
/* SHA-256 of the documented pair of pinned source digests and manifest tag.
 * It identifies the source combination; it is not a signature. */
static const unsigned char curated_digest[32]={
    0x16,0x95,0xc0,0xfa,0xcb,0xee,0x38,0x75,0xb4,0x42,0x59,0xb1,0x78,0x3d,0x39,0xc8,
    0xb1,0x5e,0x6e,0xd6,0x74,0x3c,0x03,0x77,0x64,0xb0,0xb3,0x6a,0xf3,0x47,0x14,0x9c
};
static const unsigned char romaji_digest[32]={
    0xdf,0x95,0x56,0xb2,0xba,0x0d,0xdd,0xc9,0x51,0x9c,0xf4,0xbe,0x4c,0x93,0x4c,0x53,
    0x5c,0xc0,0xc8,0xe0,0x99,0x8f,0x78,0x50,0x9a,0xb7,0x3b,0x54,0xb0,0x4b,0x7c,0xfb
};
static const unsigned char lefts[9]={4,3,3,2,2,1,1,0,0};
static const unsigned char rights[9]={4,4,3,3,2,2,1,1,0};

static uint16_t get16(const unsigned char *p)
{ return (uint16_t)((uint16_t)p[0]|((uint16_t)p[1]<<8)); }
static uint32_t get32(const unsigned char *p)
{ return (uint32_t)p[0]|((uint32_t)p[1]<<8)|((uint32_t)p[2]<<16)|((uint32_t)p[3]<<24); }
static uint64_t get64(const unsigned char *p)
{ return (uint64_t)get32(p)|((uint64_t)get32(p+4)<<32); }

/* Source labels are katakana U+30A1..U+30FA and U+30FC. Validate their
 * actual UTF-8 bytes rather than trusting a model's source-hash metadata. */
static int valid_label(const unsigned char *p,size_t n)
{
    if(n>MAX_LABEL_BYTES||n%3)return 0;
    for(size_t i=0;i<n;i+=3) {
        if(p[i]!=0xe3||p[i+1]<0x82||p[i+1]>0x83||p[i+2]<0x80||p[i+2]>0xbf)return 0;
        unsigned cp=((unsigned)(p[i]&15u)<<12)|((unsigned)(p[i+1]&63u)<<6)|(p[i+2]&63u);
        if(!((cp>=0x30a1u&&cp<=0x30fau)||cp==0x30fcu))return 0;
    }
    return 1;
}

static int init_source(RjpKanaModel *model,const void *bytes,size_t size,
                       const unsigned char *source_digest)
{
    if(!model)return 0;
    memset(model,0,sizeof *model);
    if(!bytes||size<HEADER_SIZE||size>UINT32_MAX)return 0;
    const unsigned char *p=bytes;
    if(memcmp(p,"RJPKANA1",8)||get32(p+8)!=1||
       memcmp(p+36,source_digest,32)||memcmp(p+68,romaji_digest,32))return 0;
    uint32_t nr=get32(p+12),nl=get32(p+16),ra=get32(p+20),
             la=get32(p+24),sa=get32(p+28),total=get32(p+32);
    if(!nr||nr>1000000||!nl||nl>65535||ra!=HEADER_SIZE||
       (uint64_t)ra+(uint64_t)nr*RULE_SIZE!=la||
       (uint64_t)la+((uint64_t)nl+1u)*4u!=sa||sa>total||(size_t)total!=size)return 0;
    uint64_t previous=0;
    for(uint32_t i=0;i<nr;++i) {
        const unsigned char *entry=p+ra+(size_t)i*RULE_SIZE;
        uint64_t key=get64(entry);
        if((i&&key<=previous)||(key>>60)>8||get16(entry+8)>=nl)return 0;
        previous=key;
    }
    uint32_t pool=total-sa;
    if(get32(p+la)!=0||get32(p+la+(size_t)nl*4u)!=pool)return 0;
    for(uint32_t i=0;i<nl;++i) {
        uint32_t a=get32(p+la+(size_t)i*4u),b=get32(p+la+((size_t)i+1u)*4u);
        if(a>=b||b>pool||p[sa+b-1u]!=0||!valid_label(p+sa+a,(size_t)(b-a-1u)))return 0;
    }
    model->bytes=p;model->size=size;model->rules=nr;model->labels=nl;
    model->rule_at=ra;model->label_at=la;model->string_at=sa;
    return 1;
}

int rjp_kana_init(RjpKanaModel *model,const void *bytes,size_t size)
{ return init_source(model,bytes,size,neologd_digest); }

int rjp_kana_init_voicevox(RjpKanaModel *model,const void *bytes,size_t size)
{ return init_source(model,bytes,size,voicevox_digest); }

int rjp_kana_init_curated(RjpKanaModel *model,const void *bytes,size_t size)
{ return init_source(model,bytes,size,curated_digest); }

static unsigned char char_id(unsigned char c)
{
    if(c>='A'&&c<='Z')c=(unsigned char)(c+('a'-'A'));
    return c>='a'&&c<='z'?(unsigned char)(c-'a'+1):0;
}

static uint64_t context_key(const char *word,size_t length,size_t at,unsigned level)
{
    unsigned l=lefts[level],r=rights[level];uint64_t key=level;
    for(int delta=-(int)l;delta<=(int)r;++delta) {
        unsigned char id=28;
        if((delta>=0&&(size_t)delta<length-at)||(delta<0&&(size_t)(-delta)<=at)) {
            size_t pos=delta<0?at-(size_t)(-delta):at+(size_t)delta;
            id=char_id((unsigned char)word[pos]);
        }
        key=(key<<5)|id;
    }
    return key|((uint64_t)level<<60);
}

static int find_label(const RjpKanaModel *model,uint64_t key,unsigned *label)
{
    size_t lo=0,hi=model->rules;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        const unsigned char *entry=model->bytes+model->rule_at+mid*RULE_SIZE;
        if(get64(entry)<key)lo=mid+1;else hi=mid;
    }
    if(lo>=model->rules)return 0;
    const unsigned char *entry=model->bytes+model->rule_at+lo*RULE_SIZE;
    if(get64(entry)!=key)return 0;
    *label=get16(entry+8);return 1;
}

static int word_label(const RjpKanaModel *model,const char *word,size_t length,
                      size_t at,unsigned *label)
{
    for(unsigned level=0;level<9;++level)
        if(find_label(model,context_key(word,length,at,level),label))return 1;
    return 0;
}

int rjp_kana_predict(const RjpKanaModel *model,const char *word,size_t length,
                     char *output,size_t capacity,size_t *written)
{
    if(!written)return 0;
    *written=0;
    if(!model||!model->bytes||!word||!length||length>MAX_WORD||!output)return 0;
    for(size_t i=0;i<length;++i)if(!char_id((unsigned char)word[i]))return 0;
    size_t needed=0;
    for(size_t i=0;i<length;++i) {
        unsigned label;
        if(!word_label(model,word,length,i,&label))return 0;
        uint32_t a=get32(model->bytes+model->label_at+(size_t)label*4u);
        uint32_t b=get32(model->bytes+model->label_at+((size_t)label+1u)*4u);
        size_t n=(size_t)(b-a-1u);
        if(needed>SIZE_MAX-n)return 0;
        needed+=n;
    }
    if(!needed)return 0;
    *written=needed;
    if(capacity<=needed)return -1;
    size_t pos=0;
    for(size_t i=0;i<length;++i) {
        unsigned label;
        if(!word_label(model,word,length,i,&label))return 0;
        uint32_t a=get32(model->bytes+model->label_at+(size_t)label*4u);
        uint32_t b=get32(model->bytes+model->label_at+((size_t)label+1u)*4u);
        size_t n=(size_t)(b-a-1u);
        memcpy(output+pos,model->bytes+model->string_at+a,n);pos+=n;
    }
    output[pos]=0;return 1;
}
