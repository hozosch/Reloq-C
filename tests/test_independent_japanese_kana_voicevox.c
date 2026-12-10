#include "independent_japanese_kana_accent.h"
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
static uint32_t rng=8121217u;
static uint32_t next_random(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}

int main(int argc,char **argv)
{
    assert(argc==4);
    size_t ks=0,is=0,os=0;
    unsigned char *kb=read_file(argv[1],&ks),*ib=read_file(argv[2],&is),*ob=read_file(argv[3],&os);
    RjpKanaModel kana,wrong;RjpCmuIndex index;RjpOovModel oov;
    assert(kb&&ib&&ob&&rjp_kana_init_voicevox(&kana,kb,ks));
    assert(!rjp_kana_init(&wrong,kb,ks));
    assert(kana.rules==472654&&kana.labels==265);
    assert(rjp_oov_init(&oov,ob,os)&&rjp_cmu_init(&index,ib,is,&oov));
    char a[4096],b[4096];size_t an=0,bn=0;RjpKanaWord word;
    assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,"he",2,3,5,a,sizeof a,&an,&word)==1);
    assert(!strcmp(a,"\xe3\x83\x92\xe3\x83\xbc")&&word.stress_mora==1);
    assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,"HE",2,3,5,b,sizeof b,&bn,&word)==1);
    assert(an==bn&&!strcmp(a,b));
    assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,"windows",7,2,9,a,sizeof a,&an,&word)==1);
    assert(word.source==RJP_KANA_SOURCE_CANONICAL&&word.input_start==2&&word.input_end==9);
    assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,"Windows",7,2,9,b,sizeof b,&bn,&word)==1);
    assert(an==bn&&!strcmp(a,b));
    assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,"window",6,2,8,a,sizeof a,&an,&word)==1);
    assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,"Window",6,2,8,b,sizeof b,&bn,&word)==1);
    assert(an==bn&&!strcmp(a,b));
    {
        /* Model output is a separate word reading. Surrounding Japanese input
         * and the original byte offsets remain the caller's responsibility. */
        static const char sentence[]="\xe6\x97\xa5\xe6\x9c\xac" "computer" "\xe3\x81\xae\xe3\x82\x92";
        char saved[sizeof sentence];memcpy(saved,sentence,sizeof sentence);
        assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,sentence+6,8,6,14,a,sizeof a,&an,&word)==1);
        assert(word.input_start==6&&word.input_end==14&&!memcmp(sentence,saved,sizeof sentence));
        for(size_t capacity=0;capacity<=an;++capacity) {
            strcpy(b,"unchanged");size_t needed=0;
            assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,sentence+6,8,6,14,b,capacity,&needed,&word)==-1);
            assert(needed==an&&!strcmp(b,"unchanged"));
        }
    }
    for(unsigned i=0;i<10000;++i) {
        char text[65];size_t length=1u+next_random()%64u;
        for(size_t j=0;j<length;++j)text[j]=(char)('a'+next_random()%26u);
        assert(rjp_independent_kana_word_with_stress(&kana,&index,&oov,text,length,5,5+length,a,sizeof a,&an,&word)==1);
        assert(an==strlen(a)&&an>0&&word.input_start==5&&word.input_end==5+length);
    }
    free(kb);free(ib);free(ob);
    puts("VOICEVOX-source Kana word candidate: 10000 spellings, word boundaries and casing passed");
    return 0;
}
