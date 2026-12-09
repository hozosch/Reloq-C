/* US phoneme-to-kana approximation for Japanese foreign words. */
#include "reloq_japanese_english.h"
#include "reloq_english.h"
#include <stdlib.h>
#include <string.h>

#include "reloq_japanese_us_words.inc"

static unsigned char lower(unsigned char c)
{ return c>='A'&&c<='Z'?(unsigned char)(c-'A'+'a'):c; }

static int compare(const unsigned char *word,size_t length,const char *known)
{
    size_t i=0;
    while(i<length&&known[i]) {
        unsigned char a=lower(word[i]),b=(unsigned char)known[i];
        if(a!=b)return a<b?-1:1;
        ++i;
    }
    return i==length?(known[i]?-1:0):1;
}

int reloq_japanese_us_word(const unsigned char *word,size_t length)
{
    if(!word||length<2)return 0;
    for(size_t i=0;i<length;++i)if(lower(word[i])<'a'||lower(word[i])>'z')return 0;
    size_t lo=0,hi=sizeof japanese_english_words/sizeof *japanese_english_words;
    while(lo<hi) {size_t mid=lo+(hi-lo)/2;int c=compare(word,length,japanese_english_words[mid]);
        if(c>0)lo=mid+1;else hi=mid;}
    return lo<sizeof japanese_english_words/sizeof *japanese_english_words&&
        !compare(word,length,japanese_english_words[lo]);
}

struct row { unsigned char phone; const char *cv[5]; const char *cy[5]; const char *alone; };
/* CV order is a, i, u, e, o. Kana is emitted instead of ASCII phonetic
 * annotations so the Japanese analyser retains sentence and particle control. */
static const struct row rows[]={
 {'b',{"バ","ビ","ブ","ベ","ボ"},{"ビャ","ビ","ビュ","ビェ","ビョ"},"ブ"},
 {'p',{"パ","ピ","プ","ペ","ポ"},{"ピャ","ピ","ピュ","ピェ","ピョ"},"プ"},
 {'d',{"ダ","ディ","ドゥ","デ","ド"},{"ヂャ","ヂ","ヂュ","ヂェ","ヂョ"},"ド"},
 {'t',{"タ","ティ","トゥ","テ","ト"},{"チャ","チ","チュ","チェ","チョ"},"ト"},
 {'k',{"カ","キ","ク","ケ","コ"},{"キャ","キ","キュ","キェ","キョ"},"ク"},
 {'g',{"ガ","ギ","グ","ゲ","ゴ"},{"ギャ","ギ","ギュ","ギェ","ギョ"},"グ"},
 {'f',{"ファ","フィ","フ","フェ","フォ"},{"フャ","フィ","フュ","フェ","フョ"},"フ"},
 {'v',{"バ","ビ","ブ","ベ","ボ"},{"ビャ","ビ","ビュ","ビェ","ビョ"},"ブ"},
 {'s',{"サ","シ","ス","セ","ソ"},{"シャ","シ","シュ","シェ","ショ"},"ス"},
 {'z',{"ザ","ジ","ズ","ゼ","ゾ"},{"ジャ","ジ","ジュ","ジェ","ジョ"},"ズ"},
 {'S',{"シャ","シ","シュ","シェ","ショ"},{"シャ","シ","シュ","シェ","ショ"},"シュ"},
 {'Z',{"ジャ","ジ","ジュ","ジェ","ジョ"},{"ジャ","ジ","ジュ","ジェ","ジョ"},"ジュ"},
 {'J',{"ジャ","ジ","ジュ","ジェ","ジョ"},{"ジャ","ジ","ジュ","ジェ","ジョ"},"ジ"},
 {'C',{"チャ","チ","チュ","チェ","チョ"},{"チャ","チ","チュ","チェ","チョ"},"チ"},
 {'h',{"ハ","ヒ","フ","ヘ","ホ"},{"ヒャ","ヒ","ヒュ","ヒェ","ヒョ"},"フ"},
 {'m',{"マ","ミ","ム","メ","モ"},{"ミャ","ミ","ミュ","ミェ","ミョ"},"ム"},
 {'n',{"ナ","ニ","ヌ","ネ","ノ"},{"ニャ","ニ","ニュ","ニェ","ニョ"},"ン"},
 {'r',{"ラ","リ","ル","レ","ロ"},{"リャ","リ","リュ","リェ","リョ"},"ル"},
 {'l',{"ラ","リ","ル","レ","ロ"},{"リャ","リ","リュ","リェ","リョ"},"ル"},
 /* The current Japanese analyser does not retain the glide of small ィ/ェ.
    Separate kana preserve that sound until its general yoon path is migrated. */
 {'w',{"ワ","ウイ","ウ","ウエ","ウオ"},{NULL,NULL,NULL,NULL,NULL},"ウ"},
 {'y',{"ヤ","イ","ユ","イエ","ヨ"},{NULL,NULL,NULL,NULL,NULL},"イ"},
 {'T',{"サ","シ","ス","セ","ソ"},{"シャ","シ","シュ","シェ","ショ"},"ス"},
 {'D',{"ザ","ジ","ズ","ゼ","ゾ"},{"ジャ","ジ","ジュ","ジェ","ジョ"},"ズ"},
};

static const struct row *find_row(unsigned char phone)
{
    for(size_t i=0;i<sizeof rows/sizeof *rows;++i)if(rows[i].phone==phone)return &rows[i];
    return NULL;
}
static int vowel(unsigned char c)
{return c&&strchr("iIeEAHaxXuUocRYWO",c)!=NULL;}
static int append(unsigned char *out,size_t cap,size_t *used,const char *s)
{
    size_t n=strlen(s);if(*used>=cap||n>=cap-*used)return -1;
    memcpy(out+*used,s,n);*used+=n;out[*used]=0;return 0;
}
static char written_vowel(const unsigned char *word,size_t n,size_t *at)
{
    while(*at<n&&!strchr("aeiouy",lower(word[*at])))++*at;
    if(*at>=n)return 0;
    char c=(char)lower(word[(*at)++]);
    /* Adjacent written vowels normally spell one English nucleus. */
    while(*at<n&&strchr("aeiou",lower(word[*at])))++*at;
    return c;
}
static int doubled_stop(const unsigned char *word,size_t n,unsigned char c)
{
    if(c!='p'&&c!='t'&&c!='k')return 0;
    for(size_t i=1;i<n;++i)
        if(lower(word[i-1])==c&&lower(word[i])==c)return 1;
    return 0;
}

int reloq_japanese_us_kana(const unsigned char *word,size_t length,
    const unsigned char *spr,size_t spr_length,unsigned char *out,
    size_t capacity,size_t *written)
{
    if(written)*written=0;
    if(!word||!length||!spr||!out||!written)return 0;
    if(!capacity)return -1;
    struct reloq_english_phone *phones=NULL;size_t count=0;
    if(reloq_english_parse(spr,spr_length,&phones,&count,NULL)!=RELOQ_ENGLISH_OK||!count) {
        free(phones);return 0;
    }
    for(size_t i=0;i<count;++i)if(phones[i].word!=0) {free(phones);return 0;}
    static const char *const bare[]={"ア","イ","ウ","エ","オ"};
    size_t used=0,orth=0;int last_short=0,status=1;out[0]=0;
    for(size_t i=0;i<count;) {
        unsigned char c=phones[i].phone;
        if(c=='?' ) {++i;continue;}
        if(c=='G') {if(append(out,capacity,&used,"ン")){status=-1;break;}++i;last_short=0;continue;}
        /* In Japanese loanword spellings a final /m/ normally retains ム,
         * whereas /n/ and a nasal before another consonant can use ン. */
        if((c=='n'||c=='m')&&(phones[i].syllabic||(c=='n'&&i+1==count)||
            (i+1<count&&!vowel(phones[i+1].phone)&&phones[i+1].phone!='y'))) {
            if(append(out,capacity,&used,"ン")){status=-1;break;}++i;last_short=0;continue;
        }
        if(c=='F') {
            c=memchr(word,'t',length)||memchr(word,'T',length)?'t':'d';
        }
        const struct row *row=NULL;int palatal=0;
        if(!vowel(c)) {
            row=find_row(c);if(!row){status=0;break;}++i;
            if(i+1<count&&phones[i].phone=='y'&&vowel(phones[i+1].phone)) {palatal=1;++i;}
        }
        if(i>=count||!vowel(phones[i].phone)) {
            if(!row){status=0;break;}
            if(last_short&&i==count&&(c=='p'||c=='t'||c=='k'||c=='C'||c=='S'))
                if(append(out,capacity,&used,"ッ")){status=-1;break;}
            if(append(out,capacity,&used,row->alone)){status=-1;break;}
            last_short=0;continue;
        }
        unsigned char v=phones[i++].phone;char spelling=written_vowel(word,length,&orth);
        if(row&&last_short&&doubled_stop(word,length,c))
            if(append(out,capacity,&used,"ッ")){status=-1;break;}
        int col=0;const char *tail="";last_short=1;
        switch(v) {
        case 'I':col=1;break;case 'i':col=1;tail="ー";last_short=0;break;
        case 'E':col=3;break;case 'e':col=3;tail="ー";last_short=0;break;
        case 'A':case 'H':col=0;break;
        case 'a':col=spelling=='o'?4:0;break;
        case 'x':case 'X':
            if(row&&row->phone=='S'&&i<count&&phones[i].phone=='l')col=0;
            else if(row&&row->phone=='Z'&&i<count&&phones[i].phone=='n')col=4;
            else if(i<count&&phones[i].phone=='l'&&spelling=='e')col=2;
            else col=spelling=='o'?4:spelling=='a'?0:spelling=='i'?1:spelling=='e'?3:2;
            break;
        case 'u':col=2;tail="ー";last_short=0;break;case 'U':col=2;break;
        case 'o':col=4;tail="ー";last_short=0;break;case 'c':col=4;break;
        case 'R':col=0;tail="ー";last_short=0;break;
        case 'Y':col=0;tail="イ";last_short=0;break;
        case 'W':col=0;tail="ウ";last_short=0;break;
        case 'O':col=4;tail="イ";last_short=0;break;
        default:status=0;break;
        }
        if(v=='c'&&i<count&&phones[i].phone=='r'&&
           (i+1==count||!vowel(phones[i+1].phone))) {++i;tail="ー";last_short=0;}
        if(status!=1)break;
        const char *kana=row?(palatal&&row->cy[col]?row->cy[col]:row->cv[col]):bare[col];
        if(append(out,capacity,&used,kana)||append(out,capacity,&used,tail)){status=-1;break;}
    }
    free(phones);
    if(status==1)*written=used;else out[0]=0;
    return status;
}
