#include "independent_japanese_english_kana.h"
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
static uint32_t rng=18126214u;
static uint32_t next_random(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}

static void check_annotation(const char *phones,const char *expected,size_t expected_stress)
{
    char output[1024];size_t n=0,stress=0;
    assert(rjp_english_phone_annotation_to_kana(phones,strlen(phones),output,sizeof output,&n,&stress)==1);
    assert(!strcmp(output,expected)&&n==strlen(expected)&&stress==expected_stress);
    for(size_t capacity=0;capacity<=n;++capacity) {
        strcpy(output,"unchanged");size_t required=0;stress=0;
        assert(rjp_english_phone_annotation_to_kana(phones,strlen(phones),output,capacity,&required,&stress)==-1);
        assert(required==n&&stress==expected_stress&&!strcmp(output,"unchanged"));
    }
}

static void check_word(const RjpKanaModel *kana,const RjpCmuIndex *index,const RjpOovModel *model,
                       const char *word,const char *expected,int source,int kind,size_t stress)
{
    char output[1024];size_t n=0;RjpKanaWord result;size_t len=strlen(word);
    assert(rjp_independent_english_kana_word(kana,index,model,word,len,7,9,output,sizeof output,&n,&result)==1);
    assert(!strcmp(output,expected)&&n==strlen(expected));
    assert(result.input_start==7&&result.input_end==9&&result.source==source&&result.kind==kind&&result.stress_mora==stress);
    for(size_t capacity=0;capacity<=n;++capacity) {
        strcpy(output,"unchanged");size_t required=0;
        assert(rjp_independent_english_kana_word(kana,index,model,word,len,7,9,output,capacity,&required,&result)==-1);
        assert(required==n&&!strcmp(output,"unchanged")&&result.input_start==7&&result.input_end==9);
    }
}

int main(int argc,char **argv)
{
    assert(argc==4);size_t ks=0,is=0,ms=0;
    unsigned char *kb=read_file(argv[1],&ks),*ib=read_file(argv[2],&is),*mb=read_file(argv[3],&ms);
    RjpKanaModel kana;RjpCmuIndex index;RjpOovModel model;
    assert(kb&&ib&&mb&&rjp_kana_init(&kana,kb,ks)&&rjp_oov_init(&model,mb,ms));
    assert(rjp_cmu_init(&index,ib,is,&model));
    check_annotation("`[.0koN.1pyU.0tA]","コンピューター",3);
    check_annotation("`[.1hI]","ヒー",1);
    check_annotation("`[.0u.1iN.0dO.0zu]","ウインドーズ",2);
    check_annotation("`[.0'tS'a.1'dZ'e.0'ts'u]","チャジェツ",2);
    static const char *const invalid[]={"", "`[]", "`[.0a]", "`[.1a.1i]", "`[.1xx]",
        "`[.1a", "[.1a]", "`[.2a]", "`[.1]", "`[.1a]x", "`[.1a..0i]", "`[.1N]"};
    for(size_t i=0;i<sizeof invalid/sizeof *invalid;++i) {
        char output[64]="unchanged";size_t n=99,stress=99;
        assert(!rjp_english_phone_annotation_to_kana(invalid[i],strlen(invalid[i]),output,sizeof output,&n,&stress));
        assert(!strcmp(output,"unchanged")&&!n&&!stress);
    }
    check_word(&kana,&index,&model,"computer","コンピューター",RJP_KANA_SOURCE_ENGLISH_CMU,RJP_KANA_READING,3);
    check_word(&kana,&index,&model,"abiding","アバイディング",RJP_KANA_SOURCE_ENGLISH_CMU,RJP_KANA_READING,2);
    check_word(&kana,&index,&model,"he","ヒー",RJP_KANA_SOURCE_ENGLISH_CMU,RJP_KANA_READING,1);
    check_word(&kana,&index,&model,"HE","ヒー",RJP_KANA_SOURCE_ENGLISH_CMU,RJP_KANA_READING,1);
    check_word(&kana,&index,&model,"windows","`[.0u.1iN.0dO.0zu]",RJP_KANA_SOURCE_CANONICAL,RJP_KANA_PHONETIC,0);
    check_word(&kana,&index,&model,"Windows","`[.0u.1iN.0dO.0zu]",RJP_KANA_SOURCE_CANONICAL,RJP_KANA_PHONETIC,0);
    check_word(&kana,&index,&model,"window","`[.0u.1iN.0dO]",RJP_KANA_SOURCE_CANONICAL,RJP_KANA_PHONETIC,0);
    {
        /* Missing English data must fall back to a source-based Kana word;
         * malformed input must leave the caller's buffer unchanged. */
        char output[128];size_t n=0;RjpKanaWord info;
        assert(rjp_independent_english_kana_word(&kana,NULL,NULL,"he",2,4,6,
            output,sizeof output,&n,&info)==1&&n&&info.kind==RJP_KANA_READING);
        assert(info.source==RJP_KANA_SOURCE_MODEL||info.source==RJP_KANA_SOURCE_ROMAJI);
        strcpy(output,"unchanged");
        assert(!rjp_independent_english_kana_word(&kana,&index,&model,"he-yo",5,4,9,
            output,sizeof output,&n,&info)&&!strcmp(output,"unchanged")&&!n);
        assert(!rjp_independent_english_kana_word(&kana,&index,&model,"he",2,9,4,
            output,sizeof output,&n,&info)&&!strcmp(output,"unchanged")&&!n);
    }
    static const char *const vowels[]={"AA1","AE1","AH1","AO1","AW1","AY1","EH1","ER1",
        "EY1","IH1","IY1","OW1","OY1","UH1","UW1"};
    static const char *const consonants[]={"B","CH","D","DH","F","G","HH","JH","K","L",
        "M","N","NG","P","R","S","SH","T","TH","V","W","Y","Z","ZH"};
    unsigned flags=RJP_GENERAL_SCHWA_FROM_SPELLING|RJP_GENERAL_COMPACT_VOWELS|
                   RJP_GENERAL_ORTHOGRAPHIC_RULES|RJP_GENERAL_POSTVOCALIC_R;
    for(size_t i=0;i<sizeof consonants/sizeof *consonants;++i) {
        for(size_t j=0;j<sizeof vowels/sizeof *vowels;++j) {
            char arpa[64],phones[512],output[512];size_t n=0,m=0,stress=0;
            int len=snprintf(arpa,sizeof arpa,"%s %s",consonants[i],vowels[j]);
            assert(len>0&&(size_t)len<sizeof arpa);
            assert(rjp_arpabet_to_japanese("test",4,arpa,(size_t)len,flags,phones,sizeof phones,&n)==1);
            assert(rjp_english_phone_annotation_to_kana(phones,n,output,sizeof output,&m,&stress)==1&&m&&stress);
        }
        char arpa[64],phones[512],output[512];size_t n=0,m=0,stress=0;
        int len=snprintf(arpa,sizeof arpa,"%s Y UW1",consonants[i]);
        assert(len>0&&(size_t)len<sizeof arpa);
        assert(rjp_arpabet_to_japanese("test",4,arpa,(size_t)len,flags,phones,sizeof phones,&n)==1);
        assert(rjp_english_phone_annotation_to_kana(phones,n,output,sizeof output,&m,&stress)==1&&m&&stress);
    }
    unsigned english=0,fallback=0;
    for(unsigned trial=0;trial<10000;++trial) {
        char word[65],output[4096];size_t length=1u+next_random()%64u,n=0;RjpKanaWord info;
        for(size_t i=0;i<length;++i)word[i]=(char)('a'+next_random()%26u);
        assert(rjp_independent_english_kana_word(&kana,&index,&model,word,length,5,8,
                                                  output,sizeof output,&n,&info)==1);
        assert(n&&n==strlen(output)&&info.input_start==5&&info.input_end==8);
        if(info.source==RJP_KANA_SOURCE_ENGLISH_CMU||info.source==RJP_KANA_SOURCE_ENGLISH_OOV)++english;
        else ++fallback;
    }
    {
        char word[301],output[4096];size_t n=0;RjpKanaWord info;
        memset(word,'a',sizeof word-1);word[sizeof word-1]=0;
        assert(rjp_independent_english_kana_word(&kana,&index,&model,word,300,1,301,
                                                  output,sizeof output,&n,&info)==1&&n);
    }
    {
        /* A maximum-length token must report its size without touching a
         * too-small destination, including when a fallback is required. */
        char word[4096],output[16]="unchanged";size_t n=0;RjpKanaWord info;
        memset(word,'a',sizeof word);
        assert(rjp_independent_english_kana_word(&kana,&index,&model,word,sizeof word,3,4099,
                                                  output,0,&n,&info)==-1);
        assert(n&&!strcmp(output,"unchanged")&&info.input_start==3&&info.input_end==4099);
    }
    free(kb);free(ib);free(mb);
    printf("English-phone Kana candidate: full phone inventory, 10000 words (%u English, %u fallback), casing and bounds passed\n",english,fallback);
    return 0;
}
