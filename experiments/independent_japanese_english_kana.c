#include "independent_japanese_english_kana.h"
#include "independent_japanese_word.h"
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define MAX_WORD 4096u
#define GENERAL_FLAGS (RJP_GENERAL_SCHWA_FROM_SPELLING|RJP_GENERAL_COMPACT_VOWELS|\
                       RJP_GENERAL_ORTHOGRAPHIC_RULES|RJP_GENERAL_POSTVOCALIC_R)

/* These are ordinary Katakana descriptions of the independent general
 * converter's own onset/vowel alphabet. Null entries are not produced. */
typedef struct { const char *onset,*vowel[5]; } Row;
static const Row rows[]={
    {"", {"ア","イ","ウ","エ","オ"}},
    {"b",{"バ","ビ","ブ","ベ","ボ"}},
    {"by",{"ビャ","ビ","ビュ","ビェ","ビョ"}},
    {"d",{"ダ","ディ","ドゥ","デ","ド"}},
    {"f",{"ファ","フィ","フ","フェ","フォ"}},
    {"fy",{"フャ","フィ","フュ","フェ","フョ"}},
    {"g",{"ガ","ギ","グ","ゲ","ゴ"}},
    {"gy",{"ギャ","ギ","ギュ","ギェ","ギョ"}},
    {"h",{"ハ","ヒ","フ","ヘ","ホ"}},
    {"hy",{"ヒャ","ヒ","ヒュ","ヒェ","ヒョ"}},
    {"k",{"カ","キ","ク","ケ","コ"}},
    {"ky",{"キャ","キ","キュ","キェ","キョ"}},
    {"m",{"マ","ミ","ム","メ","モ"}},
    {"my",{"ミャ","ミ","ミュ","ミェ","ミョ"}},
    {"n",{"ナ","ニ","ヌ","ネ","ノ"}},
    {"ny",{"ニャ","ニ","ニュ","ニェ","ニョ"}},
    {"p",{"パ","ピ","プ","ペ","ポ"}},
    {"py",{"ピャ","ピ","ピュ","ピェ","ピョ"}},
    {"r",{"ラ","リ","ル","レ","ロ"}},
    {"ry",{"リャ","リ","リュ","リェ","リョ"}},
    {"s",{"サ",NULL,"ス","セ","ソ"}},
    {"S",{"シャ","シ","シュ","シェ","ショ"}},
    {"t",{"タ","ティ","トゥ","テ","ト"}},
    {"w",{"ワ",NULL,NULL,NULL,NULL}},
    {"y",{"ヤ",NULL,"ユ",NULL,"ヨ"}},
    {"z",{"ザ",NULL,"ズ","ゼ","ゾ"}},
    {"'dZ'",{"ジャ","ジ","ジュ","ジェ","ジョ"}},
    {"'tS'",{"チャ","チ","チュ","チェ","チョ"}},
    {"'ts'",{NULL,NULL,"ツ",NULL,NULL}}
};

static const char *kana_group(const char *phone,size_t length,int *long_vowel,int *nasal)
{
    *long_vowel=0;*nasal=0;
    if(length&&phone[length-1]=='N'){*nasal=1;--length;}
    if(!length)return NULL;
    unsigned char v=(unsigned char)phone[length-1];
    if(v>='A'&&v<='Z'){*long_vowel=1;v=(unsigned char)(v-'A'+'a');}
    static const char vowels[]="aiueo";
    const char *column=strchr(vowels,v);
    if(!column||!v)return NULL;
    size_t onset_length=length-1,index=(size_t)(column-vowels);
    for(size_t i=0;i<sizeof rows/sizeof *rows;++i)
        if(strlen(rows[i].onset)==onset_length&&!memcmp(rows[i].onset,phone,onset_length))
            return rows[i].vowel[index];
    return NULL;
}

/* First call validates and counts, second call copies. Keeping validation
 * separate guarantees no partial result when the output buffer is too small. */
static int convert(const char *phones,size_t length,char *output,
                   size_t *written,size_t *stress_mora)
{
    if(!phones||length<5||phones[0]!='`'||phones[1]!='['||phones[length-1]!=']')return 0;
    size_t position=2,bytes=0,mora=0,accent=0,groups=0;
    while(position<length-1) {
        if(phones[position++]!='.'||position>=length-1)return 0;
        char mark=phones[position++];
        if(mark!='0'&&mark!='1')return 0;
        size_t first=position;
        while(position<length-1&&phones[position]!='.')++position;
        size_t n=position-first;
        int long_vowel,nasal;
        const char *kana=kana_group(phones+first,n,&long_vowel,&nasal);
        if(!kana)return 0;
        size_t part=strlen(kana)+(long_vowel?3u:0u)+(nasal?3u:0u);
        if(bytes>SIZE_MAX-part||mora>SIZE_MAX-3)return 0;
        if(mark=='1'){if(accent)return 0;accent=mora+1;}
        if(output) {
            size_t base=strlen(kana);memcpy(output+bytes,kana,base);
            if(long_vowel){memcpy(output+bytes+base,"ー",3);base+=3;}
            if(nasal)memcpy(output+bytes+base,"ン",3);
        }
        bytes+=part;mora+=1u+(unsigned)long_vowel+(unsigned)nasal;++groups;
    }
    if(!groups||!accent)return 0;
    if(output)output[bytes]=0;
    *written=bytes;*stress_mora=accent;return 1;
}

int rjp_english_phone_annotation_to_kana(const char *phones,size_t length,
    char *output,size_t capacity,size_t *written,size_t *stress_mora)
{
    if(!written||!stress_mora)return 0;
    *written=0;*stress_mora=0;
    if(!output)return 0;
    size_t needed=0,accent=0;
    if(!convert(phones,length,NULL,&needed,&accent))return 0;
    *written=needed;*stress_mora=accent;
    if(capacity<=needed)return -1;
    return convert(phones,length,output,written,stress_mora);
}

int rjp_independent_english_kana_word(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,const char *word,
    size_t word_length,size_t input_start,size_t input_end,char *output,
    size_t capacity,size_t *written,RjpKanaWord *result)
{
    if(!written||!result)return 0;
    *written=0;memset(result,0,sizeof *result);
    if(!word||!word_length||word_length>MAX_WORD||input_end<=input_start||!output)return 0;
    for(size_t i=0;i<word_length;++i) {
        unsigned char c=(unsigned char)word[i];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')))return 0;
    }
    char local[512],*phones=local;size_t phone_length=0;int source=0,kind=0;
    int status=rjp_independent_latin_word(index,english_model,word,word_length,
        GENERAL_FLAGS,phones,sizeof local,&phone_length,&source,&kind);
    if(status==-1&&phone_length<SIZE_MAX) {
        phones=malloc(phone_length+1);
        if(!phones)return 0;
        status=rjp_independent_latin_word(index,english_model,word,word_length,
            GENERAL_FLAGS,phones,phone_length+1,&phone_length,&source,&kind);
    }
    if(status==1&&source==RJP_WORD_CANONICAL&&kind==RJP_WORD_PHONETIC) {
        *written=phone_length;
        *result=(RjpKanaWord){input_start,input_end,RJP_KANA_SOURCE_CANONICAL,RJP_KANA_PHONETIC,0};
        if(capacity<=phone_length)status=-1;
        else memcpy(output,phones,phone_length+1);
    } else if(status==1&&kind==RJP_WORD_PHONETIC&&
              (source==RJP_WORD_CMUDICT||source==RJP_WORD_MODEL)) {
        size_t n=0,stress=0;
        status=rjp_english_phone_annotation_to_kana(phones,phone_length,output,capacity,&n,&stress);
        if(status) {
            *written=n;
            *result=(RjpKanaWord){input_start,input_end,
                source==RJP_WORD_CMUDICT?RJP_KANA_SOURCE_ENGLISH_CMU:RJP_KANA_SOURCE_ENGLISH_OOV,
                RJP_KANA_READING,stress};
        }
    } else status=0;
    if(phones!=local)free(phones);
    if(status)return status;
    return rjp_independent_kana_word_with_stress(kana_model,index,english_model,
        word,word_length,input_start,input_end,output,capacity,written,result);
}
