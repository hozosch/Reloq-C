#include "independent_japanese_word.h"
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
static uint32_t rng=81161210u;
static uint32_t next_random(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}

static void check_word(const RjpCmuIndex *index,const RjpOovModel *model,
                       const char *word,int expected_source,int expected_kind)
{
    char output[4096],before[4096];size_t n=0;int source=0,kind=0;
    int status=rjp_independent_latin_word(index,model,word,strlen(word),0,
                                           output,sizeof output,&n,&source,&kind);
    assert(status==1&&n==strlen(output)&&source==expected_source&&kind==expected_kind);
    assert((kind==RJP_WORD_PHONETIC&&output[0]=='`'&&output[1]=='['&&output[n-1]==']')||
           (kind==RJP_WORD_KANA&&n>0));
    strcpy(before,"unchanged");
    for(size_t capacity=0;capacity<=n;++capacity) {
        strcpy(output,before);size_t required=0;source=kind=0;
        status=rjp_independent_latin_word(index,model,word,strlen(word),0,
                                           output,capacity,&required,&source,&kind);
        assert(status==-1&&required==n&&!strcmp(output,before));
        assert(source==expected_source&&kind==expected_kind);
    }
}

int main(int argc,char **argv)
{
    assert(argc==3);size_t index_size=0,model_size=0;
    unsigned char *index_bytes=read_file(argv[1],&index_size),*model_bytes=read_file(argv[2],&model_size);
    RjpCmuIndex index;RjpOovModel model;
    assert(index_bytes&&model_bytes&&rjp_oov_init(&model,model_bytes,model_size));
    assert(rjp_cmu_init(&index,index_bytes,index_size,&model));
    check_word(&index,&model,"windows",RJP_WORD_CANONICAL,RJP_WORD_PHONETIC);
    check_word(&index,&model,"WINDOWS",RJP_WORD_CANONICAL,RJP_WORD_PHONETIC);
    check_word(&index,&model,"potato",RJP_WORD_CMUDICT,RJP_WORD_PHONETIC);
    check_word(&index,&model,"bromiscar",RJP_WORD_MODEL,RJP_WORD_PHONETIC);
    check_word(NULL,&model,"e",RJP_WORD_ROMAJI,RJP_WORD_KANA);
    {
        char output[4096];size_t n;int source;
        assert(rjp_english_word_arpabet(&index,&model,"potato",6,output,sizeof output,&n,&source)==1);
        assert(source==RJP_WORD_CMUDICT&&!strcmp(output,"P AH0 T EY1 T OW2"));
        assert(rjp_english_word_arpabet(&index,&model,"bromiscar",9,output,sizeof output,&n,&source)==1);
        assert(source==RJP_WORD_MODEL&&n);
        strcpy(output,"unchanged");
        assert(!rjp_english_word_arpabet(&index,&model,"a-b",3,output,sizeof output,&n,&source));
        assert(!strcmp(output,"unchanged")&&!n&&source==RJP_WORD_NONE);
    }
    static const char *const vowel[]={"AA1","AE1","AH1","AO1","AW1","AY1","EH1","ER1",
                                     "EY1","IH1","IY1","OW1","OY1","UH1","UW1"};
    static const char *const consonant[]={"B","CH","D","DH","F","G","HH","JH","K","L",
        "M","N","NG","P","R","S","SH","T","TH","V","W","Y","Z","ZH"};
    char arpa[64],output[8192];size_t n;
    for(size_t i=0;i<sizeof consonant/sizeof *consonant;++i) {
        for(size_t j=0;j<sizeof vowel/sizeof *vowel;++j) {
            int len=snprintf(arpa,sizeof arpa,"%s %s",consonant[i],vowel[j]);
            assert(len>0&&(size_t)len<sizeof arpa);
            for(unsigned flags=0;flags<128;++flags) {
                if((flags&RJP_GENERAL_FIRST_ACCENT)&&(flags&RJP_GENERAL_ANTEPENULTIMATE_ACCENT))continue;
                assert(rjp_arpabet_to_japanese("test",4,arpa,(size_t)len,flags,output,sizeof output,&n)==1);
                assert(n==strlen(output)&&n>4&&output[0]=='`'&&output[n-1]==']');
            }
        }
        int len=snprintf(arpa,sizeof arpa,"AA1 %s",consonant[i]);
        assert(len>0&&(size_t)len<sizeof arpa);
        assert(rjp_arpabet_to_japanese("test",4,arpa,(size_t)len,0,output,sizeof output,&n)==1);
        len=snprintf(arpa,sizeof arpa,"%s Y UW1",consonant[i]);
        assert(len>0&&(size_t)len<sizeof arpa);
        assert(rjp_arpabet_to_japanese("test",4,arpa,(size_t)len,0,output,sizeof output,&n)==1);
    }
    {
        static const struct { const char *word,*arpa,*expected; } cases[]={
            {"computer","K AH0 M P Y UW1 T ER0","`[.0koN.1pyU.0tA]"},
            {"apple","AE1 P AH0 L","`[.1a.0pu.0ru]"},
            {"action","AE1 K SH AH0 N","`[.1a.0ku.0SoN]"},
            {"can","K AE1 N","`[.1kyaN]"},
            {"king","K IH1 NG","`[.1kiN.0gu]"},
            {"cats","K AE1 T S","`[.1kya.0'ts'u]"}
        };
        for(size_t i=0;i<sizeof cases/sizeof *cases;++i) {
            assert(rjp_arpabet_to_japanese(cases[i].word,strlen(cases[i].word),cases[i].arpa,
                strlen(cases[i].arpa),RJP_GENERAL_SCHWA_FROM_SPELLING|
                RJP_GENERAL_COMPACT_VOWELS|RJP_GENERAL_ORTHOGRAPHIC_RULES,
                output,sizeof output,&n)==1);
            assert(!strcmp(output,cases[i].expected));
        }
    }
    {
        static const struct { const char *word,*arpa,*expected; } cases[]={
            {"car","K AA1 R","`[.1kA]"},
            {"corn","K AO1 R N","`[.1kON]"},
            {"carat","K AE1 R AH0 T","`[.1ka.0ra.0to]"}
        };
        for(size_t i=0;i<sizeof cases/sizeof *cases;++i) {
            assert(rjp_arpabet_to_japanese(cases[i].word,strlen(cases[i].word),cases[i].arpa,
                strlen(cases[i].arpa),RJP_GENERAL_POSTVOCALIC_R,output,sizeof output,&n)==1);
            assert(!strcmp(output,cases[i].expected));
        }
    }
    for(unsigned trial=0;trial<10000;++trial) {
        char word[65];size_t len=1u+next_random()%64u;int source,kind;
        for(size_t i=0;i<len;++i)word[i]=(char)('a'+next_random()%26u);
        int status=rjp_independent_latin_word(&index,&model,word,len,0,
                                               output,sizeof output,&n,&source,&kind);
        assert(status==1&&n==strlen(output)&&n<sizeof output);
        assert(source>=RJP_WORD_CMUDICT&&source<=RJP_WORD_ROMAJI);
        assert(kind==RJP_WORD_PHONETIC||kind==RJP_WORD_KANA);
    }
    {
        char word[4097];memset(word,'a',sizeof word);int source,kind;
        strcpy(output,"unchanged");
        assert(rjp_independent_latin_word(&index,&model,word,sizeof word,0,
                                          output,12,&n,&source,&kind)==-1);
        assert(n>12&&!strcmp(output,"unchanged")&&source==RJP_WORD_ROMAJI&&kind==RJP_WORD_KANA);
    }
    free(index_bytes);free(model_bytes);
    puts("General Latin word candidate: 39 ARPAbet phones, 10000 words, casing and bounds passed");
    return 0;
}
