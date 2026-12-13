#include "independent_japanese_kana_accent.h"
#include <assert.h>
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

static void check(const RjpKanaModel *primary,const RjpKanaModel *secondary,
                  const RjpCmuIndex *index,const RjpOovModel *oov,const char *word,
                  int expect_change)
{
    char first[8192],second[8192],out[8192];size_t n=0,m=0,required=0;
    size_t length=strlen(word);RjpKanaWord original,other,result;
    assert(rjp_independent_kana_word_with_final_vowels(primary,index,oov,word,length,
        5,5+length,first,sizeof first,&n,&original)==1);
    assert(rjp_independent_kana_word_with_final_vowels(secondary,index,oov,word,length,
        5,5+length,second,sizeof second,&m,&other)==1);
    assert(rjp_independent_kana_word_with_stop_consensus(primary,secondary,index,oov,word,length,
        5,5+length,out,sizeof out,&required,&result)==1);
    assert(required==strlen(out)&&result.input_start==5&&result.input_end==5+length);
    if(expect_change) {
        assert(m==n+3u&&!memcmp(first,second,n-3u));
        assert(!memcmp(second+n-3u,"ッ",3)&&!memcmp(second+n,first+n-3u,3));
        assert(!strcmp(out,second)&&result.stress_mora==other.stress_mora);
    } else assert(!strcmp(out,first)&&result.stress_mora==original.stress_mora);
    for(size_t capacity=0;capacity<=required;++capacity) {
        if(length>64u&&capacity!=0u&&capacity!=required/2u&&capacity!=required)continue;
        size_t need=0;strcpy(out,"unchanged");memset(&result,0,sizeof result);
        assert(rjp_independent_kana_word_with_stop_consensus(primary,secondary,index,oov,word,length,
            5,5+length,out,capacity,&need,&result)==-1);
        assert(need==required&&!strcmp(out,"unchanged")&&result.input_start==5&&result.input_end==5+length);
    }
    assert(rjp_independent_kana_word_with_stop_consensus(primary,NULL,index,oov,word,length,
        5,5+length,out,sizeof out,&required,&result)==1&&!strcmp(out,first));
}

int main(int argc,char **argv)
{
    assert(argc==6);
    size_t as=0,bs=0,is=0,os=0;
    unsigned char *ab=read_file(argv[1],&as),*bb=read_file(argv[2],&bs),
                  *ib=read_file(argv[3],&is),*ob=read_file(argv[4],&os);
    RjpKanaModel primary,secondary;RjpCmuIndex index;RjpOovModel oov;
    int curated=!strcmp(argv[5],"curated");
    assert(ab&&bb&&ib&&ob);
    assert(curated?rjp_kana_init_curated(&primary,ab,as):rjp_kana_init_voicevox(&primary,ab,as));
    assert(rjp_kana_init_voicevox(&secondary,bb,bs));
    assert(rjp_oov_init(&oov,ob,os)&&rjp_cmu_init(&index,ib,is,&oov));
    check(&primary,&secondary,&index,&oov,"check",curated);
    check(&primary,&secondary,&index,&oov,"CHECK",curated);
    check(&primary,&secondary,&index,&oov,"he",0);
    check(&primary,&secondary,&index,&oov,"Windows",0);
    check(&primary,&secondary,&index,&oov,"window",0);
    check(&primary,&secondary,&index,&oov,"bromiscar",0);
    {
        char text[301];memset(text,'a',sizeof text-1);text[sizeof text-1]=0;
        check(&primary,&secondary,&index,&oov,text,0);
    }
    free(ab);free(bb);free(ib);free(ob);
    puts("Two-model stop consensus: bounds, protected cases and fallback passed");
    return 0;
}
