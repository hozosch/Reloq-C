#include "independent_japanese_kana_accent.h"
#include "independent_japanese_word.h"
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define MAX_NUCLEI 256u
#define MAX_ARPA 65535u
#define MAX_WORD 4096u
#define MAX_KANA_BYTES (MAX_NUCLEI*12u)
#define COST_INF 65535u

typedef struct { const char *name,*vowels; } EnglishVowel;
static const EnglishVowel english_vowels[]={
    {"AA","ao"},{"AE","a"},{"AH","auo"},{"AO","o"},{"AW","au"},{"AY","ai"},
    {"EH","e"},{"ER","aue"},{"EY","ei"},{"IH","i"},{"IY","i"},{"OW","o"},
    {"OY","oi"},{"UH","u"},{"UW","u"}
};
static const char *const english_consonants[]={"B","CH","D","DH","F","G","HH","JH","K","L",
    "M","N","NG","P","R","S","SH","T","TH","V","W","Y","Z","ZH"};
typedef struct { const char *allowed;int stress; } Nucleus;
typedef struct { char vowel;size_t mora; } KanaNucleus;

static int space(unsigned char c)
{ return c==' '||c=='\t'||c=='\n'||c=='\r'||c=='\v'||c=='\f'; }
static int same(const char *a,size_t n,const char *b)
{ return strlen(b)==n&&!memcmp(a,b,n); }

static int parse_arpa(const char *text,size_t n,Nucleus *out,size_t *count,size_t *primary)
{
    size_t i=0,used=0,primaries=0;*primary=0;
    while(i<n) {
        while(i<n&&space((unsigned char)text[i]))++i;
        if(i==n)break;
        size_t first=i;
        while(i<n&&text[i]>='A'&&text[i]<='Z')++i;
        size_t letters=i-first;int stress=-1,v=-1,c=-1;
        if(!letters||letters>2)return 0;
        if(i<n&&text[i]>='0'&&text[i]<='2')stress=text[i++]-'0';
        if(i<n&&!space((unsigned char)text[i]))return 0;
        for(size_t j=0;j<sizeof english_vowels/sizeof *english_vowels;++j)
            if(same(text+first,letters,english_vowels[j].name)){v=(int)j;break;}
        for(size_t j=0;j<sizeof english_consonants/sizeof *english_consonants;++j)
            if(same(text+first,letters,english_consonants[j])){c=(int)j;break;}
        if(v>=0) {
            if(stress<0||used>=MAX_NUCLEI)return 0;
            if(stress==1){*primary=used;++primaries;}
            out[used++]=(Nucleus){english_vowels[v].vowels,stress};
        } else if(c<0||stress>=0)return 0;
    }
    *count=used;return used&&primaries==1;
}

/* Basic, voiced and extended Katakana vowel groups. The values express
 * ordinary Kana phonology; they are not read from a legacy Japanese table. */
static char kana_vowel(unsigned cp)
{
    switch(cp) {
    case 0x30a2:case 0x30ab:case 0x30ac:case 0x30b5:case 0x30b6:
    case 0x30bf:case 0x30c0:case 0x30ca:case 0x30cf:case 0x30d0:
    case 0x30d1:case 0x30de:case 0x30e4:case 0x30e9:case 0x30ef:case 0x30f7:return 'a';
    case 0x30a4:case 0x30ad:case 0x30ae:case 0x30b7:case 0x30b8:
    case 0x30c1:case 0x30c2:case 0x30cb:case 0x30d2:case 0x30d3:
    case 0x30d4:case 0x30df:case 0x30ea:case 0x30f0:case 0x30f8:return 'i';
    case 0x30a6:case 0x30af:case 0x30b0:case 0x30b9:case 0x30ba:
    case 0x30c4:case 0x30c5:case 0x30cc:case 0x30d5:case 0x30d6:
    case 0x30d7:case 0x30e0:case 0x30e6:case 0x30eb:case 0x30f4:return 'u';
    case 0x30a8:case 0x30b1:case 0x30b2:case 0x30bb:case 0x30bc:
    case 0x30c6:case 0x30c7:case 0x30cd:case 0x30d8:case 0x30d9:
    case 0x30da:case 0x30e1:case 0x30ec:case 0x30f1:case 0x30f9:return 'e';
    case 0x30aa:case 0x30b3:case 0x30b4:case 0x30bd:case 0x30be:
    case 0x30c8:case 0x30c9:case 0x30ce:case 0x30db:case 0x30dc:
    case 0x30dd:case 0x30e2:case 0x30e8:case 0x30ed:case 0x30f2:case 0x30fa:return 'o';
    default:return 0;
    }
}
static char small_vowel(unsigned cp)
{
    switch(cp){
    case 0x30a1:case 0x30e3:case 0x30ee:case 0x30f5:return 'a';
    case 0x30a3:return 'i';
    case 0x30a5:case 0x30e5:return 'u';
    case 0x30a7:case 0x30f6:return 'e';
    case 0x30a9:case 0x30e7:return 'o';
    default:return 0;
    }
}

static int parse_kana(const char *text,size_t n,KanaNucleus *out,size_t *count)
{
    if(!n||n%3)return 0;
    size_t used=0,mora=0;int may_attach=0;unsigned previous=0;
    for(size_t i=0;i<n;i+=3) {
        const unsigned char *p=(const unsigned char *)text+i;
        if(p[0]!=0xe3||p[1]<0x82||p[1]>0x83||p[2]<0x80||p[2]>0xbf)return 0;
        unsigned cp=((unsigned)(p[0]&15u)<<12)|((unsigned)(p[1]&63u)<<6)|(p[2]&63u);
        char little=small_vowel(cp);
        if(little) {
            if(!may_attach||!used)return 0;
            out[used-1].vowel=little;may_attach=0;previous=cp;continue;
        }
        if(cp==0x30fcu||cp==0x30f3u||cp==0x30c3u) {
            if(!mora)return 0;
            if(previous==0x30c3u||
               (cp==0x30fcu&&(previous==0x30fcu||previous==0x30f3u))||
               (cp==0x30c3u&&i+3==n))return 0;
            ++mora;may_attach=0;previous=cp;continue;
        }
        char vowel=kana_vowel(cp);
        if(!vowel||used>=MAX_NUCLEI)return 0;
        ++mora;out[used++]=(KanaNucleus){vowel,mora};may_attach=1;previous=cp;
    }
    *count=used;return used!=0;
}

int rjp_kana_project_stress(const char *arpa,size_t arpa_length,
                            const char *kana,size_t kana_length,size_t *mora)
{
    if(!mora)return 0;
    *mora=0;
    if(!arpa||!arpa_length||arpa_length>MAX_ARPA||!kana||!kana_length||
       kana_length>MAX_KANA_BYTES)return 0;
    Nucleus english[MAX_NUCLEI];KanaNucleus japanese[MAX_NUCLEI];
    size_t ne=0,nj=0,primary=0;
    if(!parse_arpa(arpa,arpa_length,english,&ne,&primary)||
       !parse_kana(kana,kana_length,japanese,&nj))return 0;
    size_t width=nj+1,total=(ne+1)*width;
    uint16_t *cost=malloc(total*sizeof *cost);
    if(!cost)return 0;
    for(size_t i=ne+1;i-->0;) {
        for(size_t j=nj+1;j-->0;) {
            size_t at=i*width+j;
            if(i==ne){cost[at]=(uint16_t)((nj-j)*2);continue;}
            if(j==nj){cost[at]=(uint16_t)((ne-i)*3);continue;}
            unsigned match=cost[(i+1)*width+j+1]+(strchr(english[i].allowed,japanese[j].vowel)?0u:4u);
            unsigned gap=cost[i*width+j+1]+2u,deleted=cost[(i+1)*width+j]+3u;
            unsigned best=match<gap?match:gap;if(deleted<best)best=deleted;
            cost[at]=(uint16_t)(best<COST_INF?best:COST_INF);
        }
    }
    int result=0;
    for(size_t i=0,j=0;i<ne&&j<nj;) {
        unsigned match=cost[(i+1)*width+j+1]+(strchr(english[i].allowed,japanese[j].vowel)?0u:4u);
        unsigned gap=cost[i*width+j+1]+2u;
        if(cost[i*width+j]==match) {
            if(i==primary){*mora=japanese[j].mora;result=1;break;}
            ++i;++j;
        } else if(cost[i*width+j]==gap)++j;
        else {if(i==primary)break;++i;}
    }
    free(cost);return result;
}

static char *english_phones(const RjpCmuIndex *index,const RjpOovModel *model,
                            const char *word,size_t word_length,size_t *written,
                            int *source_result)
{
    *written=0;
    if(source_result)*source_result=RJP_WORD_NONE;
    if(!word||!word_length||word_length>MAX_WORD||word_length>(SIZE_MAX-1)/8)return NULL;
    size_t size=word_length*8+1,n=0;if(size<256)size=256;
    char *arpa=malloc(size);if(!arpa)return NULL;
    int source=0,status=rjp_english_word_arpabet(index,model,word,word_length,arpa,size,&n,&source);
    if(status==-1&&n<SIZE_MAX) {
        char *larger=realloc(arpa,n+1);
        if(!larger){free(arpa);return NULL;}
        arpa=larger;size=n+1;
        status=rjp_english_word_arpabet(index,model,word,word_length,arpa,size,&n,&source);
    }
    if(status!=1){free(arpa);return NULL;}
    if(source_result)*source_result=source;
    *written=n;return arpa;
}

int rjp_kana_word_stress(const RjpCmuIndex *index,const RjpOovModel *model,
                         const char *word,size_t word_length,
                         const char *kana,size_t kana_length,size_t *mora)
{
    if(!mora)return 0;
    *mora=0;
    if(!kana||!kana_length||kana_length>MAX_KANA_BYTES)return 0;
    size_t n=0;char *arpa=english_phones(index,model,word,word_length,&n,NULL);
    if(!arpa)return 0;
    int result=rjp_kana_project_stress(arpa,n,kana,kana_length,mora);
    free(arpa);return result;
}

static unsigned char lower_ascii(unsigned char c)
{ return c>='A'&&c<='Z'?(unsigned char)(c-'A'+'a'):c; }

/* In initial he/hea/hee spellings, independently sourced English /h i:/
 * can disambiguate a short e prediction from the long i sound. Do not join
 * a following full vowel: that may be a separate syllable. This modifies
 * only generated foreign-word candidates, never source Japanese text. The
 * caller reserves three extra bytes for a possible long-vowel mark. */
static void refine_initial_hi(const char *word,size_t word_length,
                              const char *arpa,size_t arpa_length,
                              char *kana,size_t *kana_length)
{
    size_t n=*kana_length;
    if(word_length<2||lower_ascii((unsigned char)word[0])!='h'||
       lower_ascii((unsigned char)word[1])!='e')return;
    if(word_length>2&&lower_ascii((unsigned char)word[2])!='a'&&
       lower_ascii((unsigned char)word[2])!='e')return;
    if(arpa_length<6||memcmp(arpa,"HH IY",5)||arpa[5]<'0'||arpa[5]>'2'||
       (arpa_length>6&&!space((unsigned char)arpa[6])))return;
    if(n<3||(memcmp(kana,"ヘ",3)&&memcmp(kana,"ヒ",3)))return;
    if(n>=6&&(!memcmp(kana+3,"ア",3)||!memcmp(kana+3,"イ",3)||
              !memcmp(kana+3,"ウ",3)||!memcmp(kana+3,"エ",3)||
              !memcmp(kana+3,"オ",3)))return;
    memcpy(kana,"ヒ",3);
    if(n<6||memcmp(kana+3,"ー",3)) {
        memmove(kana+6,kana+3,n-3+1);
        memcpy(kana+3,"ー",3);
        *kana_length=n+3;
    }
}

/* A final English /i:/ can be represented as a long Japanese i in a
 * generated y-final loanword. Keep a possible e+i diphthong intact. This is
 * a separately selected hypothesis, not a rule for native Japanese text. */
static void refine_final_y(const char *word,size_t word_length,const char *arpa,
                           size_t arpa_length,char *kana,size_t *kana_length)
{
    size_t n=*kana_length;
    if(!word_length||lower_ascii((unsigned char)word[word_length-1])!='y'||
       n<3||n%3)return;
    while(arpa_length&&space((unsigned char)arpa[arpa_length-1]))--arpa_length;
    if(arpa_length<3||memcmp(arpa+arpa_length-3,"IY",2)||
       arpa[arpa_length-1]<'0'||arpa[arpa_length-1]>'2'||
       (arpa_length>3&&!space((unsigned char)arpa[arpa_length-4])))return;
    const unsigned char *p=(const unsigned char *)kana+n-3;
    if(p[0]!=0xe3||p[1]<0x82||p[1]>0x83||p[2]<0x80||p[2]>0xbf)return;
    unsigned cp=((unsigned)(p[0]&15u)<<12)|((unsigned)(p[1]&63u)<<6)|(p[2]&63u);
    if(kana_vowel(cp)!='i'&&small_vowel(cp)!='i')return;
    if(cp==0x30a4u&&n>=6) {
        p-=3;
        if(p[0]!=0xe3||p[1]<0x82||p[1]>0x83||p[2]<0x80||p[2]>0xbf)return;
        unsigned previous=((unsigned)(p[0]&15u)<<12)|((unsigned)(p[1]&63u)<<6)|(p[2]&63u);
        if(kana_vowel(previous)=='e'||small_vowel(previous)=='e')return;
    }
    memcpy(kana+n,"ー",3);kana[n+3]=0;*kana_length=n+3;
}

/* A final /er/ after an English -ier spelling can give a long a-vowel in
 * the foreign Kana candidate. This separately selected hypothesis preserves
 * unrelated -ear, -eer and -ure spellings and native Japanese input. */
static void refine_final_ier(const char *word,size_t word_length,const char *arpa,
                             size_t arpa_length,char *kana,size_t *kana_length)
{
    size_t n=*kana_length;
    if(word_length<3||lower_ascii((unsigned char)word[word_length-3])!='i'||
       lower_ascii((unsigned char)word[word_length-2])!='e'||
       lower_ascii((unsigned char)word[word_length-1])!='r'||n<3||n%3)return;
    while(arpa_length&&space((unsigned char)arpa[arpa_length-1]))--arpa_length;
    if(arpa_length<3||memcmp(arpa+arpa_length-3,"ER",2)||
       arpa[arpa_length-1]<'0'||arpa[arpa_length-1]>'2'||
       (arpa_length>3&&!space((unsigned char)arpa[arpa_length-4])))return;
    const unsigned char *p=(const unsigned char *)kana+n-3;
    if(p[0]!=0xe3||p[1]<0x82||p[1]>0x83||p[2]<0x80||p[2]>0xbf)return;
    unsigned cp=((unsigned)(p[0]&15u)<<12)|((unsigned)(p[1]&63u)<<6)|(p[2]&63u);
    if(kana_vowel(cp)!='a'&&small_vowel(cp)!='a')return;
    memcpy(kana+n,"ー",3);kana[n+3]=0;*kana_length=n+3;
}

static int word_with_stress(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result,unsigned final_flags)
{
    if(!written||!result)return 0;
    *written=0;memset(result,0,sizeof *result);
    if(!output)return 0;
    /* A private buffer keeps the caller's output unchanged even if the
     * refinement increases the required size. */
    char local[512],*reading=local;size_t n=0;
    RjpKanaWord info;
    int status=rjp_independent_kana_word(kana_model,word,word_length,input_start,input_end,
                                          reading,sizeof local-6,&n,&info);
    if(status==-1&&n<SIZE_MAX-7) {
        reading=malloc(n+7);
        if(!reading)return 0;
        status=rjp_independent_kana_word(kana_model,word,word_length,input_start,input_end,
                                          reading,n+7,&n,&info);
    }
    if(status!=1){if(reading!=local)free(reading);return 0;}
    if(info.kind==RJP_KANA_READING) {
        size_t arpa_length=0;int arpa_source=RJP_WORD_NONE;
        char *arpa=english_phones(index,english_model,word,word_length,&arpa_length,&arpa_source);
        if(arpa) {
            refine_initial_hi(word,word_length,arpa,arpa_length,reading,&n);
            if(arpa_source==RJP_WORD_CMUDICT) {
                if(final_flags&1u)refine_final_y(word,word_length,arpa,arpa_length,reading,&n);
                if(final_flags&2u)refine_final_ier(word,word_length,arpa,arpa_length,reading,&n);
            }
            (void)rjp_kana_project_stress(arpa,arpa_length,reading,n,&info.stress_mora);
            free(arpa);
        }
    }
    *written=n;*result=info;
    if(capacity<=n){if(reading!=local)free(reading);return -1;}
    memcpy(output,reading,n+1);
    if(reading!=local)free(reading);
    return 1;
}

int rjp_independent_kana_word_with_stress(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result)
{ return word_with_stress(kana_model,index,english_model,word,word_length,input_start,
                          input_end,output,capacity,written,result,0); }

int rjp_independent_kana_word_with_final_y(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result)
{ return word_with_stress(kana_model,index,english_model,word,word_length,input_start,
                          input_end,output,capacity,written,result,1); }

int rjp_independent_kana_word_with_final_vowels(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result)
{ return word_with_stress(kana_model,index,english_model,word,word_length,input_start,
                          input_end,output,capacity,written,result,3); }

/* Fetch a complete temporary reading so either model can safely require a
 * larger buffer without changing the caller's output on failure. */
static char *consensus_reading(const RjpKanaModel *model,const RjpCmuIndex *index,
    const RjpOovModel *english_model,const char *word,size_t word_length,
    size_t input_start,size_t input_end,size_t *length,RjpKanaWord *info)
{
    char dummy=0;size_t need=0;
    int status=rjp_independent_kana_word_with_final_vowels(model,index,english_model,
        word,word_length,input_start,input_end,&dummy,0,&need,info);
    if(status!=-1||need==SIZE_MAX)return NULL;
    char *reading=malloc(need+1u);
    if(!reading)return NULL;
    status=rjp_independent_kana_word_with_final_vowels(model,index,english_model,
        word,word_length,input_start,input_end,reading,need+1u,length,info);
    if(status!=1||*length!=need){free(reading);return NULL;}
    return reading;
}

static int confirmed_final_stop(const char *first,size_t first_length,
                                const char *second,size_t second_length)
{
    if(first_length<6u||first_length>SIZE_MAX-3u||second_length!=first_length+3u)return 0;
    const char *last=first+first_length-3u,*previous=last-3;
    if(memcmp(last,"ク",3)&&memcmp(last,"プ",3)&&memcmp(last,"ト",3))return 0;
    if(!memcmp(previous,"ッ",3)||!memcmp(previous,"ー",3)||!memcmp(previous,"ア",3)||
       !memcmp(previous,"イ",3)||!memcmp(previous,"ウ",3)||!memcmp(previous,"エ",3)||
       !memcmp(previous,"オ",3))return 0;
    return !memcmp(first,second,first_length-3u)&&
           !memcmp(second+first_length-3u,"ッ",3)&&
           !memcmp(second+first_length,last,3);
}

int rjp_independent_kana_word_with_stop_consensus(const RjpKanaModel *primary,
    const RjpKanaModel *secondary,const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *word,size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result)
{
    if(!written||!result)return 0;
    *written=0;memset(result,0,sizeof *result);
    if(!output)return 0;
    size_t primary_length=0,secondary_length=0;RjpKanaWord first_info,second_info;
    char *first=consensus_reading(primary,index,english_model,word,word_length,
                                  input_start,input_end,&primary_length,&first_info);
    if(!first)return 0;
    char *second=NULL;
    if(secondary&&first_info.kind==RJP_KANA_READING&&first_info.source==RJP_KANA_SOURCE_MODEL)
        second=consensus_reading(secondary,index,english_model,word,word_length,
                                 input_start,input_end,&secondary_length,&second_info);
    const char *chosen=first;size_t length=primary_length;RjpKanaWord info=first_info;
    if(second&&second_info.kind==RJP_KANA_READING&&second_info.source==RJP_KANA_SOURCE_MODEL&&
       confirmed_final_stop(first,primary_length,second,secondary_length)) {
        chosen=second;length=secondary_length;info=second_info;
    }
    *written=length;*result=info;
    int status=-1;
    if(capacity>length){memcpy(output,chosen,length+1u);status=1;}
    free(first);free(second);return status;
}
