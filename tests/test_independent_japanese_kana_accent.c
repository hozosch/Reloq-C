#include "independent_japanese_kana_accent.h"
#include "independent_japanese_kana_token.h"
#include "independent_japanese_kana_pattern_accent.h"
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
static void check(const char *arpa,const char *kana,size_t expected)
{
    size_t result=0;
    assert(rjp_kana_project_stress(arpa,strlen(arpa),kana,strlen(kana),&result)==1);
    assert(result==expected);
}
int main(int argc,char **argv)
{
    assert(argc==4);size_t index_size=0,model_size=0,kana_size=0;
    unsigned char *index_bytes=read_file(argv[1],&index_size),*model_bytes=read_file(argv[2],&model_size);
    unsigned char *kana_bytes=read_file(argv[3],&kana_size);
    RjpCmuIndex index;RjpOovModel model;RjpKanaModel kana_model;
    assert(index_bytes&&model_bytes&&kana_bytes&&rjp_oov_init(&model,model_bytes,model_size));
    assert(rjp_cmu_init(&index,index_bytes,index_size,&model));
    assert(rjp_kana_init(&kana_model,kana_bytes,kana_size));
    check("K AH0 M P Y UW1 T ER0","コンピューター",3);
    check("W IH1 N D OW0 Z","ウインドーズ",2);
    check("HH IY1","ヒー",1);
    check("AE1 P AH0 L","アップル",1);
    check("P AH0 T EY1 T OW2","ポテト",2);
    {
        RjpKanaAccentHint hint;
        assert(rjp_kana_source_accent("アメリカ",strlen("アメリカ"),&hint)==1);
        assert(hint.stress_mora==2&&hint.observations==21&&hint.votes==19&&hint.level==4);
        assert(rjp_kana_source_accent("ヒー",strlen("ヒー"),&hint)==1);
        assert(hint.stress_mora==1&&hint.observations==87&&hint.votes==87&&hint.level==6);
        assert(!rjp_kana_source_accent("コンピューター",strlen("コンピューター"),&hint));
        assert(!hint.stress_mora&&!hint.observations&&!hint.votes);
        assert(!rjp_kana_source_accent("アッ",strlen("アッ"),&hint));
        assert(!rjp_kana_source_accent("ャア",strlen("ャア"),&hint));
        assert(!rjp_kana_source_accent("he",2,&hint));
        assert(!rjp_kana_source_accent(NULL,3,&hint));
        assert(!rjp_kana_source_accent("ア",3,NULL));
        char long_reading[3*256];
        for(size_t i=0;i<256;++i)memcpy(long_reading+3*i,"ア",3);
        (void)rjp_kana_source_accent(long_reading,3*255,&hint);
        assert(!rjp_kana_source_accent(long_reading,sizeof long_reading,&hint));
    }
    {
        size_t mora=0;
        assert(rjp_kana_word_stress(&index,&model,"computer",8,"コンピューター",
                                    strlen("コンピューター"),&mora)==1&&mora==3);
        assert(rjp_kana_word_stress(&index,&model,"potato",6,"ポテト",
                                    strlen("ポテト"),&mora)==1&&mora==2);
    }
    {
        char output[512];size_t n=0;RjpKanaWord info;
        assert(rjp_independent_kana_word_with_stress(&kana_model,&index,&model,"computer",8,
            12,20,output,sizeof output,&n,&info)==1);
        assert(info.input_start==12&&info.input_end==20&&info.kind==RJP_KANA_READING);
        assert(!strcmp(output,"コンピューター")&&info.stress_mora==3);
        assert(rjp_independent_kana_word_with_stress(&kana_model,&index,&model,"Windows",7,
            12,19,output,sizeof output,&n,&info)==1);
        assert(info.kind==RJP_KANA_PHONETIC&&info.source==RJP_KANA_SOURCE_CANONICAL);
        assert(info.stress_mora==0);
    }
    {
        /* Test an English pronunciation class, including boundaries that
         * should not be modified, rather than a single spelling lookup. */
        static const struct { const char *word,*kana; } cases[]={
            {"he","ヒー"},{"HE","ヒー"},{"heal","ヒール"},{"heel","ヒール"},
            {"heath","ヒーザ"},{"heather","ヘザー"},{"health","ヘルス"},
            {"heer","ヒア"},{"hebrew","ヘブレー"},{"hero","ヒーロー"}
        };
        for(size_t i=0;i<sizeof cases/sizeof *cases;++i) {
            char output[128];size_t n=0;RjpKanaWord info;
            const char *word=cases[i].word;size_t len=strlen(word);
            assert(rjp_independent_kana_word_with_stress(&kana_model,&index,&model,word,len,
                17,17+len,output,sizeof output,&n,&info)==1);
            assert(!strcmp(output,cases[i].kana)&&n==strlen(cases[i].kana));
            assert(info.input_start==17&&info.input_end==17+len&&info.stress_mora>0);
        }
        /* The refinement adds three bytes: a short output must be reported
         * before any bytes are written, including its terminator. */
        char output[16]="unchanged";size_t n=0;RjpKanaWord info;
        assert(rjp_independent_kana_word_with_stress(&kana_model,&index,&model,"he",2,
            7,9,output,6,&n,&info)==-1);
        assert(n==6&&!strcmp(output,"unchanged"));
        assert(info.input_start==7&&info.input_end==9);
        assert(rjp_independent_kana_word_with_stress(&kana_model,&index,&model,"he",2,
            7,9,output,7,&n,&info)==1);
        assert(n==6&&!strcmp(output,"ヒー"));
    }
    {
        /* Exercise the allocated-buffer path as well as its short-output
         * contract with a longer, unusual but valid ASCII word. */
        char word[301],expected[4096],output[4096];size_t expected_n=0,n=0;
        RjpKanaWord expected_info,info;
        memset(word,'a',sizeof word-1);word[sizeof word-1]=0;
        assert(rjp_independent_kana_word(&kana_model,word,300,100,400,expected,
            sizeof expected,&expected_n,&expected_info)==1&&expected_n>509);
        strcpy(output,"unchanged");
        assert(rjp_independent_kana_word_with_stress(&kana_model,&index,&model,word,300,
            100,400,output,expected_n,&n,&info)==-1);
        assert(n==expected_n&&!strcmp(output,"unchanged"));
        assert(rjp_independent_kana_word_with_stress(&kana_model,&index,&model,word,300,
            100,400,output,sizeof output,&n,&info)==1);
        assert(n==expected_n&&!strcmp(output,expected));
        assert(info.input_start==100&&info.input_end==400);
    }
    {
        /* The bridge accepts an explicitly selected word token, preserving
         * its original byte range while leaving adjacent Japanese untouched. */
        const char text[]="日本Windowsのheを使う";
        const size_t bytes=strlen(text),win=(size_t)(strstr(text,"Windows")-text);
        const size_t he=(size_t)(strstr(text,"he")-text);
        char output[128];size_t n=0;RjpKanaWord info;
        RjpAnalysisToken token={0};
        token.covered_start=(uint32_t)win;token.surface_start=(uint32_t)win;token.end=(uint32_t)(win+7);
        assert(rjp_kana_candidate_for_token(&kana_model,&index,&model,text,bytes,&token,
            output,sizeof output,&n,&info)==1);
        assert(info.input_start==win&&info.input_end==win+7&&info.kind==RJP_KANA_PHONETIC);
        token.covered_start=(uint32_t)he;token.surface_start=(uint32_t)he;token.end=(uint32_t)(he+2);
        strcpy(output,"unchanged");
        assert(rjp_kana_candidate_for_token(&kana_model,&index,&model,text,bytes,&token,
            output,6,&n,&info)==-1&&n==6&&!strcmp(output,"unchanged"));
        assert(rjp_kana_candidate_for_token(&kana_model,&index,&model,text,bytes,&token,
            output,sizeof output,&n,&info)==1&&!strcmp(output,"ヒー"));
        assert(info.input_start==he&&info.input_end==he+2&&info.stress_mora==1);
        token.covered_start=0;token.surface_start=0;token.end=(uint32_t)win;
        strcpy(output,"unchanged");
        assert(!rjp_kana_candidate_for_token(&kana_model,&index,&model,text,bytes,&token,
            output,sizeof output,&n,&info)&&!strcmp(output,"unchanged"));
        token.covered_start=(uint32_t)he;token.surface_start=(uint32_t)he;token.end=(uint32_t)(bytes+1);
        assert(!rjp_kana_candidate_for_token(&kana_model,&index,&model,text,bytes,&token,
            output,sizeof output,&n,&info)&&!strcmp(output,"unchanged"));
        assert(!strcmp(text,"日本Windowsのheを使う"));
    }
    static const struct { const char *arpa,*kana; } invalid[]={
        {"HH IY0","ヒー"},{"HH IY1 IY1","ヒー"},{"XX IY1","ヒー"},
        {"HH IY1","ー"},{"HH IY1","ャ"},{"HH IY1","アーー"},
        {"HH IY1","アッ"},{"HH IY1","a"},{"HH IY1",""},
        {"K1 AH0","カ"},{"IY","イ"}
    };
    for(size_t i=0;i<sizeof invalid/sizeof *invalid;++i) {
        size_t mora=123;
        assert(!rjp_kana_project_stress(invalid[i].arpa,strlen(invalid[i].arpa),
                                        invalid[i].kana,strlen(invalid[i].kana),&mora));
        assert(mora==0);
    }
    free(index_bytes);free(model_bytes);free(kana_bytes);
    puts("Kana stress projection: source phones, mora boundaries and invalid inputs passed");
    return 0;
}
