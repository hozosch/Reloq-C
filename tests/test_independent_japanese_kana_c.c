#include "independent_japanese_kana.h"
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

static void check_case_and_capacity(const RjpKanaModel *model,const char *word)
{
    char lower[256],upper[256],saved[4096],output[4096];
    size_t length=strlen(word),n=0,upper_n=0;
    assert(length<sizeof lower);
    for(size_t i=0;i<length;++i) {
        char c=word[i];assert(c>='a'&&c<='z');
        lower[i]=c;upper[i]=(char)(c-('a'-'A'));
    }
    lower[length]=upper[length]=0;
    assert(rjp_kana_predict(model,lower,length,saved,sizeof saved,&n)==1);
    assert(n==strlen(saved));
    assert(rjp_kana_predict(model,upper,length,output,sizeof output,&upper_n)==1);
    assert(n==upper_n&&!strcmp(saved,output));
    for(size_t capacity=0;capacity<=n;++capacity) {
        size_t required=0;strcpy(output,"unchanged");
        assert(rjp_kana_predict(model,word,length,output,capacity,&required)==-1);
        assert(required==n&&!strcmp(output,"unchanged"));
    }
}

int main(int argc,char **argv)
{
    assert(argc==2);size_t size=0;unsigned char *bytes=read_file(argv[1],&size);
    RjpKanaModel model;assert(bytes&&rjp_kana_init(&model,bytes,size));
    assert(model.rules==99922&&model.labels==244);
    check_case_and_capacity(&model,"windows");
    check_case_and_capacity(&model,"window");
    check_case_and_capacity(&model,"he");
    check_case_and_capacity(&model,"computer");
    check_case_and_capacity(&model,"bromiscar");
    char output[4096],word[65];size_t n=0;unsigned produced=0;
    for(unsigned trial=0;trial<10000;++trial) {
        size_t length=1u+next_random()%64u;
        for(size_t i=0;i<length;++i)word[i]=(char)('a'+next_random()%26u);
        strcpy(output,"unchanged");
        int result=rjp_kana_predict(&model,word,length,output,sizeof output,&n);
        assert(result==0||result==1);
        if(result==1){assert(n==strlen(output)&&n>0);++produced;}
        else assert(n==0&&!strcmp(output,"unchanged"));
    }
    assert(produced>9000);
    strcpy(output,"unchanged");
    assert(!rjp_kana_predict(&model,"bad-word",8,output,sizeof output,&n));
    assert(n==0&&!strcmp(output,"unchanged"));
    free(bytes);
    printf("Independent Kana model: %u/10000 nonempty, casing and bounds passed\n",produced);
    return 0;
}
