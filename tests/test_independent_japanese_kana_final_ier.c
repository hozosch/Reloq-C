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

static void check(const RjpKanaModel *kana,const RjpCmuIndex *index,const RjpOovModel *oov,
                  const char *text,int changes)
{
    char old[8192],now[8192],saved[8192];size_t n=0,m=0,length=strlen(text);RjpKanaWord a,b;
    assert(rjp_independent_kana_word_with_final_y(kana,index,oov,text,length,5,5+length,
                                                  old,sizeof old,&n,&a)==1);
    assert(rjp_independent_kana_word_with_final_vowels(kana,index,oov,text,length,5,5+length,
                                                       saved,sizeof saved,&m,&b)==1);
    assert(a.input_start==b.input_start&&a.input_end==b.input_end&&a.kind==b.kind&&
           a.source==b.source&&a.stress_mora==b.stress_mora);
    assert(n==strlen(old)&&m==strlen(saved));
    if(changes) {
        assert(m==n+3&&!memcmp(saved,old,n)&&!memcmp(saved+n,"\xe3\x83\xbc",4));
    } else assert(m==n&&!strcmp(old,saved));
    for(size_t capacity=0;capacity<=m;++capacity) {
        size_t required=0;strcpy(now,"unchanged");memset(&b,0,sizeof b);
        assert(rjp_independent_kana_word_with_final_vowels(kana,index,oov,text,length,5,5+length,
                                                           now,capacity,&required,&b)==-1);
        assert(required==m&&!strcmp(now,"unchanged")&&b.input_start==5&&b.input_end==5+length);
    }
}

int main(int argc,char **argv)
{
    assert(argc==4);
    size_t ks=0,is=0,os=0;
    unsigned char *kb=read_file(argv[1],&ks),*ib=read_file(argv[2],&is),*ob=read_file(argv[3],&os);
    RjpKanaModel kana;RjpCmuIndex index;RjpOovModel oov;
    assert(kb&&ib&&ob&&rjp_kana_init_voicevox(&kana,kb,ks));
    assert(rjp_oov_init(&oov,ob,os)&&rjp_cmu_init(&index,ib,is,&oov));
    check(&kana,&index,&oov,"barrier",1);
    check(&kana,&index,&oov,"BARRIER",1);
    check(&kana,&index,&oov,"carrier",1);
    check(&kana,&index,&oov,"creamier",1);
    check(&kana,&index,&oov,"freer",0);  /* -eer is not the selected class */
    check(&kana,&index,&oov,"figure",0); /* -ure is not the selected class */
    check(&kana,&index,&oov,"nonexistier",0); /* unknown English phone source */
    check(&kana,&index,&oov,"ability",0); /* prior final-y rule remains intact */
    check(&kana,&index,&oov,"he",0);
    check(&kana,&index,&oov,"Windows",0);
    check(&kana,&index,&oov,"window",0);
    {
        char text[301];memset(text,'a',sizeof text-4);memcpy(text+sizeof text-4,"ier",4);
        check(&kana,&index,&oov,text,0);
    }
    free(kb);free(ib);free(ob);
    puts("Final-ier length candidate: source, casing, fallback, canonicals and bounds passed");
    return 0;
}
