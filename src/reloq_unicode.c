#include "reloq_unicode.h"
#include "reloq_character.h"
#include "reloq_catalan_characters.h"
#include "reloq_cp1252.h"
#include "reloq_inline_tags.h"
#include "reloq_number_reading.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "reloq_unicode_data.inc"
#include "reloq_unicode_multilingual.inc"
#include "reloq_unicode_greek.inc"
#include "reloq_unicode_emoji.inc"
#define COUNT(a) (sizeof(a)/sizeof *(a))
#define STR(i) ((const char *)unicode_strings+(i))
#define NAME_CAPACITY 1024
/* String-only name extension. Native names keep their existing priority. */
int reloq_unicode_name_local(uint32_t,unsigned,char *,size_t);
struct buffer {unsigned char *p;size_t n,cap;};
static int add(struct buffer *b,const void *s,size_t n)
{
    if(n>SIZE_MAX-b->n-2)return -1;
    if(b->n+n+2>b->cap) {
        size_t cap=b->cap?b->cap:256;
        while(cap<b->n+n+2) {if(cap>SIZE_MAX/2){cap=b->n+n+2;break;}cap*=2;}
        void *p=realloc(b->p,cap);if(!p)return -1;b->p=p;b->cap=cap;
    }
    memcpy(b->p+b->n,s,n);b->n+=n;b->p[b->n]=0;return 0;
}
static int say(struct buffer *b,const char *s)
{return add(b," ",1)||add(b,s,strlen(s))||add(b," ",1);}
static int decode(const unsigned char *s,size_t n,size_t *used,uint32_t *cp)
{
    if(!n)return -1;
    unsigned c=s[0],need=c<128?1:c>=0xc2&&c<0xe0?2:c<0xf0&&c>=0xe0?3:c>=0xf0&&c<0xf5?4:0;
    if(!need||n<need)return -1;
    uint32_t v=need==1?c:c&((1u<<(7-need))-1);
    for(unsigned i=1;i<need;++i){if((s[i]&0xc0)!=0x80)return -1;v=(v<<6)|(s[i]&63);}
    if((need==2&&v<128)||(need==3&&v<2048)||(need==4&&v<65536)||
       v>0x10ffff||(v>=0xd800&&v<=0xdfff))return -1;
    *cp=v;*used=need;return 0;
}
static size_t encode(unsigned char s[4],uint32_t c)
{
    size_t n=1;
    if(c<128)s[0]=(unsigned char)c;
    else if(c<2048){s[0]=(unsigned char)(0xc0|(c>>6));s[1]=(unsigned char)(0x80|(c&63));n=2;}
    else if(c<65536){s[0]=(unsigned char)(0xe0|(c>>12));s[1]=(unsigned char)(0x80|((c>>6)&63));s[2]=(unsigned char)(0x80|(c&63));n=3;}
    else {s[0]=(unsigned char)(0xf0|(c>>18));s[1]=(unsigned char)(0x80|((c>>12)&63));s[2]=(unsigned char)(0x80|((c>>6)&63));s[3]=(unsigned char)(0x80|(c&63));n=4;}
    return n;
}
static int scalar(struct buffer *b,uint32_t c)
{
    unsigned char s[4];size_t n=encode(s,c);
    return add(b,s,n);
}
static int spelling_space(uint32_t c)
{
    return c==' '||c=='\t'||c=='\r'||c=='\n'||c==0xa0||c==0x1680||
        (c>=0x2000&&c<=0x200a)||c==0x2028||c==0x2029||c==0x202f||
        c==0x205f||c==0x3000;
}
static int spelling_word_character(uint32_t c)
{
    if(c<128)return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||
        (c>='0'&&c<='9')||c=='_';
    unsigned char base;
    return reloq_character_latin_base(c,&base)==1;
}
static int preceding_scalar(const unsigned char *text,size_t end,size_t *begin,uint32_t *c)
{
    if(!end)return 0;
    size_t at=end-1,n;while(at&&(text[at]&0xc0)==0x80)--at;
    if(decode(text+at,end-at,&n,c)||n!=end-at)return 0;
    *begin=at;return 1;
}

/* NVDA can submit consecutive spelled letters as separate character-mode
 * fragments with ordinary spaces between them. Such fragments are one
 * spelling run, whereas ordinary text on either side is not. */
static int aragonese_one_mode_character(const unsigned char *text,size_t length,
    const unsigned char *modes,size_t begin,size_t end)
{
    if(!modes||!modes[begin])return 0;
    for(size_t p=begin;p;) {
        size_t at=p-1,n;uint32_t c;
        while(at&&(text[at]&0xc0)==0x80)--at;
        if(decode(text+at,p-at,&n,&c)||n!=p-at)return 0;
        if(modes[at])return 0;
        if(!spelling_space(c))break;
        p=at;
    }
    for(size_t p=end;p<length;) {
        size_t n;uint32_t c;if(decode(text+p,length-p,&n,&c))return 0;
        if(modes[p])return 0;
        if(!spelling_space(c))break;
        p+=n;
    }
    return 1;
}

/* Check an explicit `ts1/`ts2 span without counting the control tags as
 * letters. Do not mistake the v inside a different ECI control for input. */
static int aragonese_one_inline_character(const unsigned char *text,size_t length,
    const unsigned char *modes,size_t begin)
{
    size_t start=0,stop=length;int active=0;
    for(size_t p=0;p<length;) {
        if(text[p]=='`'&&(!modes||!modes[p])) {
            size_t back=p;while(back&&text[back-1]=='\\')--back;
            struct reloq_inline_tag t=reloq_inline_tag_read(text+p,length-p,0);
            if(!((p-back)&1)&&t.kind!=RELOQ_TAG_NONE) {
                if(p<=begin&&begin<p+t.length)return 0;
                if(t.kind==RELOQ_TAG_SPELL) {
                    if(p<begin){start=p+t.length;active=t.value;}
                    else {stop=p;break;}
                }
                p+=t.length;continue;
            }
        }
        size_t n;uint32_t c;if(decode(text+p,length-p,&n,&c))return 0;p+=n;
    }
    if(!active)return 0;
    unsigned count=0;
    for(size_t p=start;p<stop;) {
        if(text[p]=='`'&&(!modes||!modes[p])) {
            struct reloq_inline_tag t=reloq_inline_tag_read(text+p,stop-p,0);
            if(t.kind!=RELOQ_TAG_NONE){p+=t.length;continue;}
        }
        size_t n;uint32_t c;if(decode(text+p,stop-p,&n,&c))return 0;
        if(!spelling_space(c)){if(p!=begin||++count>1)return 0;}
        p+=n;
    }
    return count==1;
}

static int aragonese_single_v(const unsigned char *text,size_t length,
    const unsigned char *modes,size_t begin,size_t end,int source_spelling)
{
    if(modes&&modes[begin])return aragonese_one_mode_character(text,length,modes,begin,end);
    if(source_spelling)return aragonese_one_inline_character(text,length,modes,begin);
    /* A single V in a sentence is still the letter name. A V inside a word,
     * or alongside other single-letter tokens, belongs to a spelling run. */
    size_t at,n;uint32_t c;
    if(preceding_scalar(text,begin,&at,&c)&&spelling_word_character(c))return 0;
    if(end<length&&(!decode(text+end,length-end,&n,&c))&&spelling_word_character(c))return 0;
    size_t p=begin;int spaced=0;
    while(preceding_scalar(text,p,&at,&c)&&spelling_space(c)){p=at;spaced=1;}
    if(spaced&&preceding_scalar(text,p,&at,&c)&&spelling_word_character(c)) {
        size_t prior;uint32_t before;
        if(!preceding_scalar(text,at,&prior,&before)||!spelling_word_character(before))return 0;
    }
    p=end;spaced=0;
    while(p<length&&!decode(text+p,length-p,&n,&c)&&spelling_space(c)){p+=n;spaced=1;}
    if(spaced&&p<length&&!decode(text+p,length-p,&n,&c)&&spelling_word_character(c)) {
        p+=n;
        if(p==length||decode(text+p,length-p,&n,&c)||!spelling_word_character(c))return 0;
    }
    return 1;
}
static int ascii_number_range(const unsigned char *text,size_t length,size_t begin,size_t end)
{
    uint32_t c;size_t used;
    while(begin) {
        size_t at=begin-1;
        while(at&&(text[at]&0xc0)==0x80)--at;
        if(decode(text+at,begin-at,&used,&c)||used!=begin-at)return 0;
        if(!(c==' '||c=='\t'||c=='\r'||c=='\n'||c==0xa0||c==0x1680||
             (c>=0x2000&&c<=0x200a)||c==0x2028||c==0x2029||c==0x202f||c==0x205f||c==0x3000))break;
        begin=at;
    }
    if(!begin||c<'0'||c>'9')return 0;
    while(end<length) {
        if(decode(text+end,length-end,&used,&c))return 0;
        if(!(c==' '||c=='\t'||c=='\r'||c=='\n'||c==0xa0||c==0x1680||
             (c>=0x2000&&c<=0x200a)||c==0x2028||c==0x2029||c==0x202f||c==0x205f||c==0x3000))break;
        end+=used;
    }
    if(end==length)return 0;
    if(c=='+'||c=='-') {
        end+=used;
        if(end==length||decode(text+end,length-end,&used,&c))return 0;
    }
    return c>='0'&&c<='9';
}
uint32_t reloq_unicode_compose(uint32_t a,uint32_t b)
{
    /* Hangul composition is algorithmic and has no UnicodeData table rows. */
    if(a>=0x1100&&a<=0x1112&&b>=0x1161&&b<=0x1175)
        return 0xac00+((a-0x1100)*21+b-0x1161)*28;
    if(a>=0xac00&&a<=0xd7a3&&!((a-0xac00)%28)&&b>=0x11a8&&b<=0x11c2)
        return a+b-0x11a7;
    size_t lo=0,hi=COUNT(unicode_compositions);
    while(lo<hi){size_t m=lo+(hi-lo)/2;const struct unicode_compose *r=unicode_compositions+m;
        if(r->a<a||(r->a==a&&r->b<b))lo=m+1;else hi=m;}
    return lo<COUNT(unicode_compositions)&&unicode_compositions[lo].a==a&&unicode_compositions[lo].b==b?unicode_compositions[lo].c:0;
}
static const struct unicode_latin *latin(uint32_t c)
{
    size_t lo=0,hi=COUNT(unicode_latin);
    while(lo<hi){size_t m=lo+(hi-lo)/2;if(unicode_latin[m].cp<c)lo=m+1;else hi=m;}
    return lo<COUNT(unicode_latin)&&unicode_latin[lo].cp==c?unicode_latin+lo:NULL;
}
static const char *cldr(const char *key,int english)
{
    size_t lo=0,hi=COUNT(unicode_cldr);
    while(lo<hi){size_t m=lo+(hi-lo)/2;if(strcmp(STR(unicode_cldr[m].key),key)<0)lo=m+1;else hi=m;}
    if(lo==COUNT(unicode_cldr)||strcmp(STR(unicode_cldr[lo].key),key))return NULL;
    uint32_t ix=english?unicode_cldr[lo].en:unicode_cldr[lo].de;
    return ix?STR(ix):NULL;
}
static const char *name(uint32_t c,char tmp[NAME_CAPACITY],int en)
{
    size_t lo=0,hi=COUNT(unicode_names);
    while(lo<hi){size_t m=lo+(hi-lo)/2;if(unicode_names[m].cp<c)lo=m+1;else hi=m;}
    if(lo<COUNT(unicode_names)&&unicode_names[lo].cp==c) {
        uint32_t label=en?unicode_names[lo].name:unicode_names[lo].de;
        if(label)return STR(label);
        return !en&&reloq_unicode_name_local(c,0,tmp,NAME_CAPACITY)==1?tmp:NULL;
    }
    const char *prefix=NULL;
    if((c>=0x3400&&c<=0x4dbf)||(c>=0x4e00&&c<=0x9fff)||(c>=0x20000&&c<=0x2a6df)||
       (c>=0x2a700&&c<=0x2b73f)||(c>=0x2b740&&c<=0x2b81d)||(c>=0x2b820&&c<=0x2cead)||
       (c>=0x2ceb0&&c<=0x2ebe0)||(c>=0x2ebf0&&c<=0x2ee5d)||(c>=0x30000&&c<=0x3134a)||
       (c>=0x31350&&c<=0x33479))prefix=en?"cjk unified ideograph":"CJK vereinheitlichtes Ideogramm";
    else if((c>=0x17000&&c<=0x187ff)||(c>=0x18d00&&c<=0x18d1e))prefix=en?"tangut ideograph":"Tangut Ideogramm";
    if(prefix){snprintf(tmp,NAME_CAPACITY,"%s %X",prefix,c);return tmp;}
    if(c>=0xac00&&c<=0xd7a3) {
        static const char *const l[]={"g","gg","n","d","dd","r","m","b","bb","s","ss","","j","jj","c","k","t","p","h"};
        static const char *const v[]={"a","ae","ya","yae","eo","e","yeo","ye","o","wa","wae","oe","yo","u","weo","we","wi","yu","eu","yi","i"};
        static const char *const t[]={"","g","gg","gs","n","nj","nh","d","l","lg","lm","lb","ls","lt","lp","lh","m","b","bs","s","ss","ng","j","c","k","t","p","h"};
        c-=0xac00;snprintf(tmp,NAME_CAPACITY,"%s %s%s%s",en?"hangul syllable":"Hangul Silbe",l[c/588],v[c%588/28],t[c%28]);return tmp;
    }
    return NULL;
}

static const char *language_name(uint32_t cp,int locale,char tmp[NAME_CAPACITY])
{
    if(locale==255)return name(cp,tmp,1);
    if(locale==9) {
        /* Letters outside the native byte alphabet without a combining
         * decomposition. These labels enter the Catalan word parser. */
        switch(cp) {
        case 0x131:return "i sense punt";
        case 0x13f:case 0x140:return "ela punt volat";
        case 0x141:case 0x142:return "ela barrada";
        case 0x110:case 0x111:return u8"dé barrada";
        case 0x132:case 0x133:return "lligadura i jota";
        case 0x1e9e:return "essa doble alemanya";
        default:return NULL;
        }
    }
    if((unsigned)locale>=9)return NULL;
    if(reloq_unicode_name_local(cp,(unsigned)locale+1,tmp,NAME_CAPACITY)==1)return tmp;
    /* The English table computes CJK/Tangut/Hangul ranges instead of storing
     * one string per ideograph or syllable. Extend those same ranges locally. */
    char english[NAME_CAPACITY];const char *s=name(cp,english,1),*suffix=NULL;
    unsigned kind=0;
    if(!s)return NULL;
    if(!strncmp(s,"cjk unified ideograph ",22)){suffix=s+22;kind=0;}
    else if(!strncmp(s,"tangut ideograph ",17)){suffix=s+17;kind=1;}
    else if(!strncmp(s,"hangul syllable ",16)){suffix=s+16;kind=2;}
    if(!suffix)return NULL;
    static const char *const prefix[3][9]={
        {"ideograma CJK unificado","idéogramme CJC unifié","ideogramma CJK unificato","中日韩统一表意文字","ideograma CJK unificado","中日韓統合漢字","yhtenäistetty CJK ideogrammi","한중일 통합 한자","ενοποιημένο ιδεόγραμμα CJK"},
        {"ideograma tangut","idéogramme tangoute","ideogramma tangut","西夏表意文字","ideograma tangute","西夏文字","tangut ideogrammi","탕구트 표의 문자","ιδεόγραμμα τανγκούτ"},
        {"sílaba hangul","syllabe hangeul","sillaba hangul","谚文音节","sílaba hangul","ハングル音節","hangul tavu","한글 음절","συλλαβή χάνγκουλ"}
    };
    int n=snprintf(tmp,NAME_CAPACITY,"%s %s",prefix[kind][locale],suffix);
    return n>0&&(size_t)n<NAME_CAPACITY?tmp:NULL;
}
static int cp1252(uint32_t c)
{
    return c<256||c==0x152||c==0x153||c==0x160||c==0x161||c==0x178||c==0x17d||c==0x17e||
        c==0x192||c==0x2c6||c==0x2dc||c==0x20ac||c==0x2013||c==0x2014||c==0x2018||c==0x2019||c==0x201a||c==0x201c||c==0x201d||c==0x201e||c==0x2020||c==0x2021||
        c==0x2022||c==0x2026||c==0x2030||c==0x2039||c==0x203a||c==0x2122;
}
static int one(struct buffer *b,uint32_t c,int mode,int en,int tags)
{
    if(c==0x1e9e)c=0xdf;
    const struct unicode_latin *l=latin(c);
    if(!mode) {
        if((c<32&&c!=9&&c!=10&&c!=13)||(c>=0x7f&&c<=0x9f)||
           c==0x1680||(c>=0x2000&&c<=0x200a)||c==0x2028||c==0x2029||
           c==0x202f||c==0x205f||c==0x3000)return add(b," ",1);
        if(c==0x2010||c==0x2011||c==0x2212)return add(b,"-",1);
        if(l) {
            unsigned char base;
            if(cp1252(c)||reloq_character_latin_base(c,&base)==1)return scalar(b,c);
            return add(b,STR(l->fold),strlen(STR(l->fold)));
        }
        if(c=='`'&&!tags) {
            struct reloq_character_reading r;
            if(reloq_character_read_native(c,en,&r)==1&&r.original_spr)
                return say(b,r.original_spr);
            return add(b," ",1);
        }
        if(en&&(c==0x2018||c==0x2019))return add(b,"'",1);
        if(en&&(c==0x201c||c==0x201d))return add(b,"\"",1);
        /* Preserve Unicode dashes for the native punctuation grammar. */
        if(cp1252(c))return scalar(b,c);
        if(c==0xfe0e||c==0xfe0f||c==0x200d)return 0;
        if(c==0x200b||c==0x200c||c==0x2060||c==0xfeff)return 0;
        size_t lo=0,hi=COUNT(unicode_compat);
        while(lo<hi){size_t m=lo+(hi-lo)/2;if(unicode_compat[m].cp<c)lo=m+1;else hi=m;}
        if(lo<COUNT(unicode_compat)&&unicode_compat[lo].cp==c) {
            const char *fold=STR(unicode_compat[lo].fold);return add(b,fold,strlen(fold));
        }
        /* Other symbol names belong to explicit character navigation. */
        return add(b," ",1);
    } else {
        {
            struct reloq_character_reading reading;
            int found=reloq_character_read_native(c,en,&reading);
            if(found<0)return -1;
            if(found==1&&((reading.original_spr&&*reading.original_spr)||reading.count)) {
                if(reading.original_spr)return say(b,reading.original_spr);
                for(size_t k=0;k<reading.count;++k) {
                    const char *end=strchr(reading.groups[k],']');
                    if(!end||add(b,k?" `2 `[":" `[",k?6:3)||
                       add(b,reading.groups[k],(size_t)(end-reading.groups[k]))||add(b,"] ",2))return -1;
                }
                return 0;
            }
        }
        /* An empty legacy SPR is an unavailable reading, not a native name.
         * Use the existing local Latin/accent entry for these few holes. */
        if(l&&!reloq_character_native_available(c,en)) {
            const char *label=STR(en?l->en:l->de);
            if(*label)return say(b,label);
        }
        /* Native German already has the original short CP1252 letter and
         * accent readings. Keep them as letters, without an added 'mit'. */
        unsigned char base;
        if((c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||
           (l&&(cp1252(c)||reloq_character_latin_base(c,&base)==1)))
            return add(b," ",1)||scalar(b,c)||add(b," ",1);
        if(l && *STR(en?l->en:l->de))return say(b,STR(en?l->en:l->de));
        if(c==' ')return say(b,en?"space":"Leerzeichen");
        if(c=='\n')return say(b,en?"line feed":"Zeilenvorschub");
        if(c=='\r')return say(b,en?"carriage return":"Wagenrücklauf");
        if(c=='\t')return say(b,en?"tab":"Tabulator");
        if(c==0)return say(b,en?"null character":"Nullzeichen");
    }
    char temp[NAME_CAPACITY];const char *s=name(c,temp,en);
    if(s)return say(b,s);
    char hex[16];snprintf(hex,sizeof hex,"%04X",c);
    if(say(b,"Unicode U plus"))return -1;
    for(size_t i=0;hex[i];++i)if(add(b,hex+i,1)||add(b," ",1))return -1;
    return 0;
}
/* The same Greek-letter inventory is named in every foreign language,
 * including polytonic and mathematical variants already named in DE/US. */
static const char *greek_label(uint32_t cp,int locale)
{
    if(locale!=255 && (unsigned)locale>9)return NULL;
    size_t lo=0,hi=COUNT(unicode_greek);
    while(lo<hi){size_t m=lo+(hi-lo)/2;if(unicode_greek[m]<cp)lo=m+1;else hi=m;}
    if(lo==COUNT(unicode_greek)||unicode_greek[lo]!=cp)return NULL;
    lo=0;hi=COUNT(unicode_names);
    while(lo<hi){size_t m=lo+(hi-lo)/2;if(unicode_names[m].cp<cp)lo=m+1;else hi=m;}
    if(lo==COUNT(unicode_names)||unicode_names[lo].cp!=cp)return NULL;
    const char *alias=STR(unicode_names[lo].name);
    if(locale==255)return alias;
    lo=0;hi=COUNT(unicode_greek_labels);
    while(lo<hi){size_t m=lo+(hi-lo)/2;if(strcmp(unicode_greek_labels[m].english,alias)<0)lo=m+1;else hi=m;}
    if(lo==COUNT(unicode_greek_labels)||strcmp(unicode_greek_labels[lo].english,alias))return NULL;
    if(locale==9) {
        /* Use the same normalized aliases for mathematical and accented letters. */
        static const char *const catalan[]={
            "alfa","beta","khi","delta","digamma",u8"èpsilon","eta","gamma",
            "iota","kappa","koppa","lambda","mi","ni","omega",u8"òmicron",
            "fi","pi","psi","ro","sampi","sigma","estigma","tau","theta",
            u8"ípsilon","ksi","zeta"};
        _Static_assert(COUNT(catalan)==COUNT(unicode_greek_labels),"Catalan Greek aliases");
        return catalan[lo];
    }
    return unicode_greek_labels[lo].local[locale+1];
}
int reloq_unicode_greek_name_english(uint32_t cp,char *output,size_t capacity)
{
    const char *name=greek_label(cp,255);
    if(!name)return 0;
    size_t length=strlen(name);
    if(!output || capacity<=length)return -1;
    memcpy(output,name,length+1);return 1;
}
#include "reloq_unicode_catalan.inc"
static const char *language_label(const char *key,int locale)
{
    if(locale!=255 && (unsigned)locale>9)return NULL;
    size_t bytes=strlen(key),used=0;uint32_t cp;
    if(bytes && !decode((const unsigned char *)key,bytes,&used,&cp) && used==bytes) {
        const char *greek=greek_label(cp,locale);if(greek)return greek;
    }
    if(locale==9) {
        size_t lo=0,hi=COUNT(ca_labels);
        while(lo<hi) {
            size_t m=lo+(hi-lo)/2;
            int order=strcmp(key,ca_labels[m].key);
            if(!order)return ca_labels[m].name;
            if(order<0)hi=m;else lo=m+1;
        }
        return NULL;
    }
    if(locale==255)return cldr(key,1);
    size_t lo=0,hi=COUNT(multi_names);
    while(lo<hi){size_t m=lo+(hi-lo)/2;
        if(strcmp((const char *)multi_name_strings+multi_names[m].key,key)<0)lo=m+1;else hi=m;}
    if(lo==COUNT(multi_names)||strcmp((const char *)multi_name_strings+multi_names[lo].key,key))return NULL;
    uint32_t offset=multi_names[lo].label[locale];
    return offset?(const char *)multi_name_strings+offset:NULL;
}

int reloq_unicode_symbol_name(uint32_t cp,int language,char *output,size_t capacity)
{
    if(!output||!capacity||cp>0x10ffff||(cp>=0xd800&&cp<=0xdfff))return 0;
    if(language==0x140000) {
        const unsigned char *p=(const unsigned char *)reloq_ca_character_name(cp);
        if(p) {
            /* The public symbol name API uses UTF-8. */
            size_t used=0;
            unsigned char name[NAME_CAPACITY];
            for(;*p;++p) {
                if(used>sizeof name-4)return 0;
                used+=encode(name+used,reloq_cp1252_scalar(*p));
            }
            if(used>=capacity)return 0;
            memcpy(output,name,used);output[used]=0;return 1;
        }
    }
    unsigned char encoded[5];size_t n=encode(encoded,cp);encoded[n]=0;
    char tmp[NAME_CAPACITY];const char *label;
    if(language==0x40000) {
        label=cldr((const char *)encoded,0);
        if(!label)label=name(cp,tmp,0);
    } else if(language==0x10000) {
        label=cldr((const char *)encoded,1);
        if(!label)label=name(cp,tmp,1);
    } else {
        int locale=reloq_character_locale(language);
        label=language_label((const char *)encoded,locale);
        if(!label)label=language_name(cp,locale,tmp);
    }
    if(!label||strlen(label)>=capacity)return 0;
    memcpy(output,label,strlen(label)+1);return 1;
}
static int emoji_presentation(uint32_t cp)
{
    size_t lo=0,hi=COUNT(unicode_emoji_presentation);
    while(lo<hi){size_t m=lo+(hi-lo)/2;
        if(unicode_emoji_presentation[m].last<cp)lo=m+1;else hi=m;}
    return lo<COUNT(unicode_emoji_presentation)&&unicode_emoji_presentation[lo].first<=cp;
}
/* Longest RGI match. Names remain in the existing CLDR pools; this index
 * only distinguishes emoji from ordinary punctuation, letters and digits.
 * It uses bounded stack storage, never a decoded catalogue or speech cache. */
static const char *emoji_label(const unsigned char *text,size_t length,
    const unsigned char *modes,size_t begin,uint32_t first,int mode,
    int language,int locale,int english,size_t *matched)
{
    size_t p=begin,used=0,points=0;char key[160];
    const char *label=NULL;int presentation;
    if(first<128) {
        if(!strchr("0123456789#*",(int)first)||begin+1>=length)return NULL;
        size_t n;uint32_t next;
        if(decode(text+begin+1,length-begin-1,&n,&next)||
            (next!=0xfe0f&&next!=0x20e3))return NULL;
    } else if((first<0x203c&&first!=0xa9&&first!=0xae)||
              (first>0x3299&&first<0x1f000)||first>0x1faff)return NULL;
    presentation=emoji_presentation(first);
    while(p<length&&used<sizeof key-5&&(!modes||modes[p]==mode)) {
        size_t n;uint32_t cp;
        if(decode(text+p,length-p,&n,&cp))break;
        if(cp==0xfe0e)break;
        if(cp==0xfe0f)presentation=1;
        else {memcpy(key+used,text+p,n);used+=n;++points;}
        key[used]=0;p+=n;
        size_t lo=0,hi=COUNT(unicode_emoji_keys);
        while(lo<hi){size_t m=lo+(hi-lo)/2;
            if(strcmp(STR(unicode_emoji_keys[m]),key)<0)lo=m+1;else hi=m;}
        if(lo==COUNT(unicode_emoji_keys)||strncmp(STR(unicode_emoji_keys[lo]),key,used))break;
        if(!strcmp(STR(unicode_emoji_keys[lo]),key)&&(mode||presentation||points>1)) {
            /* Text presentation suppresses an otherwise default emoji in
             * prose. Character navigation still names that symbol. */
            size_t z;uint32_t next;
            if(!mode&&p<length&&(!modes||modes[p]==mode)&&
               !decode(text+p,length-p,&z,&next)&&next==0xfe0e)continue;
            const char *candidate=language?language_label(key,locale):cldr(key,english);
            if(candidate){label=candidate;*matched=p;}
        }
    }
    return label;
}
int reloq_unicode_is_default_emoji(uint32_t cp)
{
    if(!cp || cp>0x10ffffu || (cp>=0xd800u && cp<=0xdfffu))return 0;
    return emoji_presentation(cp) || (cp>=0x1f1e6 && cp<=0x1f1ff);
}
int reloq_unicode_is_emoji(uint32_t cp)
{
    if(!cp || cp>0x10ffffu || (cp>=0xd800u && cp<=0xdfffu))return 0;
    if(reloq_unicode_is_default_emoji(cp))return 1;
    unsigned char text[4];size_t length=encode(text,cp),matched=0;
    return emoji_label(text,length,NULL,0,cp,1,0,0,1,&matched)!=NULL && matched==length;
}
static int language_unknown(struct buffer *b,uint32_t c,int locale)
{
    static const char *const prefix[]={"Unicode U más","Unicode U plus","Unicode U più","统一码 U 加","Unicode U mais","ユニコード U プラス","Unicode U plus","유니코드 U 플러스","Γιούνικοντ U συν","Unicode U més"};
    if(say(b,(unsigned)locale<COUNT(prefix)?prefix[locale]:"Unicode U plus"))return -1;
    char hex[16];snprintf(hex,sizeof hex,"%04X",c);
    for(size_t i=0;hex[i];++i)if(add(b,hex+i,1)||add(b," ",1))return -1;
    return 0;
}

struct unicode_url_cache {size_t begin,end;int valid,matched;};
static int url_token_char(unsigned char c)
{
    return c>32&&c<127&&!strchr("()[]{}<>\"'`",c);
}
/* Keep the native URL grammar intact before Mandarin symbol expansion.
 * Cache a token at a time, so a long address with many slashes stays linear. */
static int unicode_url_character(const unsigned char *text,size_t length,size_t at,
                                 struct unicode_url_cache *cache)
{
    if(cache->valid&&at>=cache->begin&&at<cache->end)return cache->matched;
    size_t begin=at,end=at;
    while(begin&&url_token_char(text[begin-1]))--begin;
    while(end<length&&url_token_char(text[end]))++end;
    size_t n=end-begin;
    cache->begin=begin;cache->end=end;cache->valid=1;
    cache->matched=(n>=7&&!memcmp(text+begin,"http://",7))||
                   (n>=8&&!memcmp(text+begin,"https://",8))||
                   (n>=4&&!memcmp(text+begin,"www.",4));
    return cache->matched;
}
static int language_owns(uint32_t c,int language)
{
    int family=language>>16;
    if(family==18){
        if(c==0x384||c==0x385)return 1;
        size_t lo=0,hi=COUNT(multi_greek_native);
        while(lo<hi){size_t m=lo+(hi-lo)/2;if(multi_greek_native[m]<c)lo=m+1;else hi=m;}
        return lo<COUNT(multi_greek_native)&&multi_greek_native[lo]==c;
    }
    if(family!=6&&family!=8&&family!=10)return 0;
    if((c>=0x3400&&c<=0x9fff)||(c>=0xf900&&c<=0xfaff)||(c>=0x3000&&c<=0x303f)||(c>=0xff01&&c<=0xffef))return 1;
    if(family==8)return(c>=0x3041&&c<=0x3096)||(c>=0x3099&&c<=0x30ff)||(c>=0x31f0&&c<=0x31ff);
    if(family==10)return(c>=0x1100&&c<=0x11ff)||(c>=0x3130&&c<=0x318f)||(c>=0xac00&&c<=0xd7a3);
    return 0;
}
static int reading(struct buffer *b,const struct reloq_character_extension *r)
{
    if(r->base&&(add(b," `ts2 ",6)||scalar(b,r->base)||add(b," `ts0 ",6)))return -1;
    for(size_t k=0;k<r->count;++k)if(say(b,r->accents[k]))return -1;
    return 0;
}
static int repeat_symbol(uint32_t c)
{
    static const struct {uint32_t first,last;} ranges[]={
#include "reloq_symbol_ranges.inc"
    };
    size_t lo=0,hi=COUNT(ranges);
    while(lo<hi){size_t m=lo+(hi-lo)/2;
        if(ranges[m].last<c)lo=m+1;else hi=m;}
    return c!='`'&&lo<COUNT(ranges)&&ranges[lo].first<=c;
}
/* Evaluate the original utterance once. Never infer standalone status
 * from just the suffix, the current language run or a generated label. */
static int symbols_only(const unsigned char *s,size_t n,const unsigned char *modes)
{
    for(size_t p=0;p<n;) {
        size_t z;uint32_t c;
        if((modes&&modes[p])||decode(s+p,n-p,&z,&c))return 0;
        p+=z;
        if(c>='0'&&c<='9') {
            if(p<n&&!decode(s+p,n-p,&z,&c)&&c==0xfe0f)p+=z;
            if(p==n||decode(s+p,n-p,&z,&c)||c!=0x20e3)return 0;
            p+=z;
        } else if(!spelling_space(c)&&c!=0x200d&&c!=0xfe0e&&c!=0xfe0f&&c!=0x20e3&&
                  !(c>=0xe0020&&c<=0xe007f)&&!repeat_symbol(c))return 0;
    }
    return 1;
}
static int continues_unit(const unsigned char *s,size_t n,size_t p)
{
    size_t z;uint32_t cp;
    if(p>=n||s[p]<128||decode(s+p,n-p,&z,&cp))return 0;
    return cp==0xfe0e||cp==0xfe0f||cp==0x200d||cp==0x20e3||
        (cp>=0x300&&cp<=0x36f)||(cp>=0x1f3fb&&cp<=0x1f3ff)||
        (cp>=0xe0020&&cp<=0xe007f);
}
/* Match the exact bytes of the already resolved longest emoji or
 * scalar. Spaces and tabs are allowed between units, newlines are not. */
static size_t identical_units(const unsigned char *s,size_t n,const unsigned char *modes,
                              size_t at,size_t end,size_t *after)
{
    size_t width=end-at,count=1;
    while(end<n) {
        size_t p=end;
        while(p<n&&(s[p]==' '||s[p]=='\t')&&(!modes||!modes[p]))++p;
        if(n-p<width||memcmp(s+at,s+p,width)||(modes&&memchr(modes+p,1,width))||
           continues_unit(s,n,p+width))break;
        end=p+width;++count;
    }
    *after=end;return count;
}
/* Speech clients can supply their own symbol names. Mode zero leaves the
 * entire native path intact. A custom list is literal, without separators,
 * ranges or escapes. Never substitute keyboard characters inside an emoji. */
static int phrase_mark(uint32_t c)
{
    if(c>=0xff01 && c<=0xff5e)c-=0xfee0;
    return (c<128 && strchr(".,;:?!",(int)c)) || c==0x3001 || c==0x3002 ||
        c==0x2026 || c==0x37e || c==0x61f || c==0x60c || c==0x61b;
}

/* Preserve the original scalar for its name. A boundary sent to a
 * Western text backend must also be representable in its alphabet. */
static uint32_t boundary_scalar(uint32_t c,int language)
{
    if(language && language_owns(c,language))return c;
    if(c>=0xff01 && c<=0xff5e)return c-0xfee0;
    switch(c) {
    case 0x3001:case 0x60c:return ',';
    case 0x3002:return '.';
    case 0x37e:case 0x61f:return '?';
    case 0x61b:return ';';
    default:return c;
    }
}

static int selected_mark(uint32_t c,const struct reloq_repeat_options *opts)
{
    switch(opts->punctuation) {
    case 2:
        if(c>=0xff01 && c<=0xff5e)c-=0xfee0;
        return (c<128 && strchr("#$%&+<=>@",(int)c)) || (c>=0xa2 && c<=0xa5)
            || (c>=0x20a0 && c<=0x20cf) || c==0xb0 || c==0xb1 || c==0xd7 || c==0xf7;
    case 3: return !phrase_mark(c);
    case 4: return 1;
    case 5:
        if(opts->custom_punctuation)
            for(const uint32_t *p=opts->custom_punctuation;*p;++p)
                if(*p==c)return 1;
        break;
    }
    return 0;
}

/* Naming a colon or filtering the dots in a.m. and p.m. can hide a
 * time from English date recognition after a list of days. In
 * British English the character command can even end the current input
 * segment before the minutes arrive. Recognize this case while we still
 * have the original text, without inspecting any spoken character name. */
static int filtered_clock_after_comma(const unsigned char *s,size_t n,size_t at,
    const unsigned char *modes,const struct reloq_repeat_options *opts)
{
    size_t before=nr_left(s,at);
    if(before==at || before<2 || s[before-1]!=',' || !nr_digit(s[before-2]))return 0;
    unsigned hour=s[at]-'0';
    size_t i=at+1;
    if(i<n && nr_digit(s[i]))hour=hour*10+s[i++]-'0';
    if(hour>24 || i==n)return 0;
    if(s[i]==':') {
        if(!selected_mark(':',opts) || n-i<3 || !nr_digit(s[i+1]) || s[i+1]>'5' ||
           !nr_digit(s[i+2]) || (n-i>3 && nr_digit(s[i+3])))return 0;
        i+=3;
    } else {
        size_t meridiem=nr_right(s,n,i);
        if(hour>12 || meridiem==i)return 0;
        i=meridiem;
        if(n-i<3 || (s[i]!='a' && s[i]!='A' && s[i]!='p' && s[i]!='P') ||
           s[i+1]!='.' || (s[i+2]!='m' && s[i+2]!='M'))return 0;
        i+=3;
        if(i<n && spelling_word_character(s[i]))return 0;
    }
    return !modes || !memchr(modes+before-1,1,i-before+1);
}

/* Return the real boundary to the language after its spoken name.
 * This keeps native pauses, timing overrides, pitch and explicit breaks
 * together. Never turn word connectors and decimal points into breaks. */
static int keep_mark(const unsigned char *text,size_t length,size_t begin,size_t end,uint32_t c,int spoken)
{
    uint32_t a=0,z=0;size_t at,n;
    if(begin&&!preceding_scalar(text,begin,&at,&a))return 0;
    if(end<length&&decode(text+end,length-end,&n,&z))return 0;
    int digits=a>='0'&&a<='9'&&z>='0'&&z<='9';
    if(digits&&(c=='.'||c==','||c==':'||c=='-'))return !spoken;
    if(c=='('||c==')'||c==0xff08||c==0xff09||c==0x2013||c==0x2014)return 1;
    if(c=='-'&&(spelling_space(a)||spelling_space(z)||z=='-'))return 1;
    if(phrase_mark(c)) {
        if(spoken && z==c)return 0;
        if(c=='.' && z && spelling_word_character(a) && spelling_word_character(z))return 0;
        return begin!=0 || spoken;
    }
    return !spoken && (c=='\''||c==0x2019||c=='-'||c==0x2010||c==0x2011) &&
        spelling_word_character(a) && spelling_word_character(z);
}

static int admit_into(const unsigned char *text,size_t length,
    const unsigned char *modes,int english,int language,int tags,unsigned protected_v,
    struct reloq_repeat_options repeats,struct buffer *destination,size_t *offsets)
{
    struct buffer b=*destination;int rc=-1,native_run=0,source_spelling=0;
    struct unicode_url_cache url={0};
    int dialect=language?language:english?0x10000:0x40000;
    int standalone=(repeats.symbols||repeats.emoji)&&!repeats.in_context&&symbols_only(text,length,modes);
    size_t skip_repeats=0,number_end=0,literal_end=0;
    int locale=language?reloq_character_locale(language):-1;
    for(size_t i=0;i<length;) {
        uint32_t c;size_t n,begin=i,old;
        if(decode(text+i,length-i,&n,&c))goto fail;
        int mode=modes?modes[i]:0;size_t end=i+n;
        /* Keep literal Catalan tags in spelling mode. For example, .1a
         * in a phonetic group is not punctuation and a feminine ordinal.
         * Only ASCII can form a native phonetic group. Stop an incomplete
         * one at the next word or command, even in a long input buffer. */
        if(language==0x140000) {
            if(c=='`'&&!mode) {
                size_t back=i;while(back&&text[back-1]=='\\')--back;
                struct reloq_inline_tag t=reloq_inline_tag_read(text+i,length-i,0);
                if(!tags||((i-back)&1))literal_end=i+t.length;
                if(t.kind==RELOQ_TAG_SPR) {
                    for(size_t j=i+2;j<i+t.length;++j)
                        if(text[j]>=128){literal_end=i+t.length;break;}
                } else if(!t.length&&i+1<length&&text[i+1]=='[') {
                    literal_end=i+2;
                    while(literal_end<length&&text[literal_end]>32&&
                          text[literal_end]!='`'&&text[literal_end]!='[')++literal_end;
                }
            }
            if(i<literal_end)mode=1;
        }
        /* A caller's spelling command is independent of the UTF-8 API's
           character flag. Generated Greek names must be words in either
           route, rather than spelling the letters of their own name. */
        if(tags&&!mode&&c=='`') {
            size_t back=i;while(back&&text[back-1]=='\\')--back;
            if(!((i-back)&1)) {
                struct reloq_inline_tag t=reloq_inline_tag_read(text+i,length-i,0);
                if(t.kind==RELOQ_TAG_SPELL)source_spelling=t.value;
                if(t.length)skip_repeats=i+t.length;
                /* The Korean romanizer otherwise joins a pause annotation to
                 * the preceding Hangul word. ECI callers may queue the pause
                 * in a separate AddText without a separating space; keep its
                 * meaning identical to an explicitly separated command. */
                if(language==0xa0000&&i&&t.kind==RELOQ_TAG_PAUSE) {
                    size_t previous=i-1,z;uint32_t before;
                    while(previous&&(text[previous]&0xc0)==0x80)--previous;
                    if(!decode(text+previous,i-previous,&z,&before)&&z==i-previous&&
                       ((before>=0x1100&&before<=0x11ff)||
                        (before>=0x3130&&before<=0x318f)||
                        (before>=0xac00&&before<=0xd7a3))&&add(&b," ",1)) {
                        rc=-2;goto fail;
                    }
                }
                /* The Mandarin English bank needs a word boundary before a
                 * positive pause at the end of a sentence. Some ECI clients
                 * supply the command in a separate AddText call without a
                 * separating space; otherwise the native parser drops it. */
                if(language==0x60000&&i&&t.kind==RELOQ_TAG_PAUSE&&t.value>0) {
                    size_t previous=i-1,z;uint32_t before,after=0;
                    while(previous&&(text[previous]&0xc0)==0x80)--previous;
                    int latin=!decode(text+previous,i-previous,&z,&before)&&z==i-previous&&
                        ((before>='A'&&before<='Z')||(before>='a'&&before<='z')||
                         (before>='0'&&before<='9')||
                         (before>=0xc0&&before<=0xff&&before!=0xd7&&before!=0xf7));
                    size_t following=i+t.length;
                    int final=following==length;
                    if(following<length&&!decode(text+following,length-following,&z,&after))
                        final=after=='.'||after=='?'||after=='!'||
                              after==0x3002||after==0xff01||after==0xff1f;
                    if(latin&&final&&add(&b," ",1)){rc=-2;goto fail;}
                }
            }
        }
        /* Preserve tag payloads and spelling. Decide only once per run,
         * even for a rejected run, to avoid quadratic rescans of long IDs. */
        if(repeats.number_reading && i>=number_end) {
            if(c=='`' && i+1<length && text[i+1]=='[')
                number_end=i+reloq_inline_tag_read(text+i,length-i,0).length;
            if(nr_digit(text[i]) && i>=skip_repeats && !source_spelling && !mode &&
               (!i||!nr_digit(text[i-1]))) {
                struct nr_run run=nr_read(text,length,i,modes,dialect,
                    repeats.number_reading,repeats.digit_threshold);
                number_end=run.end;
                if(run.split) {
                    if(native_run && add(&b," `ts0 ",6)){rc=-2;goto fail;}
                    native_run=0;
                    for(size_t p=i;p<run.end;++p) {
                        offsets[p]=b.n;
                        if(!nr_digit(text[p]))continue;
                        if(p!=i && add(&b," ",1)){rc=-2;goto fail;}
                        if(run.phone && text[p]=='1') {
                            if(add(&b,"幺",3)){rc=-2;goto fail;}
                        } else if(add(&b,text+p,1)){rc=-2;goto fail;}
                    }
                    offsets[run.end]=b.n;i=run.end;continue;
                }
            }
        }
        /* Start an ordinary text run before the hour. Map the source
         * index to the start of the command, as for a spelled character.
         * The existing punctuation path owns the mark and its pause. */
        if((dialect>>16)==1 && repeats.punctuation && !mode && !source_spelling &&
           !native_run && i>=skip_repeats && nr_digit(text[i]) &&
           filtered_clock_after_comma(text,length,i,modes,&repeats)) {
            offsets[i]=b.n;
            if(add(&b,"`ts0 ",5) || add(&b,text+i,1)){rc=-2;goto fail;}
            offsets[++i]=b.n;
            continue;
        }
        /* Canonical base+accent composition spans ECI fragment boundaries. */
        while(end<length&&(!modes||modes[end]==mode)) {
            uint32_t mark;size_t z;if(decode(text+end,length-end,&z,&mark))goto fail;
            uint32_t merged=reloq_unicode_compose(c,mark);if(!merged)break;c=merged;end+=z;
        }
        /* Aragonese uses the distinct full name for a letter read alone,
         * but a short "ve" inside a spelled sequence. */
        if(language==0x130000&&(c=='v'||c=='V')&&
           (mode||source_spelling||!(protected_v&(c=='v'?1u:2u)))&&
           aragonese_single_v(text,length,modes,begin,end,source_spelling)) {
            old=b.n;
            if((native_run||source_spelling)&&add(&b," `ts0 ",6)){rc=-2;goto fail;}
            native_run=0;
            if(say(&b,"ve baixa")||(source_spelling&&
               add(&b,source_spelling==1?" `ts1 ":" `ts2 ",6))){rc=-2;goto fail;}
            offsets[begin]=old;for(size_t j=begin+1;j<end;++j)offsets[j]=b.n;
            offsets[end]=b.n;i=end;continue;
        }
        /* Keep the existing US-English Unicode reading of numeric ranges. */
        if(english==1&&!mode&&!source_spelling&&(c==0x2013||c==0x2014)&&
           ascii_number_range(text,length,begin,end) &&
           (!repeats.punctuation || !selected_mark(c,&repeats)))c='-';
        {
            size_t matched=0;
            const char *label=emoji_label(text,length,modes,begin,c,mode,
                language,locale,english,&matched);
            /* Match the whole emoji before repeat counting, including joins,
             * skin tones, keycaps and flags. In character mode emoji_label
             * also names plain text symbols. Keep those text forms readable. */
            if(repeats.skip_emoji && begin>=skip_repeats &&
               ((label && (matched>end || emoji_presentation(c))) ||
                (!label && reloq_unicode_is_default_emoji(c)))) {
                if(native_run && add(&b," `ts0 ",6)){rc=-2;goto fail;}
                native_run=0;
                if(b.n && b.p[b.n-1]!=' ' && add(&b," ",1)){rc=-2;goto fail;}
                if(matched>end)end=matched;
                for(size_t j=begin;j<=end;++j)offsets[j]=b.n;
                i=end;continue;
            }
            if(repeats.punctuation && !label && !mode && !source_spelling &&
               begin>=skip_repeats && (repeat_symbol(c)||c==96) &&
               !reloq_unicode_is_default_emoji(c) && !continues_unit(text,length,end)) {
                int speak=selected_mark(c,&repeats);
                size_t copies=1;
                if(speak && repeats.symbols)
                    copies=identical_units(text,length,modes,begin,end,&end);
                old=b.n;
                if(native_run && add(&b," `ts0 ",6)){rc=-2;goto fail;}
                native_run=0;
                int keep=keep_mark(text,length,begin,end,c,speak);
                if(speak) {
                    if(copies>1) {
                        char number[3*sizeof(size_t)+2];
                        snprintf(number,sizeof number,"%zu",copies);
                        if(say(&b,number)){rc=-2;goto fail;}
                    }
                    /* Reuse the exact single-character path, including native
                     * pronunciations, language extensions and fallback names.
                     * Only one scalar can enter here. Its explicit spelling
                     * mode and zero options rule out another expansion. */
                    char name_buffer[NAME_CAPACITY];
                    if(c>=0x3000 && language_owns(c,language) &&
                       (phrase_mark(c)||c==0xff08||c==0xff09) &&
                       !reloq_character_native_available_language(c,language) &&
                       reloq_unicode_symbol_name(c,dialect,name_buffer,sizeof name_buffer)) {
                        /* The CJK analyzers treat these wide marks as breaks
                         * even in spelling mode. Use their existing local
                         * character names and leave exactly one break. */
                        if(say(&b,name_buffer)){rc=-2;goto fail;}
                    } else {
                        unsigned char character[4],spell[4]={1,1,1,1};
                        size_t positions[5],size=encode(character,c);
                        int result=admit_into(character,size,spell,english,language,tags,0,
                            (struct reloq_repeat_options){0},&b,positions);
                        if(result){rc=result;goto fail;}
                    }
                    if(keep && scalar(&b,boundary_scalar(c,language))){rc=-2;goto fail;}
                } else if(keep) {
                    if(scalar(&b,boundary_scalar(c,language))){rc=-2;goto fail;}
                } else if(b.n && b.p[b.n-1]!=' ' && add(&b," ",1)){rc=-2;goto fail;}
                offsets[begin]=old;
                for(size_t j=begin+1;j<=end;++j)offsets[j]=b.n;
                i=end;continue;
            }
            /* Resolve a name before counting. Emoji use the exact CLDR
             * candidate selected above, including presentation and joins.
             * A plain symbol needs a spoken grammar rule or an entire
             * utterance made of symbols. Keep the original offsets. */
            if(!mode&&!source_spelling&&begin>=skip_repeats&&
               ((label&&repeats.emoji)||(!label&&(repeats.symbols||repeats.emoji)&&repeat_symbol(c)))) {
                size_t unit=label?matched:end,after;
                if(!continues_unit(text,length,unit)) {
                    size_t copies=identical_units(text,length,modes,begin,unit,&after);
                    if(copies>1) {
                        skip_repeats=after;
                        int use=label!=NULL;
                        char name_buffer[NAME_CAPACITY];
                        if(!label) {
                            int named=repeats.symbols&&repeats.named&&
                                !unicode_url_character(text,length,begin,&url)&&
                                repeats.named(dialect,text,length,begin,after,c);
                            int as_emoji=!named&&standalone&&reloq_unicode_is_emoji(c)&&
                                c!=0x203c&&c!=0x2049;
                            use=(named||(standalone&&(as_emoji?repeats.emoji:repeats.symbols)))&&
                                reloq_unicode_symbol_name(c,dialect,name_buffer,sizeof name_buffer);
                        }
                        if(use) {
                            char number[3*sizeof(size_t)+2];
                            snprintf(number,sizeof number,"%zu",copies);
                            if(native_run&&add(&b," `ts0 ",6)){rc=-2;goto fail;}
                            native_run=0;old=b.n;
                            if(say(&b,number)||say(&b,label?label:name_buffer)){rc=-2;goto fail;}
                            offsets[begin]=old;
                            for(size_t j=begin+1;j<=after;++j)offsets[j]=b.n;
                            i=after;continue;
                        }
                    }
                }
            }
            if(label) {
                old=b.n;
                if((native_run||source_spelling)&&add(&b," `ts0 ",6)){rc=-2;goto fail;}
                native_run=0;
                if(say(&b,label)||(source_spelling&&add(&b,source_spelling==1?" `ts1 ":" `ts2 ",6))){rc=-2;goto fail;}
                offsets[begin]=old;
                for(size_t j=begin+1;j<matched;++j)offsets[j]=b.n;
                offsets[matched]=b.n;i=matched;continue;
            }
        }
        /* Keep the middle dot of Catalan Ŀ/ŀ when converting to the
         * Western alphabet. Generic Latin folding would turn ŀl into ll. */
        int dotted_l=language==0x140000&&(c==0x13f||c==0x140);
        if(dotted_l)c=c==0x13f?'L':'l';
        /* Only route scalars actually named by the Catalan spelling
         * frontend. Preserve CLDR sequences such as the keycap emoji. */
        if(language==0x140000&&mode&&c!=96&&reloq_ca_character_name(c)&&
           !(c<128&&strchr("0123456789#*",(int)c)&&end<length)) {
            old=b.n;
            if(!native_run&&add(&b," `ts2 ",6)){rc=-2;goto fail;}
            native_run=1;
            if(scalar(&b,c)||(dotted_l&&scalar(&b,183))){rc=-2;goto fail;}
            offsets[begin]=old;for(size_t j=begin+1;j<end;++j)offsets[j]=b.n;
            offsets[end]=b.n;i=end;continue;
        }
        {
            /* Foreign Greek letters use their alphabet names in continuous
             * text as well as in explicit spelling. Native Greek remains
             * untouched and is still read by its own language rules. */
            const char *greek=(c==0xb5||c>=0x370)&&(!language||!language_owns(c,language))?
                greek_label(c,language?locale:255):NULL;
            if(greek) {
                char native_name[NAME_CAPACITY];
                if(!language&&!english)greek=name(c,native_name,0);
                if(!greek)goto fail;
                old=b.n;
                if((native_run||source_spelling)&&add(&b," `ts0 ",6)){rc=-2;goto fail;}
                native_run=0;
                if(say(&b,greek) ||
                   (source_spelling&&add(&b,source_spelling==1?" `ts1 ":" `ts2 ",6))){rc=-2;goto fail;}
                offsets[begin]=old;
                for(size_t j=begin+1;j<end;++j)offsets[j]=b.n;
                offsets[end]=b.n;i=end;continue;
            }
        }
        if(language&&(english==2||english==3)) {
            const char *label=NULL;size_t matched=0;
            if(mode&&(!cp1252(c)||c<=32||(c<128&&strchr("0123456789#*",(int)c)))){
                char key[160];size_t used=0,p=i;
                if(end>i+n){used=encode((unsigned char *)key,c);key[used]=0;p=end;
                    label=language_label(key,locale);if(label)matched=end;}
                while(p<length&&p-i<sizeof key-5&&(!modes||modes[p]==mode)){
                    size_t z;uint32_t next;if(decode(text+p,length-p,&z,&next))break;
                    if(!next){if(used)break;key[0]=0;p+=z;label=language_label(key,locale);if(label)matched=p;break;}
                    if(next!=0xfe0f){memcpy(key+used,text+p,z);used+=z;}
                    key[used]=0;p+=z;const char *candidate=used?language_label(key,locale):NULL;
                    if(candidate){label=candidate;matched=p;}
                }
            }
            if(!mode&&c<128&&strchr("0123456789#*",(int)c)&&end<length){
                size_t p=end,z;uint32_t next;
                if(!decode(text+p,length-p,&z,&next)&&next==0xfe0f)p+=z;
                if(p<length&&!decode(text+p,length-p,&z,&next)&&next==0x20e3){end=p+z;c=' ';}
            }
            const char *symbol=NULL;
            int is_url=!mode&&c<128&&(language==0x60000||language==0x60001)&&
                strchr("/\\_~@|",(int)c)&&unicode_url_character(text,length,begin,&url);
            if(!mode&&!is_url&&(language==0x60000||language==0x60001)) {
                int traditional=language==0x60001;
                switch(c) {
                case '<': case 0xff1c:
                    symbol=traditional?u8"小於":u8"小于";break;
                case '>': case 0xff1e:
                    symbol=traditional?u8"大於":u8"大于";break;
                case '\\': case 0xff3c:
                    symbol=traditional?u8"反斜線":u8"反斜杠";break;
                case '/': case 0xff0f:
                    symbol=traditional?u8"斜線":u8"斜杠";break;
                case '_': case 0xff3f:
                    symbol=traditional?u8"底線":u8"下划线";break;
                case '|': case 0xff5c:
                    symbol=traditional?u8"豎線":u8"竖线";break;
                case '~': case 0xff5e:
                    symbol=traditional?u8"波浪號":u8"波浪号";break;
                }
            }
            if(symbol) {
                old=b.n;
                if(say(&b,symbol)){rc=-2;goto fail;}
                offsets[begin]=old;offsets[end]=b.n;i=end;continue;
            }
            int native=c>32&&!(c>=0x7f&&c<=0x9f)&&(cp1252(c)||language_owns(c,language));
            struct reloq_character_extension extension={0};int terminal=0;
            const struct unicode_latin *l=latin(c);
            if(mode&&cp1252(c)&&!reloq_character_native_available_language(c,language)){
                native=0;
                if(!label){char key[5]={0};encode((unsigned char *)key,c);
                    label=language_label(key,locale);if(label)matched=end;}
            }
            if(mode&&!reloq_character_native_available_language(c,language)){
                terminal=reloq_character_extension_read(c,language,&extension);
                if(terminal<0){rc=-2;goto fail;}
                if(terminal)native=0;
            }
            if(mode&&(c=='`'||c=='\\')){
                native=0;terminal=0;
                char key[2]={(char)c,0};label=language==0x140000?reloq_ca_character_name(c):locale==255?(c=='`'?"backquote":"backslash"):language_label(key,locale);
                matched=end;
            }
            int raw=mode&&native&&(!label||matched<=end)&&!terminal;
            if(native_run&&!raw){if(add(&b," `ts0 ",6)){rc=-2;goto fail;}native_run=0;}
            old=b.n;
            if(raw){
                if(!native_run&&add(&b," `ts2 ",6)){rc=-2;goto fail;}native_run=1;
                if(scalar(&b,c)){rc=-2;goto fail;}
            } else if(mode){
                if(label&&(!terminal||matched>end)){
                    if(say(&b,label)){rc=-2;goto fail;}end=matched;
                } else if(terminal){if(reading(&b,&extension)){rc=-2;goto fail;}}
                else {char temporary[NAME_CAPACITY];const char *s=language_name(c,locale,temporary);
                    if(s?say(&b,s):language_unknown(&b,c,locale)){rc=-2;goto fail;}}
            } else {
                int failed=0;
                /* The original CJK symbol table calls @ a mail/address
                   mark. Use the standard Chinese reading in prose. */
                if(c=='@'&&!is_url&&(language==0x60000||language==0x60001)) {
                    failed=add(&b,"at",2);
                    if(!failed){offsets[begin]=old;offsets[end]=b.n;i=end;continue;}
                }
                if((c<32&&c!=9&&c!=10&&c!=13)||(c>=0x7f&&c<=0x9f)||
                   c==0x1680||(c>=0x2000&&c<=0x200a)||c==0x2028||c==0x2029||
                   c==0x202f||c==0x205f||c==0x3000)c=' ';
                if(c==0x2010||c==0x2011||c==0x2212)c='-';
                if(c==0xfe0e||c==0xfe0f||c==0x200b||c==0x200c||c==0x200d||c==0x2060||c==0xfeff){}
                else if(c=='`'&&!tags)failed=add(&b," ` ",3);
                else if(dotted_l)failed=scalar(&b,c)||scalar(&b,183);
                else if(cp1252(c)||language_owns(c,language))failed=scalar(&b,c);
                else if(english==3&&!(c>=0x1f000&&c<=0x1faff))failed=scalar(&b,c);
                else if(l)failed=add(&b,STR(l->fold),strlen(STR(l->fold)));
                else {
                    size_t lo=0,hi=COUNT(unicode_compat);
                    while(lo<hi){size_t m=lo+(hi-lo)/2;if(unicode_compat[m].cp<c)lo=m+1;else hi=m;}
                    if(lo<COUNT(unicode_compat)&&unicode_compat[lo].cp==c)failed=add(&b,STR(unicode_compat[lo].fold),strlen(STR(unicode_compat[lo].fold)));
                    else failed=add(&b," ",1);
                }
                if(failed){rc=-2;goto fail;}
            }
            offsets[begin]=old;for(size_t j=begin+1;j<end;++j)offsets[j]=b.n;
            offsets[end]=b.n;i=end;continue;
        }
        if(english==2||english==3) {
            /* New western modules own their character names and spelling
             * through the native character mode. Never inject German or
             * English phonemes into another language. Compose accents
             * and retain the same source-boundary map as the other paths. */
            if(native_run&&!mode) {
                if(add(&b," `ts0 ",6)){rc=-2;goto fail;}
                native_run=0;
            }
            old=b.n;
            if(mode&&!native_run) {
                if(add(&b," `ts2 ",6)){rc=-2;goto fail;}
                native_run=1;
            }
            if((c<32&&c!=9&&c!=10&&c!=13)||(c>=0x7f&&c<=0x9f)||
               c==0x1680||(c>=0x2000&&c<=0x200a)||c==0x2028||c==0x2029||
               c==0x202f||c==0x205f||c==0x3000)c=' ';
            if(c==0x2010||c==0x2011||c==0x2212)c='-';
            const struct unicode_latin *l=latin(c);
            /* Separate a literal user backtick from any following tag
             * letters before native character-mode annotations are added.
             * The renderer may then accept those internal annotations. */
            int failed=c=='`'&&!tags?add(&b," ` ",3):(english==3||cp1252(c))?scalar(&b,c):l?
                add(&b,STR(l->fold),strlen(STR(l->fold))):add(&b," ",1);
            if(failed){rc=-2;goto fail;}
            offsets[begin]=old;
            for(size_t j=begin+1;j<end;++j)offsets[j]=b.n;
            offsets[end]=b.n;i=end;continue;
        }
        const char *label=NULL;size_t matched=0;
        if(mode) {
            char key[160];size_t used=0,p=i;
            /* Match names against the composed prefix too. Otherwise a
             * named bare kana (ka) wins over ka+dakuten even though c has
             * already been composed to ga. The consumed mark must not be
             * discarded by that shorter match. */
            if(end>i+n) {
                used=encode((unsigned char *)key,c);key[used]=0;p=end;
                label=cldr(key,english);
                if(label)matched=end;
            }
            while(p<length&&p-i<sizeof key-5&&(!modes||modes[p]==mode)) {
                size_t z;uint32_t next;if(decode(text+p,length-p,&z,&next))break;
                if(next!=0xfe0f){memcpy(key+used,text+p,z);used+=z;}
                key[used]=0;p+=z;
                const char *candidate=used?cldr(key,english):NULL;
                if(candidate){label=candidate;matched=p;}
            }
        }
        /* A keycap is one silent symbol in running text, including its digit. */
        if(!mode&&strchr("0123456789#*",(int)c)&&c<128&&end<length) {
            size_t p=end,z;uint32_t next;
            if(!decode(text+p,length-p,&z,&next)&&next==0xfe0f)p+=z;
            if(p<length&&!decode(text+p,length-p,&z,&next)&&next==0x20e3) {
                end=p+z;c=' ';
            }
        }
        struct reloq_character_reading native_reading;
        int native=mode&&(!label||matched<=end)&&
            reloq_character_read_native(c,english,&native_reading)==1;
        /* Native character rules own their names, including underscore. */
        int raw=mode&&!english&&c!='`'&&(!label||matched<=end)&&
            reloq_character_native_available(c,0);
        if(native_run&&!raw) {
            if(add(&b," `ts0 ",6)){rc=-2;goto fail;}
            native_run=0;
        }
        old=b.n;
        if(raw) {
            /* Preserve original character-run context. Literal backticks
             * and Unicode extensions remain on the escaped/name paths. */
            if(!native_run&&add(&b," `ts2 ",6)){rc=-2;goto fail;}
            native_run=1;
            if(scalar(&b,c)){rc=-2;goto fail;}
        } else if(label&&!native){if(say(&b,label)){rc=-2;goto fail;}end=matched;}
        else if(one(&b,c,mode,english,tags)){rc=-2;goto fail;}
        offsets[begin]=old;
        for(size_t j=begin+1;j<end;++j)offsets[j]=b.n;
        offsets[end]=b.n;i=end;
    }
    if(native_run&&add(&b," `ts0 ",6)){rc=-2;goto fail;}
    if(add(&b,"",0)){rc=-2;goto fail;}
    offsets[length]=b.n;*destination=b;return 0;
fail:*destination=b;return rc;
}

static int unicode_admit(const unsigned char *text,size_t length,
    const unsigned char *modes,int english,int language,int tags,unsigned protected_v,
    struct reloq_repeat_options repeats,unsigned char **output,
    size_t *written,size_t **map)
{
    if(!text||!output||!written||!map||length>SIZE_MAX/sizeof(size_t)-1)return -1;
    size_t *offsets=malloc((length+1)*sizeof *offsets);if(!offsets)return -2;
    struct buffer b={0};
    int rc=admit_into(text,length,modes,english,language,tags,protected_v,repeats,&b,offsets);
    if(rc){free(offsets);free(b.p);return rc;}
    *output=b.p;*written=b.n;*map=offsets;return 0;
}
int reloq_unicode_admit(const unsigned char *text,size_t length,
    const unsigned char *modes,int english,int tags,unsigned char **output,
    size_t *written,size_t **map)
{
    return unicode_admit(text,length,modes,english,0,tags,0,(struct reloq_repeat_options){0},output,written,map);
}
int reloq_unicode_admit_repeats(const unsigned char *text,size_t length,
    const unsigned char *modes,int language,int tags,unsigned protected_v,
    struct reloq_repeat_options repeats,unsigned char **output,size_t *written,size_t **map)
{
    if(language==0x40000||language==0x10000)
        return unicode_admit(text,length,modes,language==0x10000,0,tags,0,repeats,output,written,map);
    if(reloq_character_locale(language)<0)return -1;
    int family=language>>16,policy=family==6||family==8||family==10||family==18?3:2;
    return unicode_admit(text,length,modes,policy,language,tags,protected_v,repeats,output,written,map);
}
int reloq_unicode_admit_language_masked(const unsigned char *text,size_t length,
    const unsigned char *modes,int language,int tags,unsigned protected_v,
    unsigned char **output,size_t *written,size_t **map)
{
    return reloq_unicode_admit_repeats(text,length,modes,language,tags,protected_v,
        (struct reloq_repeat_options){0},output,written,map);
}
int reloq_unicode_admit_language(const unsigned char *text,size_t length,
    const unsigned char *modes,int language,int tags,unsigned char **output,
    size_t *written,size_t **map)
{
    return reloq_unicode_admit_language_masked(text,length,modes,language,tags,0,output,written,map);
}
