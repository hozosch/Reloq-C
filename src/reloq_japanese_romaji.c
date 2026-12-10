/* Word-level Japanese romaji experiment; no original-derived Latin tables. */
#include "reloq_japanese_romaji.h"
#include <string.h>

struct romaji_entry { const char *key; const char *kana; };
#include "reloq_japanese_romaji_data.inc"
#include "reloq_japanese_loanwords.inc"
#include "reloq_japanese_canonical_families.inc"

static int vowel(unsigned char c)
{ return c=='a'||c=='i'||c=='u'||c=='e'||c=='o'; }

static unsigned char lower(unsigned char c)
{ return c>='A'&&c<='Z' ? (unsigned char)(c-'A'+'a') : c; }

static const char *find(const char *key)
{
    size_t lo=0, hi=sizeof romaji_entries/sizeof *romaji_entries;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        int cmp=strcmp(romaji_entries[mid].key,key);
        if(cmp<0)lo=mid+1;else hi=mid;
    }
    return lo<sizeof romaji_entries/sizeof *romaji_entries &&
        !strcmp(romaji_entries[lo].key,key) ? romaji_entries[lo].kana : NULL;
}

static int word_compare(const unsigned char *word,size_t length,const char *key)
{
    size_t i=0;
    while(i<length&&key[i]) {
        unsigned char a=lower(word[i]),b=(unsigned char)key[i];
        if(a!=b)return a<b?-1:1;
        ++i;
    }
    return i==length?(key[i]?-1:0):1;
}

static const char *find_word(const unsigned char *word,size_t length,
                             const struct romaji_entry *entries,size_t count)
{
    size_t lo=0,hi=count;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        int cmp=word_compare(word,length,entries[mid].key);
        if(cmp>0)lo=mid+1;else hi=mid;
    }
    return lo<count && !word_compare(word,length,entries[lo].key) ? entries[lo].kana : NULL;
}

static const char *bare_consonant(unsigned char c)
{
    switch(c) {
    case 'b':return "ブ"; case 'c':return "ク"; case 'd':return "ド";
    case 'f':return "フ"; case 'g':return "グ"; case 'h':return "ハ";
    case 'j':return "ジ"; case 'k':return "ク"; case 'l':return "ル";
    case 'm':return "ム"; case 'n':return "ヌ"; case 'p':return "プ";
    case 'q':return "ク"; case 'r':return "ル"; case 's':return "ス";
    case 't':return "ト"; case 'v':return "ヴ"; case 'w':return "ウ";
    case 'x':return "クス"; case 'y':return "イ"; case 'z':return "ズ";
    default:return NULL;
    }
}

static const char *foreign_syllable(unsigned char c,unsigned char next)
{
    /* Common Latin letters outside the ordinary romaji consonant rows. */
    if(c=='v') {
        switch(next) {
        case 'a':return "ヴァ";case 'i':return "ヴィ";case 'u':return "ヴ";
        case 'e':return "ヴェ";case 'o':return "ヴォ";
        }
    }
    if(c=='c') {
        switch(next) {
        case 'a':return "カ";case 'i':return "シ";case 'u':return "ク";
        case 'e':return "セ";case 'o':return "コ";
        }
    }
    if(c=='w'&&next=='e')return "ウェ";
    return NULL;
}

static int append(unsigned char *out,size_t capacity,size_t *used,const char *s)
{
    size_t n=strlen(s);
    if(n>=capacity-*used)return -1;
    memcpy(out+*used,s,n);*used+=n;out[*used]=0;return 0;
}

int reloq_japanese_is_romaji(const unsigned char *word,size_t length)
{
    if(!word||length<2)return 0;
    for(size_t i=0;i<length;++i) {
        unsigned char c=lower(word[i]);
        if(c<'a'||c>'z'||c=='l'||c=='q'||c=='v'||c=='x')return 0;
    }
    for(size_t at=0;at<length;) {
        unsigned char c=lower(word[at]);
        unsigned char next=at+1<length?lower(word[at+1]):0;
        unsigned char after=at+2<length?lower(word[at+2]):0;
        if(c=='n'&&next=='n'&&(vowel(after)||after=='y')){++at;continue;}
        if(c=='n'&&(!next||(!vowel(next)&&next!='y'&&next!='n'))){++at;continue;}
        size_t most=length-at<4?length-at:4,found=0;
        for(size_t n=most;n>0;--n) {
            char key[5];
            for(size_t i=0;i<n;++i)key[i]=(char)lower(word[at+i]);
            key[n]=0;
            if(find(key)){found=n;break;}
        }
        if(!found)return 0;
        at+=found;
    }
    return 1;
}

int reloq_japanese_spell_latin(const unsigned char *word,size_t length,
                               unsigned char *out,size_t capacity,size_t *written)
{
    static const char *const letters[]={
        "エー","ビー","シー","ディー","イー","エフ","ジー","エイチ","アイ",
        "ジェイ","ケー","エル","エム","エヌ","オー","ピー","キュー","アール",
        "エス","ティー","ユー","ブイ","ダブリュー","エックス","ワイ","ゼット"
    };
    size_t used=0;
    if(written)*written=0;
    if(!word||!length||!out||!written)return 0;
    if(!capacity)return -1;
    for(size_t i=0;i<length;++i)if(word[i]<'A'||word[i]>'Z')return 0;
    out[0]=0;
    for(size_t i=0;i<length;++i)
        if(append(out,capacity,&used,letters[word[i]-'A']))return -1;
    *written=used;return 1;
}

static int lookup_word(const unsigned char *word,size_t length,
                       unsigned char *out,size_t capacity,size_t *written,
                       const struct romaji_entry *entries,size_t count)
{
    size_t used=0;
    if(written)*written=0;
    if(!word||!length||!out||!written)return 0;
    if(!capacity)return -1;
    for(size_t i=0;i<length;++i) {
        unsigned char c=lower(word[i]);
        if(c<'a'||c>'z')return 0;
    }
    const char *known=find_word(word,length,entries,count);
    if(!known)return 0;
    out[0]=0;
    if(append(out,capacity,&used,known))return -1;
    *written=used;return 1;
}

int reloq_japanese_latin_lookup(const unsigned char *word,size_t length,
                                unsigned char *out,size_t capacity,size_t *written)
{
    return lookup_word(word,length,out,capacity,written,latin_word_entries,
                       sizeof latin_word_entries/sizeof *latin_word_entries);
}

int reloq_japanese_loanword_lookup(const unsigned char *word,size_t length,
                                   unsigned char *out,size_t capacity,size_t *written)
{
    return lookup_word(word,length,out,capacity,written,loanword_entries,
                       sizeof loanword_entries/sizeof *loanword_entries);
}

int reloq_japanese_canonical_family_lookup(const unsigned char *word,size_t length,
                                            unsigned char *out,size_t capacity,size_t *written)
{
    return lookup_word(word,length,out,capacity,written,canonical_family_entries,
                       sizeof canonical_family_entries/sizeof *canonical_family_entries);
}

int reloq_japanese_simple_latin_cv(const unsigned char *word,size_t length,
                                   unsigned char *out,size_t capacity,size_t *written)
{
    if(written)*written=0;
    if(!word||!out||!written||length<4||length>8||(length&1))return 0;
    /* A leading "no" can be a weak Japanese function word; leave it to the
     * existing sentence path until that interaction has been migrated. */
    if(word[0]=='n'&&word[1]=='o')return 0;
    int has_u=0,extended_consonant=0;
    for(size_t i=0;i<length;i+=2) {
        unsigned char consonant=word[i],vowel=word[i+1];
        if(!consonant||!vowel||!strchr("bkmnprsdtz",consonant)||
           !strchr("aiou",vowel))return 0;
        /* These combinations need a separate small-kana or affricate rule. */
        if(vowel=='i'&&strchr("dtz",consonant))return 0;
        if(strchr("sdtz",consonant))extended_consonant=1;
        if(vowel=='u') {
            has_u=1;
            /* The established analyzer treats some u+b and u+n sequences
             * differently. Keep those on the old path until researched. */
            if(i+2<length&&strchr("bn",word[i+2]))return 0;
        }
    }
    /* The u candidate has only been checked with the original CV consonants. */
    if(has_u&&extended_consonant)return 0;
    const size_t need=3+2*length;
    if(capacity<=need)return -1;
    size_t used=0;out[used++]='`';out[used++]='[';
    for(size_t i=0;i<length;i+=2) {
        out[used++]='.';out[used++]=i?'0':'1';
        /* The BSD romaji source maps si to Japanese shi. */
        out[used++]=word[i]=='s'&&word[i+1]=='i'?'S':word[i];
        /* English-style short u before p is rendered with Japanese a. */
        out[used++]=word[i+1]=='u'&&i+2<length&&word[i+2]=='p'?'a':word[i+1];
    }
    out[used++]=']';out[used]=0;*written=used;return 1;
}

/* A single vowel plus final n, optionally preceded by a simple consonant.
 * These mappings use ordinary loanword sounds; ambiguous f and w rows remain
 * on the existing path. The short-u hypothesis is confined to this shape. */
static int japanese_short_latin_nasal(const unsigned char *word,size_t length,
                                      unsigned char *out,size_t capacity,size_t *written)
{
    if((length!=2&&length!=3)||word[length-1]!='n')return 0;
    unsigned char c=length==2?0:word[0],v=word[length-2];
    if(!v||(length==3&&!c))return 0;
    /* o+n can be an abbreviation or have an irregular English vowel. */
    if(v=='o')return 0;
    const char *phone=NULL;char simple[3]={0,0,0};
    if(!c) {
        if(!strchr("aeiou",v))return 0;
        simple[0]=v=='u'?'a':(char)v;phone=simple;
    } else if(c=='c') {
        switch(v) {
        case 'a':phone="kya";break; case 'e':phone="se";break;
        case 'i':phone="Si";break; case 'o':phone="ko";break;
        case 'u':phone="ka";break; default:return 0;
        }
    } else if(c=='g') {
        switch(v) {
        case 'a':phone="gya";break; case 'o':phone="go";break;
        case 'u':phone="ga";break; default:return 0;
        }
    } else if(strchr("bkmnprshlvdtz",c)) {
        if(!strchr("aiou",v)||(strchr("dtz",c)&&v=='i'))return 0;
        simple[0]=c=='l'?'r':c=='v'?'b':c=='s'&&v=='i'?'S':(char)c;
        simple[1]=v=='u'?'a':(char)v;phone=simple;
    } else return 0;
    const size_t n=strlen(phone),needed=6+n;
    if(capacity<=needed)return -1;
    size_t at=0;out[at++]='`';out[at++]='[';out[at++]='.';out[at++]='1';
    memcpy(out+at,phone,n);at+=n;out[at++]='N';out[at++]=']';out[at]=0;
    *written=at;return 1;
}

int reloq_japanese_simple_latin_nasal(const unsigned char *word,size_t length,
                                      unsigned char *out,size_t capacity,size_t *written)
{
    if(written)*written=0;
    if(!word||!out||!written||length<2||length>12)return 0;
    if(word[0]=='n'&&word[1]=='o')return 0;
    if(length<=3)return japanese_short_latin_nasal(word,length,out,capacity,written);
    /* English o followed by r can carry a different vowel length; the
     * generic short-o hypothesis does not resolve that context yet. */
    for(size_t j=0;j+1<length;++j)
        if(word[j]=='o'&&word[j+1]=='r')return 0;
    unsigned char temp[32];size_t at=0,used=0,syllables=0;int nasal=0;
    temp[used++]='`';temp[used++]='[';
    while(at<length) {
        if(at+1>=length||syllables==4)return 0;
        unsigned char consonant=word[at],vowel=word[at+1];
        if(!consonant||!vowel||!strchr("bkmnprdtz",consonant)||!strchr("aio",vowel))return 0;
        if(vowel=='i'&&strchr("dtz",consonant))return 0;
        temp[used++]='.';temp[used++]=syllables?'0':'1';
        temp[used++]=consonant;temp[used++]=vowel;at+=2;
        if(at<length&&word[at]=='n') {
            if(at+1<length&&word[at+1]=='n')return 0;
            if(at+1==length||!strchr("aio",word[at+1])) {
                /* The English spelling i+nd frequently represents /aɪnd/;
                 * keep both resulting morae in the phonetic annotation. */
                if(vowel=='i'&&at+1<length&&word[at+1]=='d') {
                    temp[used-1]='a';temp[used++]='.';temp[used++]='0';temp[used++]='i';
                }
                temp[used++]='N';++at;nasal=1;
            }
        }
        ++syllables;
    }
    if(!nasal||syllables<2)return 0;
    temp[used++]=']';
    if(capacity<=used)return -1;
    memcpy(out,temp,used);out[used]=0;*written=used;return 1;
}

int reloq_japanese_romaji(const unsigned char *word,size_t length,
                          unsigned char *out,size_t capacity,size_t *written)
{
    size_t used=0,at=0;
    if(written)*written=0;
    if(!word||!length||!out||!written)return 0;
    if(!capacity)return -1;
    for(size_t i=0;i<length;++i) {
        unsigned char c=lower(word[i]);
        if(c<'a'||c>'z')return 0;
    }
    out[0]=0;
    int lookup=reloq_japanese_latin_lookup(word,length,out,capacity,written);
    if(lookup)return lookup;
    while(at<length) {
        unsigned char c=lower(word[at]);
        unsigned char next=at+1<length?lower(word[at+1]):0;
        unsigned char after=at+2<length?lower(word[at+2]):0;
        const char *kana=NULL; size_t take=0;
        if(c=='n' && next=='n' && (vowel(after)||after=='y')) {
            kana="ン";take=1;
        } else if(c=='n' && (!next||(!vowel(next)&&next!='y'&&next!='n'))) {
            kana=at?"ン":"ヌ";take=1;
        } else if(c==next && c!='n' && !vowel(c)) {
            kana="ッ";take=1;
        } else {
            /* Longest independent romaji syllable, allowing English l to
             * use the Japanese r row when followed by a vowel. */
            size_t most=length-at<4?length-at:4;
            for(size_t n=most;n>0;--n) {
                char key[5];
                for(size_t i=0;i<n;++i)key[i]=(char)lower(word[at+i]);
                key[n]=0;
                if(key[0]=='l'&&n>1)key[0]='r';
                kana=find(key);
                if(kana){take=n;break;}
            }
            if(!kana && vowel(next)) {
                kana=foreign_syllable(c,next);
                if(kana)take=2;
            }
        }
        if(!kana){kana=bare_consonant(c);take=1;}
        if(!kana)return 0;
        if(append(out,capacity,&used,kana))return -1;
        at+=take;
    }
    *written=used;return 1;
}
