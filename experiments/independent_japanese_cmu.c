#include "independent_japanese_cmu.h"
#include <string.h>

#define HEADER_SIZE 68u
#define BLOCK_SIZE 32u
#define MAX_WORD 255u

static uint32_t u32(const unsigned char *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1]<<8) |
           ((uint32_t)p[2]<<16) | ((uint32_t)p[3]<<24);
}
static unsigned char lower(unsigned char c)
{ return c>='A'&&c<='Z'?(unsigned char)(c+('a'-'A')):c; }
static int word_char(unsigned char c)
{ return (c>='a'&&c<='z')||c=='\''; }

/* Decode one front-coded entry. The index was structurally validated at
 * initialization; the bounds checks also protect against invalid matches. */
static int entry(const RjpCmuIndex *idx,size_t at,char word[MAX_WORD+1],
                 size_t *word_len,size_t *end,RjpCmuMatch *match)
{
    if(at>idx->size||idx->size-at<3)return 0;
    unsigned prefix=idx->bytes[at++],suffix=idx->bytes[at++],n=idx->bytes[at++];
    if(prefix>*word_len||!suffix||prefix+suffix>MAX_WORD||!n||suffix>idx->size-at)return 0;
    for(unsigned i=0;i<suffix;++i)if(!word_char(idx->bytes[at+i]))return 0;
    memcpy(word+prefix,idx->bytes+at,suffix);*word_len=prefix+suffix;word[*word_len]=0;
    at+=suffix;
    if(at>UINT32_MAX)return 0;
    if(match){match->at=(uint32_t)at;match->variants=n;}
    unsigned prev=0;
    for(unsigned i=0;i<n;++i) {
        if(idx->size-at<2)return 0;
        unsigned variant=idx->bytes[at++],count=idx->bytes[at++];
        if(!variant||variant<=prev||!count||count>idx->size-at)return 0;
        prev=variant;
        for(unsigned j=0;j<count;++j)
            if(!idx->bytes[at+j]||idx->bytes[at+j]>idx->model->phones)return 0;
        at+=count;
    }
    *end=at;return 1;
}

int rjp_cmu_init(RjpCmuIndex *idx,const void *bytes,size_t size,const RjpOovModel *model)
{
    static const unsigned char digest[32]={
        0x81,0x91,0x78,0x43,0xc7,0xf4,0x4c,0xe2,0xb0,0x94,0xac,0x63,0x87,0x3c,0x2c,0x7a,
        0x4c,0xf8,0x02,0x04,0x07,0x92,0xc4,0x55,0xba,0x3c,0xa4,0x06,0x89,0x1c,0x3d,0x22};
    if(!idx)return 0;
    memset(idx,0,sizeof *idx);
    if(!bytes||size<HEADER_SIZE||size>UINT32_MAX||!model||!model->bytes||!model->phones)return 0;
    const unsigned char *p=bytes;
    if(memcmp(p,"RJPCMU01",8)||u32(p+8)!=1||u32(p+20)!=BLOCK_SIZE||
       u32(p+24)!=HEADER_SIZE||u32(p+32)!=size||memcmp(p+36,digest,32))return 0;
    uint32_t words=u32(p+12),blocks=u32(p+16),directory=u32(p+24),data=u32(p+28);
    if(!words||blocks!=words/BLOCK_SIZE+(words%BLOCK_SIZE!=0)||
       blocks>(size-HEADER_SIZE)/4||
       (uint64_t)directory+(uint64_t)blocks*4u+(uint64_t)model->phones*4u!=data||
       data>size||memcmp(p+directory+(size_t)blocks*4u,
                         model->bytes+model->phone_at,(size_t)model->phones*4u))return 0;
    RjpCmuIndex temporary={p,size,model,words,blocks,directory,data};
    size_t at=data,seen=0;char word[MAX_WORD+1],previous[MAX_WORD+1]={0};
    for(uint32_t block=0;block<blocks;++block) {
        if(u32(p+directory+block*4u)!=at-data)return 0;
        size_t length=0;
        unsigned count=(words-seen<BLOCK_SIZE)?(unsigned)(words-seen):BLOCK_SIZE;
        for(unsigned i=0;i<count;++i) {
            size_t end;
            if(at>=size||(i==0&&p[at]!=0)||!entry(&temporary,at,word,&length,&end,NULL))return 0;
            if((seen&&strcmp(previous,word)>=0)||word[0]=='\''||word[length-1]=='\'')return 0;
            memcpy(previous,word,length+1);at=end;++seen;
        }
    }
    if(seen!=words||at!=size)return 0;
    *idx=temporary;return 1;
}

static int compare(const char *query,size_t n,const char *candidate,size_t m)
{
    size_t length=n<m?n:m;
    for(size_t i=0;i<length;++i) {
        unsigned char a=lower((unsigned char)query[i]),b=(unsigned char)candidate[i];
        if(a!=b)return a<b?-1:1;
    }
    return n==m?0:(n<m?-1:1);
}

int rjp_cmu_find(const RjpCmuIndex *idx,const char *query,size_t n,RjpCmuMatch *result)
{
    if(!idx||!idx->bytes||!idx->model||!query||!result||!n||n>MAX_WORD)return 0;
    for(size_t i=0;i<n;++i)
        if(!word_char(lower((unsigned char)query[i]))||
           (query[i]=='\''&&(i==0||i+1==n)))return 0;
    uint32_t low=0,high=idx->blocks;
    while(low<high) {
        uint32_t mid=low+(high-low)/2;
        size_t at=idx->data_at+u32(idx->bytes+idx->directory_at+mid*4u),length=0,end;
        char word[MAX_WORD+1];
        if(!entry(idx,at,word,&length,&end,NULL))return 0;
        if(compare(query,n,word,length)>=0)low=mid+1;else high=mid;
    }
    if(!low)return 0;
    uint32_t block=low-1;
    size_t at=idx->data_at+u32(idx->bytes+idx->directory_at+block*4u),length=0;
    unsigned count=(idx->words-block*BLOCK_SIZE<BLOCK_SIZE)?
                   idx->words-block*BLOCK_SIZE:BLOCK_SIZE;
    char word[MAX_WORD+1];
    for(unsigned i=0;i<count;++i) {
        size_t end;RjpCmuMatch candidate;
        if(!entry(idx,at,word,&length,&end,&candidate))return 0;
        int order=compare(query,n,word,length);
        if(!order){*result=candidate;return 1;}
        if(order<0)return 0;
        at=end;
    }
    return 0;
}

int rjp_cmu_variant(const RjpCmuIndex *idx,RjpCmuMatch match,unsigned variant,
                    char *output,size_t capacity,size_t *written,unsigned *number)
{
    if(!written||!number)return 0;
    *written=0;*number=0;
    if(!idx||!idx->bytes||!idx->model||!idx->model->bytes||!output||
       !match.variants||variant>=match.variants||match.at>=idx->size)return 0;
    size_t at=match.at;
    for(unsigned i=0;i<=variant;++i) {
        if(at>idx->size||idx->size-at<2)return 0;
        unsigned id=idx->bytes[at++],count=idx->bytes[at++];
        if(!id||!count||count>idx->size-at)return 0;
        if(i==variant) {
            size_t needed=0;
            for(unsigned j=0;j<count;++j) {
                unsigned code=idx->bytes[at+j];
                if(!code||code>idx->model->phones)return 0;
                const char *phone=(const char *)idx->model->bytes+idx->model->phone_at+(code-1u)*4u;
                needed+=strlen(phone)+(j!=0);
            }
            *written=needed;*number=id;
            if(capacity<=needed)return -1;
            size_t pos=0;
            for(unsigned j=0;j<count;++j) {
                unsigned code=idx->bytes[at+j];
                const char *phone=(const char *)idx->model->bytes+idx->model->phone_at+(code-1u)*4u;
                size_t len=strlen(phone);
                if(j)output[pos++]=' ';
                memcpy(output+pos,phone,len);pos+=len;
            }
            output[pos]=0;return 1;
        }
        at+=count;
    }
    return 0;
}
