#include "independent_japanese_kana_word.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned char *read_file(const char *path,size_t *size)
{
    FILE *f=fopen(path,"rb");long n;unsigned char *data;
    if(!f)return NULL;
    if(fseek(f,0,SEEK_END)||(n=ftell(f))<=0||fseek(f,0,SEEK_SET)){fclose(f);return NULL;}
    data=malloc((size_t)n);
    if(!data||fread(data,1,(size_t)n,f)!=(size_t)n){free(data);fclose(f);return NULL;}
    fclose(f);*size=(size_t)n;return data;
}
static uint32_t rng=81161212u;
static uint32_t next_random(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}

static void check_word(const RjpKanaModel *model,const char *word,int kind,int origin)
{
    char output[4096],saved[4096];size_t length=strlen(word),n=0;RjpKanaWord result;
    int status=rjp_independent_kana_word(model,word,length,42,42+length+5,
                                          saved,sizeof saved,&n,&result);
    assert(status==1&&n==strlen(saved)&&result.kind==kind&&result.source==origin);
    assert(result.input_start==42&&result.input_end==42+length+5);
    for(size_t capacity=0;capacity<=n;++capacity) {
        strcpy(output,"unchanged");size_t required=0;memset(&result,0,sizeof result);
        status=rjp_independent_kana_word(model,word,length,42,42+length+5,
                                          output,capacity,&required,&result);
        assert(status==-1&&required==n&&!strcmp(output,"unchanged"));
        assert(result.input_start==42&&result.input_end==42+length+5);
        assert(result.kind==kind&&result.source==origin);
    }
}

int main(int argc,char **argv)
{
    assert(argc==2);size_t size=0;unsigned char *bytes=read_file(argv[1],&size);
    RjpKanaModel model;assert(bytes&&rjp_kana_init(&model,bytes,size));
    check_word(&model,"windows",RJP_KANA_PHONETIC,RJP_KANA_SOURCE_CANONICAL);
    check_word(&model,"WINDOWS",RJP_KANA_PHONETIC,RJP_KANA_SOURCE_CANONICAL);
    check_word(&model,"window",RJP_KANA_PHONETIC,RJP_KANA_SOURCE_CANONICAL);
    check_word(&model,"computer",RJP_KANA_READING,RJP_KANA_SOURCE_MODEL);
    check_word(&model,"czfmb",RJP_KANA_READING,RJP_KANA_SOURCE_ROMAJI);
    check_word(NULL,"computer",RJP_KANA_READING,RJP_KANA_SOURCE_ROMAJI);
    {
        char a[4096],b[4096];size_t an,bn;RjpKanaWord info;
        assert(rjp_independent_kana_word(&model,"windows",7,0,7,a,sizeof a,&an,&info)==1);
        assert(rjp_independent_kana_word(&model,"Windows",7,0,7,b,sizeof b,&bn,&info)==1);
        assert(an==bn&&!strcmp(a,b));
        strcpy(a,"unchanged");
        assert(!rjp_independent_kana_word(&model,"abc-xyz",7,0,7,a,sizeof a,&an,&info));
        assert(!strcmp(a,"unchanged")&&an==0&&info.source==RJP_KANA_SOURCE_NONE);
        assert(!rjp_independent_kana_word(&model,"abc",3,10,10,a,sizeof a,&an,&info));
    }
    {
        /* The caller retains the original Japanese text and byte range;
         * a generated foreign reading does not overwrite the particles. */
        static const char sentence[]="\xe6\x97\xa5\xe6\x9c\xac" "Windows" "\xe3\x81\xae";
        char original[sizeof sentence],reading[512];size_t n;RjpKanaWord info;
        memcpy(original,sentence,sizeof sentence);
        assert(rjp_independent_kana_word(&model,sentence+6,7,6,13,
                                          reading,sizeof reading,&n,&info)==1);
        assert(!memcmp(sentence,original,sizeof sentence));
        assert(info.input_start==6&&info.input_end==13&&info.source==RJP_KANA_SOURCE_CANONICAL);
    }
    char output[4096],word[65];size_t n=0;unsigned produced=0,model_count=0,roman_count=0;
    unsigned exhaustive=0;
    for(size_t length=1;length<=3;++length) {
        unsigned combinations=1;
        for(size_t i=0;i<length;++i)combinations*=26u;
        for(unsigned number=0;number<combinations;++number) {
            unsigned x=number;RjpKanaWord info;
            for(size_t i=0;i<length;++i){word[i]=(char)('a'+x%26u);x/=26u;}
            word[length]=0;
            assert(rjp_independent_kana_word(&model,word,length,0,length,
                                              output,sizeof output,&n,&info)==1);
            assert(n==strlen(output)&&n>0&&info.input_start==0&&info.input_end==length);
            ++exhaustive;
        }
    }
    assert(exhaustive==18278);
    for(unsigned trial=0;trial<10000;++trial) {
        size_t length=1u+next_random()%64u;RjpKanaWord info;
        for(size_t i=0;i<length;++i)word[i]=(char)('a'+next_random()%26u);
        strcpy(output,"unchanged");
        int result=rjp_independent_kana_word(&model,word,length,5,5+length,
                                               output,sizeof output,&n,&info);
        assert(result==0||result==1);
        if(result==1) {
            assert(n==strlen(output)&&n>0&&info.input_start==5&&info.input_end==5+length);
            ++produced;model_count+=info.source==RJP_KANA_SOURCE_MODEL;
            roman_count+=info.source==RJP_KANA_SOURCE_ROMAJI;
        } else assert(n==0&&!strcmp(output,"unchanged"));
    }
    assert(produced==10000&&model_count>0&&roman_count>0);
    free(bytes);
    printf("Word-scoped Kana candidate: %u short spellings and %u/10000 random nonempty "
           "(%u model, %u romaji); boundaries passed\n",exhaustive,produced,model_count,roman_count);
    return 0;
}
