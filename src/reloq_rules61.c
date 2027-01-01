#include "reloq_rules61.h"
#include "reloq61.h"
#include "reloq61_german_compounds.h"
#include "reloq_frame_adapter.h"
#include "reloq_german_input.h"
#include "reloq_german_voice_model.h"
#include "reloq_headsize_blend.h"
#include "reloq_german_lexicon.h"
#include "reloq_german_spr.h"
#include "reloq_inline_tags.h"
#include "reloq_english_currency.h"
#include "reloq_character.h"
#include "reloq_cp1252.h"
#include "reloq_utf8.h"
#include "reloq_voice_controls.h"
#include "reloq_voice_filter.h"
#include "reloq_wordseg.h"
#include "reloq_state_names.h"
#include "reloq_eci.h"
#include <limits.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "reloq_inline_word_controls.h"
#include "reloq_pitch_glide.h"

extern const char *ECICALL es_engsynDictLookup(void *,int,const char *);
extern int reloq61_dictionary_context_community(void *);
extern int reloq61_dictionary_context_personal(void *,unsigned char,unsigned char);

static int dash_space(uint32_t c)
{return c==' '||c=='\t'||c=='\r'||c=='\n'||c==0xa0;}
static int dash_word_edge(uint32_t c)
{
    if(c<128)return (c>='A'&&c<='Z')||(c>='a'&&c<='z')||(c>='0'&&c<='9')||
        c=='_'||c=='\''||c=='"'||c=='('||c==')'||c=='['||c==']';
    /* Avoid classifying Unicode punctuation or symbols as word material. */
    return (c>=0xc0&&c<0x2000)||(c>=0x2c00&&c<=0xd7ff)||
        c==0x2018||c==0x2019||c==0x201c||c==0x201d;
}
static int dash_between_words(const unsigned char *text,size_t length,size_t begin,size_t end)
{
    uint32_t left=0,right=0;size_t p=begin;
    while(p){size_t at=p-1;while(at&&(text[at]&0xc0)==0x80)--at;
        size_t next=at;if(reloq_utf8_next(text,p,&next,&left)!=1||next!=p)return 0;
        p=at;
        if(!dash_space(left))break;
        left=0;}
    p=end;
    while(p<length){if(reloq_utf8_next(text,length,&p,&right)!=1)return 0;
        if(!dash_space(right))break;
        right=0;}
    if(!dash_word_edge(left)||!dash_word_edge(right))return 0;
    /* Keep the native handling of numeric ranges such as 2–4. */
    return !(left>='0'&&left<='9'&&right>='0'&&right<='9');
}
/* A dash before whitespace and a number in prose is a sentence
 * separator. Preserve numeric subtraction, a leading minus and -1. */
static int dash_before_number(const unsigned char *text,size_t length,size_t begin,size_t end)
{
    uint32_t right=0,left=0;size_t p=end;
    if(p>=length||reloq_utf8_next(text,length,&p,&right)!=1||!dash_space(right))return 0;
    while(p<length) {
        if(reloq_utf8_next(text,length,&p,&right)!=1)return 0;
        if(!dash_space(right))break;
    }
    if(right<'0'||right>'9')return 0;
    p=begin;
    if(!p)return 0;
    while(p) {
        size_t at=p-1;while(at&&(text[at]&0xc0)==0x80)--at;
        size_t next=at;if(reloq_utf8_next(text,p,&next,&left)!=1||next!=p)return 0;
        p=at;
        if(!dash_space(left))break;
        left=0;
    }
    if((left>='0'&&left<='9')||left=='('||left=='[')return 0;
    return dash_word_edge(left)||left=='.'||left==','||left==':'||left==';'||left=='!'||left=='?';
}

static int sentence_letter(uint32_t c)
{
    if(c<128)return (c>='A'&&c<='Z')||(c>='a'&&c<='z');
    return (c>=0xc0&&c<=0x2af&&c!=0xd7&&c!=0xf7)||
           (c>=0x370&&c<=0x52f)||(c>=0x1e00&&c<=0x1fff)||
           (c>=0x3041&&c<=0x3096)||(c>=0x30a1&&c<=0x30fa)||
           (c>=0x3400&&c<=0x4dbf)||(c>=0x4e00&&c<=0x9fff)||
           (c>=0xac00&&c<=0xd7a3);
}

/* A single isolated letter followed by a full stop is often a complete
 * sentence. The language frontend otherwise treats the dot as an initial.
 * Two spaces preserve that boundary in the native parser. Keep dotted
 * initial sequences, decimals and multi-letter abbreviations intact. */
static int isolated_letter_sentence_space(const unsigned char *text,size_t n,size_t at)
{
    if(at<2||at+1>=n||text[at]!=' '||text[at-1]!='.'||text[at+1]==' ')return 0;
    size_t end_letter=at-1,start=end_letter-1;
    while(start&&(text[start]&0xc0)==0x80)--start;
    size_t p=start;uint32_t letter=0;
    if(reloq_utf8_next(text,end_letter,&p,&letter)!=1||p!=end_letter||!sentence_letter(letter))return 0;
    if(start && text[start-1]!=' '&&text[start-1]!='\t'&&text[start-1]!='\n'&&
       text[start-1]!='('&&text[start-1]!='['&&text[start-1]!='"')return 0;
    size_t previous=start;
    while(previous&&(text[previous-1]==' '||text[previous-1]=='\t'||text[previous-1]=='\n'))--previous;
    if(previous&&text[previous-1]=='.')return 0;
    size_t next=at+1;
    while(next<n&&(text[next]=='"'||text[next]=='('||text[next]=='['))++next;
    p=next;uint32_t following=0;
    if(reloq_utf8_next(text,n,&p,&following)!=1||
       (!sentence_letter(following)&&!(following>='0'&&following<='9')))return 0;
    if(sentence_letter(following)&&p<n&&text[p]=='.')return 0;
    return 1;
}

/* Preserve admitted text until the native sentence frontend sees it. The
 * former word-by-word SPR conversion ran a second, older language analysis
 * and forced every ordinary token through its historical dictionaries. */
static int english_input(const unsigned char *text,size_t length,int tags,int unicode,
    unsigned char **out,size_t **source,size_t *written)
{
    if(length==SIZE_MAX||memchr(text,0,length))return -1;
    unsigned char *bytes=NULL;size_t *map=NULL,n=0,capacity=0;int spelling=0;
    for(size_t at=0;at<length;) {
        size_t begin=at,end=at;uint32_t cp;
        if(reloq_utf8_next(text,length,&end,&cp)!=1)goto invalid;
        unsigned char encoded[8];size_t count=0;
        if(cp<128) {
            if(cp=='`') {
                struct reloq_inline_tag t=reloq_inline_tag_read(text+at,length-at,0);
                if(t.length&&(tags||t.kind==RELOQ_TAG_SPR||t.kind==RELOQ_TAG_PROMINENCE)) {
                    count=t.length;end=at+count;
                    if(t.kind==RELOQ_TAG_SPELL)spelling=t.value;
                }
            }
            if(!count){
                /* An invalid speed command can reach a native divisor.
                 * The Japanese annotation reader can also mistake a rejected
                 * contour for a voice command. Keep the digits as plain text. */
                int invalid_control=cp=='`'&&tags&&
                    ((length-end>=4&&!memcmp(text+end,"vwpm",4))||
                     (length-end>=3&&!memcmp(text+end,"vfc",3)));
                encoded[0]=cp=='`'&&(!tags||invalid_control)?' ':
                    cp=='-'&&!spelling&&dash_before_number(text,length,at,end)?',':(unsigned char)cp;
                count=1;
                if(!spelling&&cp==' '&&isolated_letter_sentence_space(text,length,at))
                    encoded[count++]=' ';
            }
        } else if(cp==0x2013&&!spelling&&dash_between_words(text,length,at,end)) {
            /* The native long-dash rule supplies the pause, including the
             * agreed short-dash behavior, without inserting a spoken word. */
            if(unicode){encoded[0]=0xe2;encoded[1]=0x80;encoded[2]=0x94;count=3;}
            else {encoded[0]=0x97;count=1;}
        } else if(unicode) {
            count=end-at;memcpy(encoded,text+at,count);
        } else if(reloq_german_input_encode(text+at,end-at,encoded,sizeof encoded,&count,NULL)) {
            unsigned char base;
            if(reloq_character_latin_base(cp,&base)!=1)goto invalid;
            encoded[0]=base;count=1;
        }
        if(count>SIZE_MAX-n-1)goto memory;
        if(n+count+1>capacity) {
            size_t cap=capacity?capacity:256;
            while(cap<n+count+1){if(cap>SIZE_MAX/2){cap=n+count+1;break;}cap*=2;}
            if(cap>SIZE_MAX/sizeof *map)goto memory;
            void *p=realloc(bytes,cap);if(!p)goto memory;bytes=p;
            p=realloc(map,cap*sizeof *map);if(!p)goto memory;map=p;capacity=cap;
        }
        const unsigned char *part=cp=='`'&&count>1?text+at:encoded;
        memcpy(bytes+n,part,count);
        for(size_t k=0;k<count;++k)map[n+k]=begin;
        n+=count;at=end;
    }
    if(!bytes) {
        bytes=malloc(1);map=malloc(sizeof *map);
        if(!bytes||!map)goto memory;
    }
    bytes[n]=0;map[n]=length;*out=bytes;*source=map;*written=n;return 0;
memory:free(bytes);free(map);return -2;
invalid:free(bytes);free(map);return -1;
}

/* The shared frontend consumes whole sentences. Remove only presentation
 * controls and discretionary layout breaks before that sentence reaches
 * the native German grammar. Source offsets remain attached to each byte. */
static int german_letter(unsigned char c)
{
    return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||
        (c>=0xc0&&c!=0xd7&&c!=0xf7)||c==0x8c||c==0x9c;
}
static int german_word_byte(unsigned char c)
{return german_letter(c)||(c>='0'&&c<='9')||c=='_'||c=='\'';}

/* German low quotes and guillemets can disrupt native compound and question
 * analysis. Normalize matched quoted passages containing a written hyphenated
 * word or a question mark; leave isolated and explicitly spelled symbols alone. */
static int german_quote_close(unsigned char open,unsigned char close)
{
    switch(open) {
    case 0x84: return close==0x93||close==0x94;
    case 0x93: return close==0x94||close==0x93;
    case 0xab: return close==0xbb;
    case 0xbb: return close==0xab;
    case 0x82: return close==0x91||close==0x92;
    case 0x91: return close==0x92||close==0x91;
    case '\'': return close=='\'';
    default: return 0;
    }
}
static int german_compound_alnum(unsigned char c)
{return german_letter(c)||(c>='0'&&c<='9')||c=='_';}

/* Native Main phonetic lookup cannot see a word behind some typographic
 * quotes. A Main text alias may also introduce a hyphen after quote handling.
 * Recognize only those entries so unrelated quoted prose keeps its contour. */
static int german_quote_needs_main(const unsigned char *a,size_t begin,size_t end,void *dictionary)
{
    if(!dictionary)return 0;
    int spelling=0;
    for(size_t at=begin;at<end;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+at,end-at,1);
        if(tag.length) {
            if(tag.kind==RELOQ_TAG_SPELL)spelling=tag.value;
            at+=tag.length;continue;
        }
        if(spelling||!german_word_byte(a[at])){++at;continue;}
        size_t word_end=at;
        while(word_end<end&&(german_word_byte(a[word_end])||
            (a[word_end]=='-'&&word_end+1<end&&german_word_byte(a[word_end+1]))))++word_end;
        size_t part=at;
        while(part<word_end) {
            size_t stop=word_end;char key[129];const char *value=NULL;
            if(stop-part<=128) {
                memcpy(key,a+part,stop-part);key[stop-part]=0;
                value=es_engsynDictLookup(dictionary,0,key);
            }
            if(!value) {
                stop=part;while(stop<word_end&&a[stop]!='-')++stop;
                if(stop-part<=128) {
                    memcpy(key,a+part,stop-part);key[stop-part]=0;
                    value=es_engsynDictLookup(dictionary,0,key);
                }
            }
            if(value&&(strchr(value,'-')||strstr(value,"`[")))return 1;
            part=stop<word_end?stop+1:word_end;
        }
        at=word_end;
    }
    return 0;
}

static void german_normalize_quoted_text(unsigned char *a,size_t n,size_t i,void *dictionary)
{
    unsigned char opening=a[i];
    if(opening!=0x84&&opening!=0x93&&opening!=0xab&&opening!=0xbb&&
       opening!=0x82&&opening!=0x91&&opening!='\'')return;
    if(i+1>=n || (i&&(a[i-1]=='\\'||german_compound_alnum(a[i-1]))))return;
    size_t end=i+1,limit=n-i>4096?i+4096:n;int hyphen=0,question=0;
    while(end<limit) {
        unsigned char c=a[end];
        if(german_quote_close(opening,c)) {
            if(hyphen||question||german_quote_needs_main(a,i+1,end,dictionary))a[i]=a[end]='"';
            return;
        }
        if(c=='\n'||c=='\r')return;
        if(c=='?')question=1;
        if(c=='-'&&end>i+1&&end+1<n&&
           german_compound_alnum(a[end-1])&&german_compound_alnum(a[end+1]))hyphen=1;
        ++end;
    }
}

static void german_compact_input(unsigned char *a,size_t *map,size_t *length,int tags)
{
    const size_t n=*length;size_t out=0;int spelling=0,in_spr=0;
    struct reloq61_text_options options=reloq61_text_options_current();
    void *dictionary=reloq_wordseg_current().dictionary;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=tags?reloq_inline_tag_read(a+i,n-i,0):(struct reloq_inline_tag){0};
        if(!tags&&!in_spr&&a[i]=='`'&&i+1<n&&a[i+1]=='[')in_spr=1;
        if(!spelling&&!in_spr&&!t.length)german_normalize_quoted_text(a,n,i,dictionary);
        int end_spr=in_spr&&a[i]==']';
        size_t count=t.length?t.length:1;int omit=0;
        if(t.kind==RELOQ_TAG_SPELL)spelling=t.value;
        if(t.kind==RELOQ_TAG_DICTIONARY) {
            int next=!t.value;omit=next==options.dictionary_disabled;options.dictionary_disabled=next;
        } else if(t.kind==RELOQ_TAG_PREDICTION) {
            omit=t.value==options.phrase_prediction;options.phrase_prediction=t.value;
        } else if(t.kind==RELOQ_TAG_PAUSE && !t.value)omit=1;
        if(omit) {
            if((t.kind==RELOQ_TAG_DICTIONARY||t.kind==RELOQ_TAG_PREDICTION) &&
               i+count<n && a[i+count]==' ')++count;
            if(i+count<n && strchr(",.:;?!)",a[i+count]))
                while(out&&(a[out-1]==' '||a[out-1]=='\t'))--out;
        } else if(!spelling && !t.length && a[i]==0xad && out && german_letter(a[out-1])) {
            size_t end=i;while(end<n&&a[end]==0xad)++end;
            if(end<n&&german_letter(a[end])){i=end;continue;}
            memmove(a+out,a+i,count);memmove(map+out,map+i,count*sizeof *map);out+=count;
        } else {
            memmove(a+out,a+i,count);memmove(map+out,map+i,count*sizeof *map);out+=count;
        }
        i+=count;if(end_spr)in_spr=0;
    }
    map[out]=map[n];a[out]=0;*length=out;
}

struct german_shared_buffer {unsigned char *bytes;size_t *map,used,capacity;};
extern const struct reloq_lexicon_override *reloq61_dictionary_long_override(
    const unsigned char *,size_t);
static int german_shared_append(struct german_shared_buffer *b,const unsigned char *bytes,
    const size_t *map,size_t count,size_t origin)
{
    if(count>SIZE_MAX-b->used-1)return -1;
    size_t needed=b->used+count+1;
    if(needed>b->capacity) {
        size_t cap=b->capacity?b->capacity:256;
        while(cap<needed){if(cap>SIZE_MAX/2){cap=needed;break;}cap*=2;}
        if(cap>SIZE_MAX/sizeof *b->map)return -1;
        void *p=realloc(b->bytes,cap);if(!p)return -1;b->bytes=p;
        p=realloc(b->map,cap*sizeof *b->map);if(!p)return -1;b->map=p;b->capacity=cap;
    }
    memcpy(b->bytes+b->used,bytes,count);
    for(size_t j=0;j<count;++j)b->map[b->used+j]=map?map[j]:origin;
    b->used+=count;return 0;
}

/* Extend cardinal numbers beyond each provider's native range. This runs on
 * the admitted input shared by audio and phoneme generation; explicit spelling
 * and phonetic tags, identifiers, decimals and overlong numbers are left to
 * the existing provider. The strings for Latin families are CP1252. */
struct large_number_text {char bytes[512];size_t used;};
static int large_number_put(struct large_number_text *b,const char *s)
{
    size_t n=strlen(s);if(n>=sizeof b->bytes-b->used)return -1;
    memcpy(b->bytes+b->used,s,n);b->used+=n;b->bytes[b->used]=0;return 0;
}
static int large_number_uint(struct large_number_text *b,unsigned n)
{
    char s[16];snprintf(s,sizeof s,"%u",n);return large_number_put(b,s);
}
static int large_number_spanish_chunk(struct large_number_text *b,unsigned n)
{
    static const char *hundreds[]={"","ciento","doscientos","trescientos",
        "cuatrocientos","quinientos","seiscientos","setecientos","ochocientos","novecientos"};
    static const char *small[]={"","un","dos","tres","cuatro","cinco","seis","siete","ocho","nueve",
        "diez","once","doce","trece","catorce","quince","diecis\xE9is","diecisiete","dieciocho","diecinueve",
        "veinte","veinti\xFAn","veintid\xF3s","veintitr\xE9s","veinticuatro","veinticinco","veintis\xE9is","veintisiete","veintiocho","veintinueve"};
    static const char *tens[]={"","","","treinta","cuarenta","cincuenta","sesenta","setenta","ochenta","noventa"};
    if(n==100)return large_number_put(b,"cien");
    if(n>=100) {
        if(large_number_put(b,hundreds[n/100]))return -1;
        n%=100;
        if(n&&large_number_put(b," "))return -1;
    }
    if(n<30)return large_number_put(b,small[n]);
    if(large_number_put(b,tens[n/10]))return -1;
    if(n%10&&(large_number_put(b," y ")||large_number_put(b,small[n%10])))return -1;
    return 0;
}
static int large_number_spanish(struct large_number_text *b,unsigned n)
{
    if(n>=1000) {
        unsigned thousands=n/1000;
        if(thousands!=1&&(large_number_spanish_chunk(b,thousands)||large_number_put(b," ")))return -1;
        if(large_number_put(b,"mil"))return -1;
        n%=1000;if(n&&large_number_put(b," "))return -1;
    }
    return n?large_number_spanish_chunk(b,n):0;
}
static int large_number_chinese_group(struct large_number_text *b,unsigned n,int leading)
{
    static const char *digits[]={"零","一","二","三","四","五","六","七","八","九"};
    static const char *unit[]={"千","百","十",""};
    unsigned place=1000;int written=0,zero=0;
    for(int i=0;i<4;++i,place/=10) {
        unsigned d=n/place%10;
        if(!d){if(written)zero=1;continue;}
        if(zero&&large_number_put(b,digits[0]))return -1;
        /* The leading ten in 十一 may omit 一, but 二百一十 may not. */
        if(!(i==2&&d==1&&!written&&leading)&&large_number_put(b,digits[d]))return -1;
        if(large_number_put(b,unit[i]))return -1;
        written=1;zero=0;
    }
    return 0;
}
static int large_number_cjk(struct large_number_text *b,const char *digits,int family)
{
    size_t len=strlen(digits),at=0;unsigned groups[5]={0};int count=(int)((len+3)/4);
    for(int i=count-1;i>=0;--i) {
        size_t take=(i==count-1&&len%4)?len%4:4;
        while(take--)groups[i]=groups[i]*10+(unsigned)(digits[at++]-'0');
    }
    static const char *zh[]={"","万","亿","万亿","京"};
    static const char *ja[]={"","万","億","兆","京"};
    int seen=0,zero=0;
    for(int i=count-1;i>=0;--i) {
        unsigned value=groups[i];
        if(!value){if(seen)zero=1;continue;}
        if(family==6) {
            if(seen&&(zero||value<1000)&&large_number_put(b,"零"))return -1;
            if(large_number_chinese_group(b,value,!seen)||large_number_put(b,zh[i]))return -1;
        } else {
            if(large_number_uint(b,value)||large_number_put(b,ja[i]))return -1;
        }
        seen=1;zero=0;
    }
    return 0;
}
static int large_number_words(struct large_number_text *b,const char *digits,int family)
{
    if(family==6||family==8)return large_number_cjk(b,digits,family);
    size_t len=strlen(digits);unsigned groups[7]={0};int count=(int)((len+2)/3);size_t at=0;
    for(int i=count-1;i>=0;--i) {
        size_t take=(i==count-1&&len%3)?len%3:3;
        while(take--)groups[i]=groups[i]*10+(unsigned)(digits[at++]-'0');
    }
    const char *singular[3]={0},*plural[3]={0},*one="1";
    switch(family) {
    case 1:singular[0]=plural[0]="trillion";singular[1]=plural[1]="quadrillion";
           singular[2]=plural[2]="quintillion";break;
    case 2:singular[0]="bill\xF3n";plural[0]="billones";
           singular[2]="trill\xF3n";plural[2]="trillones";one="un";break;
    case 0x13:singular[0]="bill\xF3n";plural[0]="billons";
           singular[2]="trill\xF3n";plural[2]="trillons";one="un";break;
    case 3:singular[0]="billion";plural[0]="billions";singular[1]="billiard";
           plural[1]="billiards";singular[2]="trillion";plural[2]="trillions";one="un";break;
    case 4:singular[0]="Billion";plural[0]="Billionen";singular[1]="Billiarde";
           plural[1]="Billiarden";singular[2]="Trillion";plural[2]="Trillionen";one="eine";break;
    case 5:singular[0]="bilione";plural[0]="bilioni";singular[1]="biliardo";
           plural[1]="biliardi";singular[2]="trilione";plural[2]="trilioni";one="un";break;
    case 7:singular[0]="trilh\xE3o";plural[0]="trilh\xF5""es";singular[1]="quatrilh\xE3o";
           plural[1]="quatrilh\xF5""es";singular[2]="quintilh\xE3o";plural[2]="quintilh\xF5""es";one="um";break;
    case 9:singular[0]="biljoona";plural[0]="biljoonaa";singular[1]="biljardi";
           plural[1]="biljardia";singular[2]="triljoona";plural[2]="triljoonaa";one="yksi";break;
    default:return -1;
    }
    int seen=0;
    for(int i=6;i>=4;--i) {
        unsigned value=groups[i];
        if((family==2||family==0x13)&&i==5)continue;
        if((family==2||family==0x13)&&i==4)value+=groups[5]*1000;
        if(!value)continue;
        if(seen&&large_number_put(b," "))return -1;
        if(family==2) {if(large_number_spanish(b,value))return -1;}
        else if(value==1) {if(large_number_put(b,one))return -1;}
        else if(large_number_uint(b,value))return -1;
        if(large_number_put(b," ")||large_number_put(b,value==1?singular[i-4]:plural[i-4]))return -1;
        seen=1;
    }
    unsigned long long rest=0;
    for(int i=3;i>=0;--i)rest=rest*1000+groups[i];
    if(rest) {
        char tail[32];snprintf(tail,sizeof tail,"%llu",rest);
        if((seen&&large_number_put(b," "))||large_number_put(b,tail))return -1;
    }
    return 0;
}
static int large_number_digit(unsigned char c){return c>='0'&&c<='9';}
static int large_number_ident(unsigned char c)
{return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||c=='_'||large_number_digit(c);}
static size_t large_number_separator(const unsigned char *a,size_t n,size_t at,int family)
{
    if(at>=n)return 0;
    unsigned char mark=(family==1||family==6||family==8||family==10)?',':'.';
    if(a[at]==mark||a[at]==0xa0)return 1;
    if(a[at]==' ') {size_t end=at+1;while(end<n&&a[end]==' ')++end;return end-at;}
    if(at+1<n&&a[at]==0xc2&&a[at+1]==0xa0)return 2;
    if(at+2<n&&a[at]==0xe2&&a[at+1]==0x80&&a[at+2]==0xaf)return 3;
    return 0;
}
static int large_number_minimum(int family)
{
    switch(family) {
    case 1:return 19;case 2:case 3:case 4:case 5:case 6:case 0x13:return 13;
    case 7:case 9:return 16;case 8:return 17;default:return 100;
    }
}
/* A following ordinal marker belongs to the provider's ordinal grammar.
 * Expanding the preceding cardinal would make that marker apply only to
 * the last generated number. Keep both attached and spaced markers intact. */
static int large_number_ordinal_suffix(const unsigned char *a,size_t n,size_t at)
{
    while(at<n) {
        if(a[at]==' '||a[at]=='\t'||a[at]==0xa0){++at;continue;}
        if(at+1<n&&a[at]==0xc2&&a[at+1]==0xa0){at+=2;continue;}
        break;
    }
    if(at>=n)return 0;
    if(a[at]==0xaa||a[at]==0xba)return 1;
    return at+1<n&&a[at]==0xc2&&(a[at+1]==0xaa||a[at+1]==0xba);
}
static int large_number_input(unsigned char **text,size_t **source,size_t *length,int language,int tags)
{
    const unsigned char *a=*text;const size_t *map=*source;size_t n=*length;
    struct german_shared_buffer b={0};int changed=0,spelling=0,family=language>>16;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+i,n-i,1);
        if(!tags&&tag.kind!=RELOQ_TAG_SPR&&tag.kind!=RELOQ_TAG_PROMINENCE)
            tag=(struct reloq_inline_tag){0};
        if(tag.length) {
            if(tag.kind==RELOQ_TAG_SPELL)spelling=tag.value!=0;
            if(tag.kind==RELOQ_TAG_LANGUAGE)family=tag.value>>16;
            if(changed&&german_shared_append(&b,a+i,map+i,tag.length,0))goto fail;
            i+=tag.length;continue;
        }
        if(spelling||!large_number_digit(a[i])||(i&&large_number_ident(a[i-1]))) {
            if(changed&&german_shared_append(&b,a+i,map+i,1,0))goto fail;
            ++i;continue;
        }
        size_t end=i;while(end<n&&large_number_digit(a[end]))++end;
        char digits[20];size_t count=end-i;
        int invalid=a[i]=='0'||count>=sizeof digits;
        if(!invalid)memcpy(digits,a+i,count);
        /* Accept locale-specific 1,000 or 1.000 grouping, with each later
         * group exactly three digits. Decimal/version continuations are not
         * rewritten; neither are ordinary runs of unrelated spaced digits. */
        if(count<=3&&end<n) {
            size_t cursor=end,separator=large_number_separator(a,n,cursor,family);
            while(separator) {
                size_t d=cursor+separator,k=d;while(k<n&&large_number_digit(a[k]))++k;
                if(k-d!=3){if(k>d)invalid=1;break;}
                if(count+3>=sizeof digits)invalid=1;
                if(!invalid)memcpy(digits+count,a+d,3);
                count+=3;cursor=k;end=k;
                separator=large_number_separator(a,n,cursor,family);
            }
        }
        if(end<n&&large_number_ident(a[end]))invalid=1;
        if(large_number_ordinal_suffix(a,n,end))invalid=1;
        if(end+1<n&&(a[end]=='.'||a[end]==','||a[end]=='/'||a[end]==':')&&large_number_digit(a[end+1]))invalid=1;
        if(i>=2&&(a[i-1]=='.'||a[i-1]==','||a[i-1]=='/'||a[i-1]==':')&&large_number_digit(a[i-2]))invalid=1;
        int minimum=large_number_minimum(family);
        int grouped=end-i>count;
        int eligible=count>=13&&count<sizeof digits&&
            (count>=(size_t)minimum||(grouped&&(minimum<100||family==10||family==18)));
        if(!invalid&&eligible) {
            /* Exact user dictionary entries take priority over normalization. */
            void *dictionary=reloq_wordseg_current().dictionary;
            if(dictionary&&end-i<64) {
                char original[64];memcpy(original,a+i,end-i);original[end-i]=0;
                if(es_engsynDictLookup(dictionary,0,original)||
                   es_engsynDictLookup(dictionary,1,original)||
                   es_engsynDictLookup(dictionary,2,original))invalid=1;
            }
        }
        if(!invalid&&eligible) {
            digits[count]=0;struct large_number_text out={{0},0};
            /* For languages whose provider already knows this magnitude,
             * remove grouping separators and leave the wording to it. */
            if(count<(size_t)minimum) {
                if(large_number_put(&out,digits))goto fail;
            } else if(large_number_words(&out,digits,family))goto fail;
            if(!changed){if(german_shared_append(&b,a,map,i,0))goto fail;changed=1;}
            if(german_shared_append(&b,(const unsigned char *)out.bytes,NULL,out.used,map[i]))goto fail;
        } else if(changed&&german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
        i=end;
    }
    if(!changed){free(b.bytes);free(b.map);return 0;}
    if(german_shared_append(&b,(const unsigned char *)"",NULL,0,map[n]))goto fail;
    b.bytes[b.used]=0;b.map[b.used]=map[n];
    free(*text);free(*source);*text=b.bytes;*source=b.map;*length=b.used;return 0;
fail:free(b.bytes);free(b.map);return -1;
}

/* The segmenter runs on the already admitted native input, before language
 * analysis.  Its output keeps source positions so ECI indices and pitch
 * controls are still projected by the ordinary sentence frontend. */
struct wordseg_marks {
    const struct reloq61_mark *phoneme;size_t phoneme_count;
    const struct reloq_german_generic_index *indices;size_t index_count;
    const struct reloq_german_generic_pitch_mark *pitches;size_t pitch_count;
};
static int wordseg_mark_inside(const struct wordseg_marks *marks,size_t begin,size_t end)
{
    if(!marks)return 0;
    for(size_t i=0;i<marks->phoneme_count;++i)
        if(marks->phoneme[i].offset>begin&&marks->phoneme[i].offset<end)return 1;
    for(size_t i=0;i<marks->index_count;++i)
        if(marks->indices[i].annotation_offset>begin&&marks->indices[i].annotation_offset<end)return 1;
    for(size_t i=0;i<marks->pitch_count;++i)
        if(marks->pitches[i].annotation_offset>begin&&marks->pitches[i].annotation_offset<end)return 1;
    return 0;
}

static uint32_t wordseg_cp1252(unsigned char c)
{
    static const uint16_t controls[32]={0x20ac,0,0x201a,0x0192,0x201e,0x2026,0x2020,0x2021,
        0x02c6,0x2030,0x0160,0x2039,0x0152,0,0x017d,0,
        0,0x2018,0x2019,0x201c,0x201d,0x2022,0x2013,0x2014,
        0x02dc,0x2122,0x0161,0x203a,0x0153,0,0x017e,0x0178};
    return c>=0x80&&c<=0x9f?controls[c-0x80]:c;
}

static size_t wordseg_character(const unsigned char *a,size_t n,size_t at,int utf8,uint32_t *c)
{
    if(!utf8){*c=wordseg_cp1252(a[at]);return at+1;}
    size_t end=at;
    return reloq_utf8_next(a,n,&end,c)==1?end:at;
}

/* A lowercase plural ending is part of an uppercase initialism, not a new
 * CamelCase word. Leave its pronunciation to the native language rules. */
static int wordseg_plural_acronym(const unsigned char *a,size_t begin,size_t end,int utf8)
{
    if(end<=begin||a[end-1]!='s')return 0;
    size_t stem=end-1;
    if(stem>begin&&a[stem-1]=='e')--stem;
    unsigned letters=0;
    for(size_t at=begin;at<stem;) {
        uint32_t cp=0;size_t next=wordseg_character(a,stem,at,utf8,&cp);
        if(next<=at)return 0;
        unsigned flags=reloq_wordseg_category(cp);
        if(flags&RELOQ_WORDSEG_UPPER)++letters;
        else if(!(flags&RELOQ_WORDSEG_MARK))return 0;
        at=next;
    }
    return letters>=2;
}

/* Detect a genuine case boundary before unknown-English segmentation can
 * lowercase the whole token and erase the boundary. */
static int wordseg_camel_boundary(const unsigned char *a,size_t begin,size_t end,int utf8)
{
    unsigned previous=0;size_t capitals=begin;
    for(size_t at=begin;at<end;) {
        uint32_t cp=0;size_t next=wordseg_character(a,end,at,utf8,&cp);
        if(next<=at)return 0;
        unsigned flags=reloq_wordseg_category(cp),following=0;size_t look=next;
        while(look<end) {
            uint32_t later=0;size_t after=wordseg_character(a,end,look,utf8,&later);
            if(after<=look)return 0;
            following=reloq_wordseg_category(later);
            if(!(following&RELOQ_WORDSEG_MARK))break;
            look=after;
        }
        if((flags&RELOQ_WORDSEG_UPPER)&&!(previous&RELOQ_WORDSEG_UPPER))capitals=at;
        if((flags&RELOQ_WORDSEG_UPPER)&&at>begin&&
           ((previous&RELOQ_WORDSEG_LOWER)||
            ((previous&RELOQ_WORDSEG_UPPER)&&(following&RELOQ_WORDSEG_LOWER)&&
             !wordseg_plural_acronym(a,capitals,end,utf8))))return 1;
        if(!(flags&RELOQ_WORDSEG_MARK))previous=flags;
        at=next;
    }
    return 0;
}

/* Avoid a full word pass on ordinary text when neither segmentation option
 * is enabled. Only ASCII initialisms can use the native letter-name fix. */
static int wordseg_maybe_plural_acronym(const unsigned char *a,size_t n)
{
    if(!memchr(a,'s',n))return 0;
    for(size_t i=2;i<n;++i)if(a[i]=='s') {
        size_t stem=i;
        if(a[stem-1]=='e')--stem;
        if(stem>=2&&a[stem-1]>='A'&&a[stem-1]<='Z'&&
           a[stem-2]>='A'&&a[stem-2]<='Z')return 1;
    }
    return 0;
}

/* A following digit must not force a pronounceable uppercase word to be
 * spelt. Do this even when optional segmentation settings are off. */
static int wordseg_maybe_upper_number(const unsigned char *a,size_t n)
{
    for(size_t i=2;i<n;++i)
        if(a[i]>='0'&&a[i]<='9'&&a[i-1]>='A'&&a[i-1]<='Z'&&
           a[i-2]>='A'&&a[i-2]<='Z')return 1;
    return 0;
}

/* For a base the original voice already spells as individual letters,
 * retain its actual letter names and attach the plural to the final one.
 * Pronounceable acronyms (such as PAC and NASA) are intentionally skipped. */
static int wordseg_initialism_plural_spr(int language,const unsigned char *word,size_t n,
    unsigned char *out,size_t capacity,size_t *written)
{
    int english=language==0x10000||language==0x10001;
    if(language!=0x40000&&!english)return 0;
    if(n<3||n>33||word[n-1]!='s')return 0;
    size_t stem_n=n-1;if(stem_n&&word[stem_n-1]=='e')--stem_n;
    if(stem_n<2||stem_n>16)return 0;
    for(size_t i=0;i<stem_n;++i)if(word[i]<'A'||word[i]>'Z')return 0;
    /* German SMS has an unchanged plural (or colloquial SMSen); do not
     * add the English sibilant plural syllable to SMSs or X-final stems.
     * Keep the token intact for CamelCase and leave its pronunciation to
     * the current voice. The English voices handle these spellings below. */
    if(!english&&(word[stem_n-1]=='S'||word[stem_n-1]=='X'))return 0;
    /* English already pluralizes most letter names correctly. A final S or X
     * needs its own syllable, which the original engine currently loses. */
    if(english&&word[stem_n-1]!='S'&&word[stem_n-1]!='X')return 0;
    char stem[17],phonemes[4096];memcpy(stem,word,stem_n);stem[stem_n]=0;
    struct reloq61_request q={.language=language,.annotations=1,.phonemes_only=1,
        .voice={0,50,65,30,0,0,50,100},.text=stem,
        .phonemes=phonemes,.phonemes_capacity=sizeof phonemes};
    struct reloq61_result result;
    if(reloq61_generate(&q,&result))return 0;
    const char *parts[16],*ends[16],*at=phonemes;size_t count=0,stresses=0;
    while((at=strstr(at,"`["))!=NULL) {
        const char *end=strchr(at+2,']');if(!end||count==16)return 0;
        for(const char *p=at+2;p<end;++p) {
            if(*p=='`'||*p=='[')return 0;
            if(*p=='.'&&p+1<end&&(p[1]=='1'||p[1]=='2'))++stresses;
        }
        parts[count]=at;ends[count]=end;++count;at=end+1;
    }
    if(!count||(count!=stem_n&&stresses<stem_n))return 0;
    char last=ends[count-1]>parts[count-1]+2?ends[count-1][-1]:0;
    if(!last)return 0;
    const char *suffix=english?"Xz":strchr("sSzZ",last)?"@s":"s";
    size_t suffix_n=strlen(suffix),used=0;
    for(size_t i=0;i<count;++i) {
        size_t part_n=(size_t)(ends[i]-parts[i]);
        int resyllabify=english&&i+1==count&&strchr("sSzZ",last)!=NULL;
        size_t need=part_n+1+(i+1==count?suffix_n:0)+(i?1:0)+(resyllabify?2:0);
        if(need>=capacity-used)return 0;
        if(i)out[used++]=' ';
        if(resyllabify) {
            /* The generated pronunciation is a phonetic tag. Preserve the
             * natural syllable boundary before the letter name's final
             * sibilant, so the plural sounds like ordinary "esses/exes".
             * User-supplied tags and dictionary entries remain untouched. */
            memcpy(out+used,parts[i],part_n-1);used+=part_n-1;
            out[used++]='.';out[used++]='0';out[used++]=(unsigned char)last;
        } else {
            memcpy(out+used,parts[i],part_n);used+=part_n;
        }
        if(i+1==count){memcpy(out+used,suffix,suffix_n);used+=suffix_n;}
        out[used++]=']';
    }
    out[used]=0;*written=used;return 1;
}

/* Main and abbreviation entries are exact; Root entries are case-folded by
 * the language model and may cover normal English inflections. */
static int wordseg_dictionary(void *dictionary,const unsigned char *word,size_t n,int english,
    int utf8,int abbreviations_disabled)
{
    if(!dictionary||!n||n>128)return 0;
    char original[129],folded[129];memcpy(original,word,n);original[n]=0;
    if(es_engsynDictLookup(dictionary,0,original)||
       (!abbreviations_disabled&&es_engsynDictLookup(dictionary,2,original)))return 1;
    int uppercase=0,lowercase=0;unsigned char unicode[1537];size_t used=0;
    for(size_t i=0;i<n;) {
        uint32_t c=0;size_t end=wordseg_character(word,n,i,utf8,&c);
        if(end<=i)return 0;
        unsigned flags=reloq_wordseg_category(c);
        uppercase|=!!(flags&RELOQ_WORDSEG_UPPER);lowercase|=!!(flags&RELOQ_WORDSEG_LOWER);
        unsigned char lower[12];size_t count=reloq_wordseg_casefold(c,lower);
        if(!count||count>sizeof unicode-used-1)return 0;
        memcpy(unicode+used,lower,count);used+=count;i=end;
    }
    unicode[used]=0;size_t folded_n=0;
    if(utf8) {
        if(used>=sizeof folded)return 0;
        memcpy(folded,unicode,used+1);folded_n=used;
    } else if(reloq_german_input_encode(unicode,used,(unsigned char *)folded,sizeof folded,&folded_n,NULL))return 0;
    if(!(english&&uppercase&&!lowercase)&&es_engsynDictLookup(dictionary,1,folded))return 1;
    if(english) {
        static const char *const endings[]={"ings","ing","ers","er","ed","es","s"};
        for(size_t i=0;i<sizeof endings/sizeof *endings;++i) {
            size_t len=strlen(endings[i]);
            if(folded_n<=len+2||memcmp(folded+folded_n-len,endings[i],len))continue;
            size_t stem=folded_n-len;char candidate[130];
            memcpy(candidate,folded,stem);candidate[stem]=0;
            int found=!!es_engsynDictLookup(dictionary,1,candidate);
            if(!found){candidate[stem]='e';candidate[stem+1]=0;
                found=!!es_engsynDictLookup(dictionary,1,candidate);}
            if(!found&&stem>2&&candidate[stem-1]==candidate[stem-2]) {
                candidate[stem-1]=0;found=!!es_engsynDictLookup(dictionary,1,candidate);
            }
            if(found)return 1;
        }
    }
    return 0;
}

/* A compound made of independently recognized words is supplied to the
 * native planner as one SPR word. This preserves phone transitions and
 * avoids introducing an audible word pause between the components. */
static int wordseg_compound_spr(int language,const unsigned char *segmented,
    unsigned char *out,size_t capacity,size_t *length)
{
    size_t at=0,used=0,parts=0,n=strlen((const char *)segmented);
    if(capacity<4)return 0;
    out[used++]='`';out[used++]='[';
    while(at<n) {
        size_t end=at;while(end<n&&segmented[end]!=' ')++end;
        if(end-at<2)return 0;
        for(size_t i=at;i<end;++i)
            if(segmented[i]<'a'||segmented[i]>'z')return 0;
        unsigned char spr[2048];size_t count=0;
        if(reloq_rules61_word(language,segmented+at,end-at,spr,sizeof spr,&count)!=1||
           count<4||spr[0]!='`'||spr[1]!='['||spr[count-1]!=']')return 0;
        size_t chunk=count-3;
        if(chunk>capacity-used-2)return 0;
        memcpy(out+used,spr+2,chunk);
        if(parts&&chunk>=2&&out[used]=='.'&&out[used+1]=='1')out[used+1]='2';
        used+=chunk;++parts;at=end<n?end+1:end;
    }
    if(parts<2)return 0;
    out[used++]=']';out[used]=0;*length=used;return 1;
}

/* Do not replace a native pronunciation that already has the same phones.
 * This also preserves its original sentence stress and natural timing. */
static int wordseg_native_matches(int language,const unsigned char *word,size_t length,
    const unsigned char *compound,size_t compound_n)
{
    unsigned char native[2048];size_t native_n=0;
    if(reloq_rules61_word(language,word,length,native,sizeof native,&native_n)!=1 ||
       native_n<3||compound_n<3)return 0;
    size_t a=2,b=2;
    while(a<native_n-1||b<compound_n-1) {
        while(a+1<native_n-1&&native[a]=='.'&&native[a+1]>='0'&&native[a+1]<='3')a+=2;
        while(b+1<compound_n-1&&compound[b]=='.'&&compound[b+1]>='0'&&compound[b+1]<='3')b+=2;
        if(a==native_n-1||b==compound_n-1)break;
        if(native[a++]!=compound[b++])return 0;
    }
    return a==native_n-1&&b==compound_n-1;
}

/* The reference table describes observed readings, not a promise about all
 * engine versions or dialects. Apply a correction only while both the native
 * word and its independently analyzed pieces still have those exact phones
 * and stresses. Otherwise leave the engine's reading alone. */
static int wordseg_native_is(int language,const unsigned char *word,size_t length,
    const char *expected)
{
    unsigned char native[2048];size_t native_n=0,expected_n=strlen(expected);
    return reloq_rules61_word(language,word,length,native,sizeof native,&native_n)==1&&
        native_n==expected_n&&!memcmp(native,expected,native_n);
}

static int wordseg_only_words(const unsigned char *pieces)
{
    size_t at=0,parts=0,n=strlen((const char *)pieces);
    while(at<n) {
        size_t end=at;while(end<n&&pieces[end]!=' ')++end;
        if(end-at<2)return 0;
        for(size_t i=at;i<end;++i)if(pieces[i]<'a'||pieces[i]>'z')return 0;
        ++parts;at=end<n?end+1:end;
    }
    return parts>1;
}

/* A caller-supplied prominence immediately before the original word takes
 * precedence over the automatic emphasis at artificial case boundaries. */
static int wordseg_prior_prominence(const unsigned char *text,size_t at)
{
    while(at&&(text[at-1]==' '||text[at-1]=='\t'||text[at-1]=='\n'||text[at-1]=='\r'))--at;
    size_t end=at;
    while(at&&end-at<2&&text[at-1]>='0'&&text[at-1]<='9')--at;
    if(at==end||!at||text[at-1]!='`')return 0;
    --at;
    struct reloq_inline_tag tag=reloq_inline_tag_read(text+at,end-at,1);
    return tag.kind==RELOQ_TAG_PROMINENCE&&tag.length==end-at;
}

static int wordseg_input_pass(unsigned char **text,size_t **source,size_t *length,int language,
    const struct wordseg_marks *marks,int upper_only)
{
    struct reloq_wordseg_options options=reloq_wordseg_current();
    int english=(language==0x10000||language==0x10001);
    if(upper_only&&!wordseg_maybe_upper_number(*text,*length))return 0;
    if(!options.camel&&!(english&&options.english)&&
       (!(english||language==0x40000)||!wordseg_maybe_plural_acronym(*text,*length))&&
       !wordseg_maybe_upper_number(*text,*length))return 0;
    int family=language>>16,utf8=family==6||family==8||family==10||family==18;
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct german_shared_buffer b={0};int changed=0,spelling=0;
    int abbreviations_disabled=options.abbreviations_disabled;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+i,n-i,1);
        if(tag.length) {
            if(tag.kind==RELOQ_TAG_SPELL)spelling=tag.value;
            if(tag.kind==RELOQ_TAG_DICTIONARY)abbreviations_disabled=tag.value;
            if(german_shared_append(&b,a+i,map+i,tag.length,0))goto fail;
            i+=tag.length;continue;
        }
        uint32_t cp=0;size_t next=wordseg_character(a,n,i,utf8,&cp);
        if(next<=i)goto fail;
        unsigned category=reloq_wordseg_category(cp);
        if(spelling||!(category&RELOQ_WORDSEG_WORD)||cp=='_') {
            if(german_shared_append(&b,a+i,map+i,next-i,0))goto fail;
            i=next;continue;
        }
        size_t end=next;
        while(end<n) {
            uint32_t c=0;size_t after=wordseg_character(a,n,end,utf8,&c);
            if(after<=end||!(reloq_wordseg_category(c)&RELOQ_WORDSEG_WORD)||c=='_')break;
            end=after;
        }
        void *dictionary=options.dictionary;
        /* Only a real CamelCase boundary overrides a whole-token entry. All
         * other segmentation and explicit source guards retain priority. */
        int camel_override=!upper_only&&options.camel&&options.camel_ignore_dictionary&&
            wordseg_camel_boundary(a,i,end,utf8);
        /* A longer exact dictionary key may include punctuation such as a
         * hyphen. Keep the complete entry intact before considering parts. */
        size_t extended=end;
        if(dictionary&&!camel_override) {
            while(extended<n&&a[extended]>32&&a[extended]!='`'&&extended-i<128)++extended;
            while(extended>end&&strchr(",.;:!?)]}",a[extended-1]))--extended;
            if(extended>end&&wordseg_dictionary(dictionary,a+i,extended-i,english,utf8,abbreviations_disabled))end=extended;
        }
        int protected=0;
        if(options.protected_text) {
            size_t first=map[i],last=map[end];
            if(last>options.protected_length)last=options.protected_length;
            for(size_t j=first;j<last;++j)if(options.protected_text[j]){protected=1;break;}
        }
        if(protected||(!camel_override&&wordseg_dictionary(dictionary,a+i,end-i,english,utf8,abbreviations_disabled))) {
            if(german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
            i=end;continue;
        }
        /* Reuse each language's own reading of the uppercase word and its
         * number. Preserve whole dictionary entries and caller spelling.
         * Uppercase blocks can also follow the number, as in RICHEDIT50W;
         * process every letter/digit boundary in an all-uppercase token. */
        size_t digits=i;
        while(digits<end&&a[digits]>='A'&&a[digits]<='Z')++digits;
        size_t after=digits;
        while(after<end&&a[after]>='0'&&a[after]<='9')++after;
        size_t valid=after;
        while(valid<end&&((a[valid]>='A'&&a[valid]<='Z')||
                          (a[valid]>='0'&&a[valid]<='9')))++valid;
        if(digits-i>=2&&after>digits&&valid==end) {
            size_t start=i;
            while(start<end) {
                int number=a[start]>='0'&&a[start]<='9';
                size_t boundary=start+1;
                while(boundary<end&&((a[boundary]>='0'&&a[boundary]<='9')==number))++boundary;
                if(start>i&&german_shared_append(&b,(const unsigned char *)" ",NULL,1,map[start]))goto fail;
                if(german_shared_append(&b,a+start,map+start,boundary-start,0))goto fail;
                start=boundary;
            }
            changed=1;i=end;continue;
        }
        if(upper_only) {
            if(german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
            i=end;continue;
        }
        if(wordseg_mark_inside(marks,map[i],map[end])) {
            if(german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
            i=end;continue;
        }
        int plural_acronym=wordseg_plural_acronym(a,i,end,utf8);
        int camel_boundary=!plural_acronym&&wordseg_camel_boundary(a,i,end,utf8);
        if(plural_acronym) {
            size_t stem_n=end-i-1;
            if(stem_n&&a[i+stem_n-1]=='e')--stem_n;
            unsigned char spr[8192];size_t spr_n=0;
            if(!wordseg_dictionary(dictionary,a+i,stem_n,english,utf8,abbreviations_disabled)&&
               wordseg_initialism_plural_spr(language,a+i,end-i,spr,sizeof spr,&spr_n)) {
                if(german_shared_append(&b,spr,NULL,spr_n,map[i]))goto fail;
                changed=1;i=end;continue;
            }
        }
        if(options.english&&english&&!plural_acronym&&!camel_boundary&&end-i<=32) {
            int ascii=1,upper=1;
            for(size_t j=i;j<end;++j) {
                ascii&=(a[j]>='a'&&a[j]<='z')||(a[j]>='A'&&a[j]<='Z');
                if(a[j]>='a'&&a[j]<='z')upper=0;
            }
            unsigned char pieces[256];
            int split=ascii?reloq_wordseg_english(a+i,end-i,language==0x10001,pieces,sizeof pieces):0;
            const char *reference_whole=NULL,*reference_joined=NULL;
            int reference=ascii&&reloq_wordseg_reference(a+i,end-i,language==0x10001,
                &reference_whole,&reference_joined);
            if(split==1&&upper) {
                unsigned char probe[2048];size_t probe_n=0;
                if(reloq_rules61_word(language,a+i,end-i,probe,sizeof probe,&probe_n)!=1)split=0;
            }
            if(split==1) {
                unsigned char spr[8192];size_t spr_n=0;
                const unsigned char *replacement=pieces;size_t replacement_n=strlen((char *)pieces);
                if(wordseg_compound_spr(language,pieces,spr,sizeof spr,&spr_n)) {
                    if(reference&&(!wordseg_native_is(language,a+i,end-i,reference_whole)||
                        spr_n!=strlen(reference_joined)||memcmp(spr,reference_joined,spr_n))) {
                        if(german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
                        i=end;continue;
                    }
                    if(wordseg_native_matches(language,a+i,end-i,spr,spr_n)) {
                        if(german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
                        i=end;continue;
                    }
                    replacement=spr;replacement_n=spr_n;
                } else if(reference||wordseg_only_words(pieces)) {
                    /* Without complete phone groups a word-spaced fallback
                     * would change the requested compound into separate
                     * words. Retain its native pronunciation instead. */
                    if(german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
                    i=end;continue;
                }
                if(german_shared_append(&b,replacement,NULL,replacement_n,map[i]))goto fail;
                changed=1;i=end;continue;
            }
        }
        if(options.camel&&!plural_acronym) {
            size_t at=i,capitals=i,component=i;unsigned previous=0;
            int caller_prominence=english&&camel_boundary&&wordseg_prior_prominence(a,i);
            while(at<end) {
                uint32_t c=0;size_t after=wordseg_character(a,end,at,utf8,&c);
                if(after<=at)goto fail;
                unsigned flags=reloq_wordseg_category(c),following=0;
                size_t look=after;
                while(look<end) {
                    uint32_t later=0;size_t after_later=wordseg_character(a,end,look,utf8,&later);
                    if(after_later<=look)goto fail;
                    following=reloq_wordseg_category(later);
                    if(!(following&RELOQ_WORDSEG_MARK))break;
                    look=after_later;
                }
                if((flags&RELOQ_WORDSEG_UPPER)&&!(previous&RELOQ_WORDSEG_UPPER))capitals=at;
                if((flags&RELOQ_WORDSEG_UPPER)&&at>i&&
                    ((previous&RELOQ_WORDSEG_LOWER)||
                     ((previous&RELOQ_WORDSEG_UPPER)&&(following&RELOQ_WORDSEG_LOWER)&&
                      !wordseg_plural_acronym(a,capitals,end,utf8)))) {
                    /* In English a capitalized word gets normal word stress;
                     * `1 leaves the later phrase plan intact. Other language
                     * modules can interpret this tag differently. Preserve
                     * initialisms and explicit caller emphasis as well. */
                    /* English reads "Mc" as a surname prefix only while it
                     * is directly followed by the name, as in Mc Donald. A
                     * prominence tag in between leaves a separate "Mc", which
                     * the lexicon spells as the letters M C. */
                    int surname_prefix=english&&at-component==2&&a[component]=='M'&&a[component+1]=='c';
                    const char *boundary=english&&(following&RELOQ_WORDSEG_LOWER)&&!caller_prominence&&
                        !surname_prefix?" `1 ":" ";
                    if(german_shared_append(&b,(const unsigned char *)boundary,NULL,strlen(boundary),map[at]))goto fail;
                    changed=1;component=at;
                    /* A CamelCase component can itself be a plural
                     * initialism, as in myCDs or BlindURLs. Process it with
                     * the same native rules after the case boundary. */
                    if((previous&RELOQ_WORDSEG_LOWER)&&wordseg_plural_acronym(a,at,end,utf8)) {
                        size_t stem_n=end-at-1;
                        if(stem_n&&a[at+stem_n-1]=='e')--stem_n;
                        unsigned char spr[8192];size_t spr_n=0;
                        if(!wordseg_dictionary(dictionary,a+at,end-at,english,utf8,abbreviations_disabled)&&
                           !wordseg_dictionary(dictionary,a+at,stem_n,english,utf8,abbreviations_disabled)&&
                           wordseg_initialism_plural_spr(language,a+at,end-at,spr,sizeof spr,&spr_n)) {
                            if(german_shared_append(&b,spr,NULL,spr_n,map[at]))goto fail;
                            at=end;break;
                        }
                    }
                }
                if(german_shared_append(&b,a+at,map+at,after-at,0))goto fail;
                if(!(flags&RELOQ_WORDSEG_MARK))previous=flags;
                at=after;
            }
        } else if(german_shared_append(&b,a+i,map+i,end-i,0))goto fail;
        i=end;
    }
    if(!changed){free(b.bytes);free(b.map);return 0;}
    if(german_shared_append(&b,(const unsigned char *)"",NULL,0,map[n]))goto fail;
    b.bytes[b.used]=0;b.map[b.used]=map[n];
    free(*text);free(*source);*text=b.bytes;*source=b.map;*length=b.used;return 0;
fail:free(b.bytes);free(b.map);return -1;
}

static int wordseg_input(unsigned char **text,size_t **source,size_t *length,int language,
    const struct wordseg_marks *marks)
{
    struct reloq_wordseg_options options=reloq_wordseg_current();
    int english=language==0x10000||language==0x10001;
    /* Establish number boundaries before optional word analysis. This lets
     * those options see each uppercase component as they would when spaced. */
    if((options.camel||(english&&options.english))&&
       wordseg_input_pass(text,source,length,language,marks,1))return -1;
    return wordseg_input_pass(text,source,length,language,marks,0);
}

/* Context-sensitive readings run on the admitted text shared by phoneme and
 * audio generation.  Replacements retain source offsets; a caller's index,
 * pitch mark, guarded text, dictionary entry or explicit spelling wins. */
static int context_ascii_word(unsigned char c)
{return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9');}
static unsigned char context_lower(unsigned char c)
{return c>='A'&&c<='Z'?(unsigned char)(c-'A'+'a'):c;}
static int context_equal(const unsigned char *a,size_t n,const char *s)
{
    size_t m=strlen(s);if(n!=m)return 0;
    for(size_t i=0;i<n;++i)if(context_lower(a[i])!=(unsigned char)s[i])return 0;
    return 1;
}
static int context_space(unsigned char c)
{return c==' '||c=='\t'||c=='\n'||c=='\r';}
/* Enclosing punctuation is transparent to context lookup, but remains in
 * the input for the ordinary symbol and sentence planners. Decode the same
 * CP1252 or UTF-8 representation as the active language, rather than
 * assuming that a quotation mark occupies one source byte. */
static int context_enclosure(uint32_t c)
{
    return c=='"'||c=='\''||c=='('||c==')'||c=='['||c==']'||c=='{'||c=='}'||
        c==0xab||c==0xbb||(c>=0x2018&&c<=0x201f)||c==0x2039||c==0x203a||
        (c>=0x3008&&c<=0x3011)||(c>=0x3014&&c<=0x301f)||c==0xff08||c==0xff09;
}
static int context_transparent(uint32_t c)
{
    return c==' '||c=='\t'||c=='\r'||c=='\n'||c==0xa0||c==0x202f||c==0x2009||
        context_enclosure(c);
}
static size_t context_next(const unsigned char *a,size_t n,size_t at,int utf8)
{
    while(at<n) {
        uint32_t cp=0;size_t next=wordseg_character(a,n,at,utf8,&cp);
        if(next<=at||!context_transparent(cp))break;
        at=next;
    }
    return at;
}
/* NVDA can suppress an opening quote while leaving its closing counterpart.
 * Detect the remaining boundary without requiring both marks to survive. */
static size_t context_enclosure_after(const unsigned char *a,size_t n,size_t at,int utf8,
    size_t *quote_at,uint32_t *quote)
{
    while(at<n) {
        uint32_t cp=0;size_t next=wordseg_character(a,n,at,utf8,&cp);
        if(next<=at)return 0;
        if(cp==' '||cp=='\t'||cp=='\r'||cp=='\n'||cp==0xa0||cp==0x202f||cp==0x2009) {
            at=next;continue;
        }
        if(!context_enclosure(cp))return 0;
        *quote_at=at;*quote=cp;return next;
    }
    return 0;
}
static size_t context_previous(const unsigned char *a,size_t at,int utf8)
{
    while(at) {
        size_t begin=at-1;
        if(utf8)while(begin&&(a[begin]&0xc0)==0x80)--begin;
        uint32_t cp=0;size_t end=wordseg_character(a,at,begin,utf8,&cp);
        if(end!=at||!context_transparent(cp))break;
        at=begin;
    }
    return at;
}
static int context_previous_token(const unsigned char *a,size_t at,int utf8,size_t *begin,size_t *end)
{
    *end=context_previous(a,at,utf8);*begin=*end;
    /* A preceding full stop or comma is a clause boundary, not a decimal
     * separator or a reason to attach the previous number to this unit. */
    if(!*end||a[*end-1]=='.'||a[*end-1]==',')return 0;
    while(*begin&&(context_ascii_word(a[*begin-1])||strchr(".,/+-",a[*begin-1])))--*begin;
    return *begin<*end;
}
static int context_number_before(const unsigned char *a,size_t at,int utf8)
{
    size_t begin=0,end=0;
    if(!context_previous_token(a,at,utf8,&begin,&end))return 0;
    int number=0;
    for(size_t i=begin;i<end;++i) {
        if(a[i]>='0'&&a[i]<='9')number=1;
        else if(a[i]!='.'&&a[i]!=','&&a[i]!='/'&&a[i]!='+'&&a[i]!='-') {number=0;break;}
    }
    if(number)return 1;
    static const char *const quantities[]={"one","two","three","four","five","six","seven",
        "eight","nine","ten","eleven","twelve","thirteen","fourteen","fifteen","sixteen",
        "seventeen","eighteen","nineteen","twenty","thirty","forty","fifty","hundred",
        "thousand","million","half","quarter"};
    for(size_t i=0;i<sizeof quantities/sizeof *quantities;++i)
        if(context_equal(a+begin,end-begin,quantities[i]))return 1;
    return 0;
}
static int context_one_before(const unsigned char *a,size_t at,int utf8)
{
    size_t begin=0,end=0;
    if(!context_previous_token(a,at,utf8,&begin,&end))return 0;
    return (end-begin==1&&a[begin]=='1')||context_equal(a+begin,end-begin,"one");
}
static int context_upper_at(const unsigned char *a,size_t n,size_t at,int utf8)
{
    uint32_t cp=0;
    return at<n&&wordseg_character(a,n,at,utf8,&cp)>at&&
        !!(reloq_wordseg_category(cp)&RELOQ_WORDSEG_UPPER);
}

/* At higher symbol levels a host may announce a matched pair of quotation
 * marks as words before the text reaches ECI. Recognize only a paired marker,
 * so a normal following word such as "card" cannot turn TX into a state. */
static size_t context_spoken_quote_end(const unsigned char *a,size_t n,size_t before,size_t at)
{
    static const char *const labels[]={"double right pointing angle bracket",
        "double left pointing angle bracket","double low quote","single low quote",
        "right quote","left quote","right tick","left tick","apostrophe","quote","tick"};
    if(at>=n)return at;
    for(size_t i=0;i<sizeof labels/sizeof *labels;++i) {
        size_t count=strlen(labels[i]);
        if(count>n-at||!context_equal(a+at,count,labels[i])||
           (at+count<n&&context_ascii_word(a[at+count])))continue;
        int prefix_quote=0,prefix_tick=0,prefix_bracket=0;
        for(size_t j=0;j<before;) {
            if(!context_ascii_word(a[j])){++j;continue;}
            size_t end=j+1;while(end<before&&context_ascii_word(a[end]))++end;
            prefix_quote|=context_equal(a+j,end-j,"quote");
            prefix_tick|=context_equal(a+j,end-j,"tick")||context_equal(a+j,end-j,"apostrophe");
            prefix_bracket|=context_equal(a+j,end-j,"bracket");
            j=end;
        }
        int bracket=strstr(labels[i],"bracket")!=NULL;
        if((bracket&&prefix_bracket)||(!bracket&&(prefix_quote||prefix_tick)))return at+count;
    }
    return at;
}
static int context_sentence_end(const unsigned char *a,size_t n,size_t begin,size_t end,int utf8)
{
    size_t p=context_next(a,n,end,utf8);
    size_t spoken=context_spoken_quote_end(a,n,begin,p);
    if(spoken>p) {
        p=context_next(a,n,spoken,utf8);
        /* Synthesis may append an implicit terminal full stop after the
         * spoken closing quote. It still closes the quoted sentence. */
        if(p<n&&strchr(".,;:!?",a[p]))return 1;
    }
    return p==n||context_upper_at(a,n,p,utf8);
}
static int context_protected_impl(const unsigned char *a,const size_t *map,size_t n,
    size_t begin,size_t end,const struct wordseg_marks *marks,struct reloq_wordseg_options options,
    int english,int utf8,int disabled,int ignore_exact_dictionary)
{
    if(wordseg_mark_inside(marks,map[begin],map[end]))return 1;
    if(options.protected_text) {
        size_t last=map[end];if(last>options.protected_length)last=options.protected_length;
        for(size_t j=map[begin];j<last;++j)if(options.protected_text[j])return 1;
    }
    if(!ignore_exact_dictionary&&
       wordseg_dictionary(options.dictionary,a+begin,end-begin,english,utf8,disabled))return 1;
    if(end<n&&a[end]=='.'&&
       wordseg_dictionary(options.dictionary,a+begin,end-begin+1,english,utf8,disabled))return 1;
    /* A URL, mail address or file path is an identifier, not prose. */
    size_t left=begin,right=end;
    while(left&&!context_space(a[left-1]))--left;
    while(right<n&&!context_space(a[right]))++right;
    for(size_t i=left;i<right;++i) {
        if(a[i]=='@'||a[i]=='/'||a[i]=='\\'||a[i]=='_'||a[i]=='=')return 1;
        if(a[i]=='.'&&i+1<right&&context_ascii_word(a[i+1]))return 1;
    }
    return 0;
}
static int context_protected(const unsigned char *a,const size_t *map,size_t n,
    size_t begin,size_t end,const struct wordseg_marks *marks,struct reloq_wordseg_options options,
    int english,int utf8,int disabled)
{
    return context_protected_impl(a,map,n,begin,end,marks,options,english,utf8,disabled,0);
}

/* A Root entry describes the pronunciation of an ordinary word, not its
 * dotted abbreviation in a quantity. The shipped English community Root
 * volume includes this literal pronunciation of the undotted stem. Permit
 * the contextual abbreviation in that one stock collision while retaining
 * Main/Abbr entries and any different user-supplied Root pronunciation. */
static int context_stock_lexical_abbreviation(const unsigned char *a,size_t begin,size_t end,
    struct reloq_wordseg_options options,int disabled)
{
    if(disabled||!options.dictionary||!context_equal(a+begin,end-begin,"approx"))return 0;
    char original[7];memcpy(original,a+begin,6);original[6]=0;
    if(es_engsynDictLookup(options.dictionary,0,original)||
       es_engsynDictLookup(options.dictionary,2,original))return 0;
    const char *root=es_engsynDictLookup(options.dictionary,1,"approx");
    return root&&!strcmp(root,"`[.0x.1praks]");
}
static int context_replace(struct german_shared_buffer *b,const unsigned char *a,const size_t *map,
    size_t *copied,size_t begin,size_t end,const unsigned char *replacement,size_t replacement_n)
{
    if(german_shared_append(b,a+*copied,map+*copied,begin-*copied,0)||
       german_shared_append(b,replacement,NULL,replacement_n,map[begin]))return -1;
    *copied=end;return 0;
}
static int context_finish(struct german_shared_buffer *b,unsigned char **text,size_t **source,
    size_t *length,size_t copied)
{
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    if(!b->bytes)return 0;
    if(german_shared_append(b,a+copied,map+copied,n-copied,0)||
       german_shared_append(b,(const unsigned char *)"",NULL,0,n))return -1;
    b->bytes[b->used]=0;b->map[b->used]=map[n];
    free(*text);free(*source);*text=b->bytes;*source=b->map;*length=b->used;
    b->bytes=NULL;b->map=NULL;return 0;
}

/* Formulas made solely from one-letter element symbols and numeric counts
 * are spelled as elements and counts, not as ordinary uppercase words.
 * Restrict this to actual formulas, so ordinary model names remain native. */
static int context_formula(const unsigned char *a,size_t n)
{
    unsigned atoms=0,digits=0,nonunit=0;
    if(n<3||n>32||!strchr("CHNOS",a[0]))return 0;
    for(size_t i=0;i<n;++i) {
        if(a[i]>='0'&&a[i]<='9'){++digits;if(a[i]!='1')nonunit=1;continue;}
        if(!strchr("HCONSF",a[i]))return 0;
        ++atoms;
    }
    return atoms>=2&&digits>0&&nonunit;
}
/* In English the native reader treats s + apostrophe as a possessive,
 * even at the end of a multiword quotation. Identify a matching close
 * before segmentation. Without an opener, Charles' car must keep /iz/.
 * The input is CP1252, including curly and low single quotes. */
static size_t english_single_close(const unsigned char *a,size_t n,size_t at)
{
    if(at+1>=n||!context_ascii_word(a[at+1]))return n;
    /* CP1252 double quotes may enclose a single-quoted example. British
     * English keeps their original bytes where US English folds them. */
    if(at&&!context_space(a[at-1])&&a[at-1]!=0xa0&&
       !strchr("([{\"=:;\x84\x93\x94\xab\xbb",a[at-1]))return n;
    /* Leading elisions such as 'tis and '90s can precede a possessive. */
    size_t end=at+1;
    while(end<n&&end-at<=6&&context_ascii_word(a[end]))++end;
    size_t len=end-at-1;
    if(end<n&&context_space(a[end])&&
       ((len==3&&a[at+1]>='0'&&a[at+1]<='9'&&a[at+2]>='0'&&a[at+2]<='9'&&
         context_lower(a[at+3])=='s')||context_equal(a+at+1,len,"tis")||
        context_equal(a+at+1,len,"twas")||context_equal(a+at+1,len,"cause")||
        context_equal(a+at+1,len,"em")))return n;
    size_t limit=n-at>4096?at+4096:n,first=n;
    for(size_t p=at+1;p<limit;++p) {
        if(strchr("\r\n!?.`",a[p]))break;
        /* The US Unicode pass folds U+2018/U+2019 to ASCII but preserves
         * a low opening quote. British English can retain both bytes. */
        if(!german_quote_close(a[at],a[p])&&!(a[at]==0x82&&a[p]=='\''))continue;
        if(context_space(a[p-1]))break; /* a new opening quote */
        if(p+1<n&&context_ascii_word(a[p+1]))continue; /* don't, Charles's */
        if(context_lower(a[p-1])!='s')return p;
        /* In 'I saw Charles' car' the later, unambiguous close wins.
         * With two s' endings keep the first ('illness' and Charles' car). */
        if(first!=n)break;
        if(p+1==n||!context_space(a[p+1]))return p;
        first=p;
    }
    return first;
}
static int context_before_wordseg(unsigned char **text,size_t **source,size_t *length,int language,
    const struct wordseg_marks *marks)
{
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct reloq_wordseg_options options=reloq_wordseg_current();
    int family=language>>16,english=family==1,utf8=family==6||family==8||family==10||family==18;
    int spelling=0,disabled=options.abbreviations_disabled;size_t copied=0,closing=n;
    struct german_shared_buffer b={0};
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+i,n-i,1);
        if(tag.length) {
            if(tag.kind==RELOQ_TAG_SPELL)spelling=tag.value;
            if(tag.kind==RELOQ_TAG_DICTIONARY)disabled=!tag.value;
            i+=tag.length;continue;
        }
        if(english&&!spelling&&(closing==n||i>closing)&&
           (a[i]=='\''||a[i]==0x91||a[i]==0x82))
            closing=english_single_close(a,n,i);
        if(!context_ascii_word(a[i])||(i&&context_ascii_word(a[i-1]))) {++i;continue;}
        size_t end=i+1;while(end<n&&context_ascii_word(a[end]))++end;
        /* Chinese already spells many formulas in its own voice; splitting
         * them would change that voice and its tone. */
        int formula=family!=6&&family!=8&&family!=5&&context_formula(a+i,end-i);
        size_t prefix=0;
        if(english) {
            static const char *const prefixes[]={"micro","mini","nano"};
            for(size_t p=0;p<sizeof prefixes/sizeof *prefixes;++p) {
                size_t len=strlen(prefixes[p]);
                if(end-i>=len+2&&end-i<=len+5&&!memcmp(a+i,prefixes[p],len)) {
                    size_t j=i+len;while(j<end&&a[j]>='A'&&a[j]<='Z')++j;
                    if(j==end){prefix=len;break;}
                }
            }
        }
        if(!spelling&&(formula||prefix)&&
           !(i&&a[i-1]=='-')&&!(end<n&&a[end]=='-')&&
           !context_protected(a,map,n,i,end,marks,options,english,utf8,disabled)) {
            unsigned char replacement[96];size_t used=0;
            for(size_t j=i;j<end;++j) {
                if((prefix&&j==i+prefix)||
                   (formula&&j>i&&((a[j]>='0'&&a[j]<='9')!=
                       (a[j-1]>='0'&&a[j-1]<='9')||!(a[j]>='0'&&a[j]<='9'))))
                    replacement[used++]=' ';
                replacement[used++]=a[j];
            }
            if(context_replace(&b,a,map,&copied,i,end,replacement,used))goto fail;
        }
        /* An ordinary plural initialism already includes its spoken s.
         * A trailing possessive mark must not turn PMs into P M S apostrophe. */
        if(english&&!spelling&&end<n&&context_lower(a[end-1])=='s'&&
           (end==closing||((a[end]=='\''||a[end]==0x92)&&
            (end+1==n||!context_ascii_word(a[end+1]))&&wordseg_plural_acronym(a,i,end,0)))&&
           !context_protected(a,map,n,i,end+1,marks,options,1,0,disabled)) {
            if(context_replace(&b,a,map,&copied,end,end+1,(const unsigned char *)"",0))goto fail;
            ++end;
        }
        i=end;
    }
    if(context_finish(&b,text,source,length,copied))goto fail;
    return 0;
fail:free(b.bytes);free(b.map);return -1;
}

static int context_state(const unsigned char *s,int family,int chinese_native)
{
    static const char *const affected[]={"AK","AZ","AR","CA","FL","GA","IL","IA","KS","KY",
        "MN","MT","NE","NV","NH","NJ","NM","NY","NC","ND","RI","SC","SD","TN","TX",
        "UT","VA","WA","WV","WI","WY"};
    static const char *const korean[]={"AZ","AR","FL","GA","IL","IA","KY","MN","NE","NV",
        "NY","RI","TN","TX","UT","VA","WA","WI","WY"};
    static const char *const all[]={"AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA",
        "HI","ID","IL","IN","IA","KS","KY","LA","ME","MD","MA","MI","MN","MS","MO",
        "MT","NE","NV","NH","NJ","NM","NY","NC","ND","OH","OR","PA","RI","SC",
        "SD","TN","TX","UT","VT","VA","WA","WV","WI","WY"};
    const char *const *list=affected;size_t count=sizeof affected/sizeof *affected;
    if(family==10){list=korean;count=sizeof korean/sizeof *korean;}
    if(family==6&&chinese_native){list=all;count=sizeof all/sizeof *all;}
    for(size_t i=0;i<count;++i)if(s[0]==list[i][0]&&s[1]==list[i][1])return 1;
    return 0;
}
static int context_state_location(const unsigned char *a,size_t n,size_t begin,size_t end,int english,int utf8)
{
    size_t p=context_next(a,n,end,utf8),q=p;
    size_t spoken=english?context_spoken_quote_end(a,n,begin,p):p;
    while(q<n&&a[q]>='0'&&a[q]<='9')++q;
    if(q-p==5&&(q==n||!context_ascii_word(a[q])))return 1;
    size_t before=context_previous(a,begin,utf8);
    if(before&&a[before-1]==',') {
        if(p==n||strchr(",.;:!?)]}",a[p])||spoken>p)return 1;
    }
    if(!english)return 0;
    if(p<n&&!strchr(".,;:!?)]}",a[p])&&spoken==p)return 0;
    size_t start=before;while(start&&((a[start-1]>='a'&&a[start-1]<='z')||
        (a[start-1]>='A'&&a[start-1]<='Z')))--start;
    static const char *const location[]={"in","from","near","to","across","outside","within"};
    for(size_t i=0;i<sizeof location/sizeof *location;++i)
        if(context_equal(a+start,before-start,location[i]))return 1;
    return 0;
}

/* Preserve the native address and ZIP grammar before community dictionary
 * substitutions. Explicit caller text guards and in-word source marks still
 * win; a personal native entry is handled separately by the dictionary. */
struct context_dictionary_admission {
    unsigned char protected_codes[26*26];
    int disabled,dynamic_controls;
};
static void context_dictionary_admission_init(struct context_dictionary_admission *out,
    const unsigned char *a,const size_t *map,size_t n,const struct wordseg_marks *marks)
{
    memset(out,0,sizeof *out);struct reloq_wordseg_options o=reloq_wordseg_current();
    out->disabled=o.abbreviations_disabled;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+i,n-i,1);
        if(tag.length) {
            if(tag.kind==RELOQ_TAG_DICTIONARY||tag.kind==RELOQ_TAG_SPELL)out->dynamic_controls=1;
            i+=tag.length;continue;
        }
        if(!context_ascii_word(a[i])||(i&&context_ascii_word(a[i-1]))){++i;continue;}
        size_t end=i+1;while(end<n&&context_ascii_word(a[end]))++end;
        if(end-i==2&&a[i]>='A'&&a[i]<='Z'&&a[i+1]>='A'&&a[i+1]<='Z') {
            int protected=wordseg_mark_inside(marks,map[i],map[end]);
            if(o.protected_text) {
                size_t last=map[end];if(last>o.protected_length)last=o.protected_length;
                for(size_t j=map[i];j<last;++j)if(o.protected_text[j]){protected=1;break;}
            }
            if(protected)out->protected_codes[(a[i]-'A')*26+(a[i+1]-'A')]=1;
        }
        i=end;
    }
}
static int context_dictionary_skip(void *value,const char *before,const char *word,
    const char *after,int full_left)
{
    struct context_dictionary_admission *state=value;
    if(!state||!word||word[0]<'A'||word[0]>'Z'||word[1]<'A'||word[1]>'Z'||word[2]||
       state->protected_codes[(word[0]-'A')*26+(word[1]-'A')]||
       (!context_state((const unsigned char *)word,6,1)&&strcmp(word,"OK")))return 0;
    if(!full_left&&state->dynamic_controls)return 0;
    int disabled=state->disabled,spelling=0;size_t left=strlen(before),right=strlen(after);
    for(size_t i=0;i<left;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read((const unsigned char *)before+i,left-i,1);
        if(tag.kind==RELOQ_TAG_DICTIONARY)disabled=!tag.value;
        if(tag.kind==RELOQ_TAG_SPELL)spelling=tag.value;
        i+=tag.length?tag.length:1;
    }
    if(disabled||spelling||left+right+3>512)return 0;
    unsigned char combined[512];memcpy(combined,before,left);memcpy(combined+left,word,2);
    memcpy(combined+left+2,after,right);combined[left+2+right]=0;
    size_t total=left+2+right;
    if(!context_state_location(combined,total,left,left+2,1,0))return 0;
    size_t next=context_next(combined,total,left+2,0);
    return context_spoken_quote_end(combined,total,left,next)>next?2:1;
}

/* In the English providers some closing quotation marks immediately after an
 * address are consumed as part of the last token. This can hide a state or
 * turn a ZIP code into a cardinal number. Insert only a word boundary before
 * the matching closing quote; retain both original quote characters. */
static int context_address_quote_input(unsigned char **text,size_t **source,size_t *length,
    int language,const struct wordseg_marks *marks)
{
    if((language>>16)!=1)return 0;
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct reloq_wordseg_options options=reloq_wordseg_current();
    struct german_shared_buffer b={0};size_t copied=0;
    int spelling=0,disabled=options.abbreviations_disabled;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+i,n-i,1);
        if(tag.length) {
            if(tag.kind==RELOQ_TAG_SPELL)spelling=tag.value;
            if(tag.kind==RELOQ_TAG_DICTIONARY)disabled=!tag.value;
            i+=tag.length;continue;
        }
        if(spelling||disabled||(a[i]!=0xab&&a[i]!=0xbb&&a[i]!=0x84)){++i;continue;}
        unsigned char closing=a[i]==0xab?0xbb:a[i]==0xbb?0xab:0x93;size_t close=i+1;
        size_t limit=n-i>1024?i+1024:n;
        while(close<limit&&a[close]!=closing&&!(a[i]==0x84&&a[close]==0x94)&&
              a[close]!='\n'&&a[close]!='\r')++close;
        if(close>=limit||(a[close]!=closing&&!(a[i]==0x84&&a[close]==0x94))){++i;continue;}
        int tagged=0,address=0;
        for(size_t j=i+1;j<close;++j) {
            if(a[j]=='`'&&reloq_inline_tag_read(a+j,close-j,1).length){tagged=1;break;}
            if(!context_ascii_word(a[j])||(j>i+1&&context_ascii_word(a[j-1])))continue;
            size_t state=j;
            size_t state_end=0;
            if(state+4<=close&&context_equal(a+state,3,"cal")&&a[state+3]=='.')state_end=state+4;
            else if(state+2<=close&&a[state]>='A'&&a[state]<='Z'&&a[state+1]>='A'&&a[state+1]<='Z'&&
                    (state+2==close||!context_ascii_word(a[state+2]))&&
                    (context_state(a+state,6,1)||(a[state]=='O'&&a[state+1]=='K')))state_end=state+2;
            if(!state_end)continue;
            if(context_state_location(a,close,state,state_end,1,0)) {
                int bare=state_end==close&&state_end==state+2;
                int own=bare&&context_protected_impl(a,map,n,state,state_end,marks,options,1,0,disabled,
                    reloq61_dictionary_context_community(options.dictionary)&&
                    !reloq61_dictionary_context_personal(options.dictionary,a[state],a[state+1]));
                if(!bare||own)address=1;
            }
        }
        if(!tagged&&address&&close>i+1&&!context_space(a[close-1])&&a[close-1]!=0xa0&&
           !context_protected(a,map,n,i,close+1,marks,options,1,0,disabled)) {
            if(context_replace(&b,a,map,&copied,close,close,(const unsigned char *)" ",1))goto fail;
            i=close+1;continue;
        }
        ++i;
    }
    if(context_finish(&b,text,source,length,copied))goto fail;
    return 0;
fail:free(b.bytes);free(b.map);return -1;
}
static int context_chinese_native(const unsigned char *a,size_t n)
{
    /* A Latin word selects the Chinese engine's English-donor path. */
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+i,n-i,1);
        if(tag.length){i+=tag.length;continue;}
        if(!((a[i]>='A'&&a[i]<='Z')||(a[i]>='a'&&a[i]<='z'))){++i;continue;}
        size_t end=i+1;while(end<n&&((a[end]>='A'&&a[end]<='Z')||(a[end]>='a'&&a[end]<='z')))++end;
        if(end-i>=3)return 0;
        i=end;
    }
    return 1;
}
/* A title can capitalize the modal in "Model 20 May Be Thinner".
 * Look for a bare verb, optionally after an adverb. Keep ambiguous
 * calendar headings ("20 May Meeting") and explicit dates intact. */
static int context_modal_may(const unsigned char *a,size_t n,size_t begin)
{
    size_t number_end=begin;
    while(number_end&&(a[number_end-1]==' '||a[number_end-1]=='\t'))--number_end;
    if(number_end==begin)return 0;
    size_t number=number_end;
    while(number&&a[number-1]>='0'&&a[number-1]<='9')--number;
    if(number==number_end||number_end-number>2||a[number]=='0'||
       (number_end-number==2&&10*(a[number]-'0')+a[number+1]-'0'>31))return 0;
    size_t left=number;
    while(left&&(a[left-1]==' '||a[left-1]=='\t'))--left;
    size_t word=left;
    while(word&&context_ascii_word(a[word-1]))--word;
    static const char *const date_cues[]={
        "on","by","until","from","since","before","after","dated","for","of","through"
    };
    for(size_t j=0;j<sizeof date_cues/sizeof *date_cues;++j)
        if(context_equal(a+word,left-word,date_cues[j]))return 0;

    size_t end=begin+3;
    for(int count=0;count<3;++count) {
        size_t start=end;
        while(start<n&&(a[start]==' '||a[start]=='\t'))++start;
        if(start==end)return 0;
        end=start;
        while(end<n&&context_ascii_word(a[end]))++end;
        if(start==end)return 0;
        const unsigned char *next=a+start;
        size_t len=end-start;
        if(context_equal(next,len,"not")||context_equal(next,len,"also")||
           context_equal(next,len,"soon")||context_equal(next,len,"still"))continue;
        static const char *const verbs[]={
            "be","have","get","become","come","include","bring","introduce",
            "feature","offer","support","need","require","allow","receive",
            "cost","use","arrive","ship","lose","take","make","add","cause"
        };
        for(size_t j=0;j<sizeof verbs/sizeof *verbs;++j)
            if(context_equal(next,len,verbs[j]))return 1;
        return 0;
    }
    return 0;
}

static int context_abbreviations_input(unsigned char **text,size_t **source,size_t *length,
    int language,const struct wordseg_marks *marks,int *trusted_tags)
{
    if(context_address_quote_input(text,source,length,language,marks))return -1;
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct reloq_wordseg_options options=reloq_wordseg_current();
    int family=language>>16,english=family==1,utf8=family==6||family==8||family==10||family==18;
    if(!english&&family!=2&&family!=3&&family!=5&&family!=6&&family!=7&&family!=8&&family!=10&&family!=18)return 0;
    int chinese_native=family==6&&context_chinese_native(a,n);
    int spelling=0,disabled=options.abbreviations_disabled;size_t copied=0;
    struct german_shared_buffer b={0};
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(a+i,n-i,1);
        if(tag.length) {
            if(tag.kind==RELOQ_TAG_SPELL)spelling=tag.value;
            if(tag.kind==RELOQ_TAG_DICTIONARY)disabled=!tag.value;
            i+=tag.length;continue;
        }
        if(!context_ascii_word(a[i])||(i&&context_ascii_word(a[i-1]))) {++i;continue;}
        size_t end=i+1;while(end<n&&context_ascii_word(a[end]))++end;
        if(spelling){i=end;continue;}
        /* This is grammar even with abbreviations disabled. Only change
         * case, preserving every index and letting the voice stress "may". */
        if(english&&end-i==3&&!memcmp(a+i,"May",3)&&context_modal_may(a,n,i)&&
           !context_protected(a,map,n,i,end,marks,options,english,utf8,disabled))
            (*text)[i]='m';
        /* Wi-Fi is a single compound; the first half is not Wisconsin. */
        if(!disabled&&end-i==2&&
           ((a[i]=='W'&&a[i+1]=='I')||
            (family==8&&context_lower(a[i])=='w'&&context_lower(a[i+1])=='i'))&&
           end+3<=n&&a[end]=='-'&&
           context_lower(a[end+1])=='f'&&context_lower(a[end+2])=='i'&&
           (end+3==n||!context_ascii_word(a[end+3]))&&
           !context_protected(a,map,n,i,end+3,marks,options,english,utf8,disabled)&&
           !wordseg_dictionary(options.dictionary,a+i,2,english,utf8,disabled)) {
            static const unsigned char japanese_wifi[]={
                0xe3,0x83,0xaf,0xe3,0x82,0xa4,0xe3,0x83,0x95,0xe3,0x82,0xa1,0xe3,0x82,0xa4};
            const unsigned char *reading=family==8?japanese_wifi:(const unsigned char *)"Wi-Fi";
            size_t reading_n=family==8?sizeof japanese_wifi:5;
            if(context_replace(&b,a,map,&copied,i,end+3,reading,reading_n))goto fail;
            i=end+3;continue;
        }
        if(english&&!disabled&&end<n&&a[end]=='.'&&
           (!context_protected(a,map,n,i,end,marks,options,english,utf8,disabled)||
            context_stock_lexical_abbreviation(a,i,end,options,disabled))&&
           !context_protected(a,map,n,i,end+1,marks,options,english,utf8,disabled)) {
            size_t next=context_next(a,n,end+1,utf8);const char *replacement=NULL;char punctuated[32];
            int sentence_end=context_sentence_end(a,n,i,end+1,utf8);
            int quantity=context_number_before(a,i,utf8),unit=0;
            int singular=quantity&&context_one_before(a,i,utf8);
            if(!disabled&&end-i==2&&a[i]=='i'&&a[i+1]=='n') {
                if(quantity){replacement=singular?"inch":"inches";unit=1;}
                else replacement="in .";
            } else if(!disabled&&context_equal(a+i,end-i,"cal")) {
                if(context_state_location(a,n,i,end+1,english,utf8)) {
                    /* Cal. is also a state abbreviation in a real address. */
                } else if(quantity) {
                    /* A numbered California law reporter is not food energy. */
                    if(!(next+3<=n&&context_equal(a+next,3,"app"))&&
                       !(next+4<=n&&context_equal(a+next,4,"rptr"))) {
                        replacement=singular?"calorie":"calories";unit=1;
                    }
                } else replacement=sentence_end?"Cal .":"Cal";
            } else if(context_equal(a+i,end-i,"ft")&&quantity) {
                replacement=singular?"foot":"feet";unit=1;
            } else if(end-i==2&&a[i]=='F'&&a[i+1]=='t'&&!quantity&&
                      context_upper_at(a,n,next,utf8)) {
                replacement="Fort";
            } else if(end-i==2&&a[i]=='f'&&a[i+1]=='t'&&!quantity&&
                      i>0&&next<n&&(context_upper_at(a,n,next,utf8)||(a[next]>='0'&&a[next]<='9'))) {
                replacement="featuring";
            } else if(context_equal(a+i,end-i,"approx")&&next<n&&a[next]>='0'&&a[next]<='9') {
                replacement="approximately";
            }
            if(replacement) {
                if(unit&&sentence_end) {
                    uint32_t cp=0;
                    int enclosed=end+1<n&&wordseg_character(a,n,end+1,utf8,&cp)>end+1&&
                        context_enclosure(cp);
                    /* A space before the full stop keeps the native parser
                     * from speaking it as "dot" inside some quotations. */
                    int count=snprintf(punctuated,sizeof punctuated,enclosed?"%s .":"%s.",replacement);
                    if(count<=0||(size_t)count>=sizeof punctuated)goto fail;
                    replacement=punctuated;
                }
                if(context_replace(&b,a,map,&copied,i,end+1,(const unsigned char *)replacement,strlen(replacement)))goto fail;
                i=end+1;continue;
            }
        }
        if(!english&&!disabled&&end<n&&a[end]=='.'&&
           !context_protected(a,map,n,i,end,marks,options,english,utf8,disabled)&&
           !context_protected(a,map,n,i,end+1,marks,options,english,utf8,disabled)) {
            size_t next=context_next(a,n,end+1,utf8);const char *replacement=NULL;
            if(next<n&&a[next]>='0'&&a[next]<='9') {
                if(family==3&&context_equal(a+i,end-i,"env"))replacement="environ";
                else if((family==2||family==7)&&context_equal(a+i,end-i,"aprox"))replacement="aproximadamente";
                else if(family==5&&context_equal(a+i,end-i,"ca"))replacement="circa";
            }
            if(!disabled&&family==3&&end-i==1&&a[i]=='M'&&
               context_upper_at(a,n,next,utf8))replacement="Monsieur";
            if(replacement) {
                size_t after=end+1;
                /* The input admission pass can insert an extra space after
                 * a single-letter full stop to preserve sentence boundaries.
                 * An identified title is not such a boundary. */
                if(end-i==1&&after+1<n&&a[after]==' '&&a[after+1]==' '&&
                   map[after]==map[after+1])++after;
                if(context_replace(&b,a,map,&copied,i,after,
                   (const unsigned char *)replacement,strlen(replacement)))goto fail;
                i=after;continue;
            }
        }
        /* A raw or spoken closing enclosure may be attached to a state code
         * before the provider's address grammar runs. Preserve that boundary
         * without removing the symbol or overriding personal entries. */
        if(english&&!disabled&&end-i==2&&a[i]>='A'&&a[i]<='Z'&&a[i+1]>='A'&&a[i+1]<='Z') {
            const char *name=reloq_state_name(a+i);
            size_t next=context_next(a,n,end,utf8);
            size_t quote_at=0;uint32_t quote=0;
            size_t enclosure_end=context_enclosure_after(a,n,end,utf8,&quote_at,&quote);
            if(name&&(context_spoken_quote_end(a,n,i,next)>next||enclosure_end)&&
               context_state_location(a,n,i,end,1,utf8)&&
               !context_protected_impl(a,map,n,i,end,marks,options,english,utf8,disabled,
                   reloq61_dictionary_context_community(options.dictionary)&&
                   !reloq61_dictionary_context_personal(options.dictionary,a[i],a[i+1]))) {
                /* An attached single closing quote is otherwise parsed as
                 * a possessive on the expanded state name. At spoken-symbol
                 * levels the host already supplies its name separately. */
                size_t after=end;
                if(quote_at==end&&(quote=='\''||quote==0x2018||quote==0x2019||
                   quote==0x201a||quote==0x201b)&&
                   !wordseg_mark_inside(marks,map[i],map[enclosure_end])&&
                   (!options.protected_text||map[end]>=options.protected_length||
                    !options.protected_text[map[end]]))after=enclosure_end;
                if(context_replace(&b,a,map,&copied,i,after,(const unsigned char *)name,strlen(name)))goto fail;
                i=after;continue;
            }
        }
        /* Word segmentation may have separated a formula's initial ASCII
         * letters from its count. A synthetic space shares the digit's
         * source position, unlike a space the caller actually supplied. */
        int chinese_number=family==6&&end+1<n&&a[end]==' '&&
            a[end+1]>='0'&&a[end+1]<='9'&&map[end]==map[end+1];
        if(!disabled&&end-i==2&&a[i]>='A'&&a[i]<='Z'&&a[i+1]>='A'&&a[i+1]<='Z'&&
           (english||family==6||family==10||family==18)&&
           !(i&&a[i-1]=='-')&&!(end<n&&(a[end]=='-'||a[end]=='\''))&&
           context_state(a+i,family,chinese_native||chinese_number)&&!context_state_location(a,n,i,end,english,utf8)&&
           !context_protected_impl(a,map,n,i,end,marks,options,english,utf8,disabled,
               english&&reloq61_dictionary_context_community(options.dictionary)&&
               !reloq61_dictionary_context_personal(options.dictionary,a[i],a[i+1]))) {
            unsigned char replacement[32];size_t used=0;
            if(english||(family==6&&(chinese_native||chinese_number))) {
                /* In English, spelling mode keeps I and A as letter names
                 * instead of weakening them as the words "I" and "a". */
                const char *prefix=english?"`ts2 ":"`da0 ";
                const char *suffix=english?" `ts0":" `da1";
                memcpy(replacement+used,prefix,5);used+=5;
                memcpy(replacement+used,a+i,2);used+=2;
                memcpy(replacement+used,suffix,5);used+=5;*trusted_tags=1;
            } else {
                /* Korean and the Greek/Chinese English donor ignore scoped
                 * dictionary controls. Use the same language's letter names. */
                replacement[used++]=a[i];replacement[used++]=' ';replacement[used++]=a[i+1];
            }
            if(context_replace(&b,a,map,&copied,i,end,replacement,used))goto fail;
        }
        i=end;
    }
    if(context_finish(&b,text,source,length,copied))goto fail;
    return 0;
fail:free(b.bytes);free(b.map);return -1;
}

/* Main text aliases are resolved once before grammar, including components
 * of a hyphenated word. Root and phonetic Main entries remain native. */
static int german_main_input(unsigned char **text,size_t **source,size_t *length,int tags)
{
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct german_shared_buffer b={0};int spelling=0,changed=0;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,0);
        if(t.length&&(tags||t.kind==RELOQ_TAG_SPR)) {
            if(t.kind==RELOQ_TAG_SPELL)spelling=t.value;
            if(t.kind==RELOQ_TAG_SPELL&&(!b.used||b.bytes[b.used-1]!=' ')) {
                if(german_shared_append(&b,(const unsigned char *)" ",NULL,1,map[i]))goto fail;
                changed=1;
            }
            if(german_shared_append(&b,a+i,map+i,t.length,0))goto fail;
            if(t.kind==RELOQ_TAG_SPELL&&(i+t.length==n||a[i+t.length]!=' ')) {
                if(german_shared_append(&b,(const unsigned char *)" ",NULL,1,map[i+t.length]))goto fail;
                changed=1;
            }
            i+=t.length;continue;
        }
        if(spelling||!german_word_byte(a[i])) {
            if(german_shared_append(&b,a+i,map+i,1,0))goto fail;
            ++i;continue;
        }
        size_t end=i;
        while(end<n&&(german_word_byte(a[end])||
            (a[end]=='-'&&end+1<n&&german_word_byte(a[end+1]))))++end;
        while(i<end) {
            size_t stop=end;const char *value=reloq61_dictionary_main_text(a+i,stop-i);
            if(!value){stop=i;while(stop<end&&a[stop]!='-')++stop;
                value=reloq61_dictionary_main_text(a+i,stop-i);}
            size_t value_length=value?strlen(value):0,utf8_length=0;
            unsigned char utf8[1537];
            if(value&&value_length<=512&&!reloq_cp1252_decode((const unsigned char *)value,
                    value_length,utf8,sizeof utf8,&utf8_length,NULL)) {
                if(german_shared_append(&b,(const unsigned char *)value,NULL,value_length,map[i]))goto fail;
                changed=1;
            } else if(german_shared_append(&b,a+i,map+i,stop-i,0))goto fail;
            i=stop;
            if(i<end){if(german_shared_append(&b,a+i,map+i,1,0))goto fail;++i;}
        }
    }
    if(!changed){free(b.bytes);free(b.map);return 0;}
    if(german_shared_append(&b,(const unsigned char *)"",NULL,0,n))goto fail;
    b.bytes[b.used]=0;b.map[b.used]=map[n];
    free(*text);free(*source);*text=b.bytes;*source=b.map;*length=b.used;return 0;
fail:free(b.bytes);free(b.map);return -1;
}

extern const struct reloq_lexicon_resolver *reloq61_dictionary_resolver(void);
extern void reloq61_dictionary_resolver_release(const struct reloq_lexicon_resolver *);
extern const struct reloq_lexicon *reloq61_dictionary_overlay_current(void);

static unsigned char german_compound_lower(unsigned char c)
{
    return ((c>='A'&&c<='Z')||(c>=0xc0&&c<=0xde&&c!=0xd7))?
        (unsigned char)(c+32):c;
}

/* Protect both the first term and the head. Otherwise the grammar can
 * split a complex head such as Warteschlange a second time, or strip the
 * apparent ending -er in Web-Browser before the dictionary lookup. */
static const struct reloq_lexicon_override *german_compound_part(
    const struct reloq_lexicon *overlay,const unsigned char *start,size_t offset,size_t length)
{
    const unsigned char *word=start+offset;
    const struct reloq_lexicon_override *entry=NULL;
    if(reloq_lexicon_find_override(overlay,word,length,&entry)==1)return entry;
    if(!offset)return reloq61_german_computer_noun(word,length);
    /* In App-Store-Update the last part can require a replacement. Keep
     * the English pronunciation of Store local to this pair of parts. */
    if(offset>=4 && (offset==4||start[offset-5]=='-') &&
       context_equal(word-4,4,"app-") && context_equal(word,length,"store")) {
        static const unsigned char phones[]="`[.1stor]";
        static const struct reloq_lexicon_override store={
            (const unsigned char *)"store",5,phones,sizeof phones-1};
        return &store;
    }
    return reloq61_german_computer_part(word,length);
}

/* Compare the complete native pronunciation with the resolved compound,
 * even when an initialism makes it span several SPR groups. Compound stress
 * is chosen by the native sentence planner, so compare phones rather than
 * copying the isolated token's stress or its phrase marks into the sentence. */
struct compound_phone_cursor {
    const unsigned char *text;
    size_t length,scan,begin,end;
    struct reloq_german_spr_cursor group;
    int inside;
};
static int compound_phone_next(struct compound_phone_cursor *c,enum reloq_german_phone *phone)
{
    for(;;) {
        if(c->inside) {
            struct reloq_german_spr_event event;
            int rc=reloq_german_spr_next(c->text+c->begin,c->end-c->begin,&c->group,&event);
            if(rc<0)return -1;
            if(!rc){c->inside=0;c->scan=c->end;continue;}
            if(event.kind==RELOQ_DE_SPR_PHONE){*phone=event.phone;return 1;}
            continue;
        }
        while(c->scan+1<c->length&&!(c->text[c->scan]=='`'&&c->text[c->scan+1]=='['))++c->scan;
        if(c->scan+1>=c->length)return 0;
        c->begin=c->scan;
        const unsigned char *close=memchr(c->text+c->begin+2,']',c->length-c->begin-2);
        if(!close)return -1;
        c->end=(size_t)(close-c->text)+1;
        memset(&c->group,0,sizeof c->group);c->inside=1;
    }
}
static int german_same_phones(const unsigned char *native,size_t length,
    const unsigned char *preferred,size_t preferred_length)
{
    struct compound_phone_cursor a={.text=native,.length=length};
    struct compound_phone_cursor b={.text=preferred,.length=preferred_length};
    int count=0;
    for(;;) {
        enum reloq_german_phone x,y;
        int ax=compound_phone_next(&a,&x),by=compound_phone_next(&b,&y);
        if(ax<0||by<0||ax!=by)return 0;
        if(!ax)return count>0;
        if(x!=y)return 0;
        ++count;
    }
}

static int german_native_compound_matches(const unsigned char *word,size_t length,
    const unsigned char *preferred,size_t preferred_length)
{
    if(!length||length>=256)return 0;
    char input[256],native[8192]={0};memcpy(input,word,length);input[length]=0;
    struct reloq61_request q={.language=0x40000,.annotations=1,.phonemes_only=1,
        .voice={0,50,65,30,0,0,50,100},.text=input,
        .phonemes=native,.phonemes_capacity=sizeof native};
    struct reloq61_result result={0};
    if(reloq61_generate(&q,&result)||result.error||result.unsupported||
       result.phonemes_length>=sizeof native)return 0;
    return german_same_phones((const unsigned char *)native,result.phonemes_length,
                               preferred,preferred_length);
}

/* An initialism may already consist of several native words. If its
 * dictionary constituent still needs an explicit pronunciation, retain the
 * original components and replace just that constituent. A written hyphen
 * adjacent to an SPR group becomes a word separator, otherwise the lexer
 * would speak the hyphen as a separate punctuation symbol. */
static int german_append_compound_parts(struct german_shared_buffer *b,
    const unsigned char *a,const size_t *map,size_t begin,size_t end,
    const struct reloq_lexicon *overlay)
{
    struct part {size_t from,to;const struct reloq_lexicon_override *entry;} parts[128];
    size_t count=0;
    for(size_t at=begin;at<end;) {
        if(count==sizeof parts/sizeof *parts)return -1;
        size_t stop=at;while(stop<end&&a[stop]!='-')++stop;
        const struct reloq_lexicon_override *entry=german_compound_part(overlay,a+begin,at-begin,stop-at);
        parts[count++]=(struct part){at,stop,entry};
        at=stop<end?stop+1:end;
    }
    for(size_t j=0;j<count;++j) {
        if(j) {
            unsigned char separator=parts[j-1].entry||parts[j].entry?' ':'-';
            if(german_shared_append(b,&separator,NULL,1,map[parts[j].from-1]))return -1;
        }
        if(parts[j].entry) {
            if(german_shared_append(b,parts[j].entry->spr,NULL,
                parts[j].entry->spr_length,map[parts[j].from]))return -1;
        } else if(german_shared_append(b,a+parts[j].from,map+parts[j].from,
                    parts[j].to-parts[j].from,0))return -1;
    }
    return 0;
}

/* Ask the native grammar for the phones of the compound with the caller's
 * explicit components substituted. This supplies only a comparison target:
 * actual surrounding sentence analysis always stays in the native path. */
static int german_native_compound_preferred(const unsigned char *text,const size_t *map,
    size_t begin,size_t end,const struct reloq_lexicon *overlay,
    unsigned char **out,size_t *out_length,int *native_word)
{
    struct german_shared_buffer input={0};
    if(german_append_compound_parts(&input,text,map,begin,end,overlay)) {
        free(input.bytes);free(input.map);return -2;
    }
    if(!input.bytes){free(input.map);return 1;}
    input.bytes[input.used]=0;
    unsigned char *phones=malloc(8192);
    if(!phones){free(input.bytes);free(input.map);return -2;}
    struct reloq61_request q={.language=0x40000,.annotations=1,.phonemes_only=1,
        .voice={0,50,65,30,0,0,50,100},.text=(char *)input.bytes,
        .phonemes=(char *)phones,.phonemes_capacity=8192};
    struct reloq61_result result={0};
    int failed=reloq61_generate(&q,&result)||result.error||result.unsupported||
        result.phonemes_length>=8192;
    free(input.bytes);free(input.map);
    if(failed){free(phones);return 1;}
    phones[result.phonemes_length]=0;
    /* If the original compound is one native lexical word, preserve that
     * shape when a component needed explicit replacement. Separate SPR
     * groups can otherwise change the word focus and index positions. */
    if(end-begin<256) {
        char original[256],native[8192]={0};
        memcpy(original,text+begin,end-begin);original[end-begin]=0;
        q.text=original;q.phonemes=native;q.phonemes_capacity=sizeof native;
        struct reloq61_result original_result={0};
        if(!reloq61_generate(&q,&original_result)&&!original_result.error&&
           !original_result.unsupported&&original_result.phonemes_length<sizeof native) {
            const char *first=strstr(native,"`[");
            const char *next=first?strstr(first+2,"`["):NULL;
            /* Keep native compound stress when a supplied root has the
             * same phones. An isolated Download has a secondary stress
             * that belongs on Verlauf in the complete compound. */
            if(first&&!next&&german_same_phones((const unsigned char *)native,
                original_result.phonemes_length,phones,result.phonemes_length)) {
                *native_word=1;
                memcpy(phones,native,original_result.phonemes_length+1);
                *out=phones;*out_length=original_result.phonemes_length;return 0;
            }
            size_t candidate_groups=0;
            for(const char *p=(const char *)phones;(p=strstr(p,"`["))!=NULL;p+=2)
                ++candidate_groups;
            int merge=first&&(!next||candidate_groups==2);
            if(first&&!merge&&candidate_groups>2) {
                /* Main entries can make the raw grammar spell out the
                 * hyphens, so its group count is not a word count. A
                 * component that is itself a multiword initialism must
                 * stay separate; otherwise retain one compound group. */
                merge=1;
                for(size_t at=begin;at<end&&merge;) {
                    size_t stop=at;while(stop<end&&text[stop]!='-')++stop;
                    /* A later isolated letter is an initialism boundary,
                     * even though its own pronunciation has one group. */
                    if(at>begin&&stop-at==1&&german_letter(text[at])){merge=0;break;}
                    const struct reloq_lexicon_override *entry=
                        german_compound_part(overlay,text+begin,at-begin,stop-at);
                    if(entry) {
                        size_t groups=0;
                        for(size_t k=0;k+1<entry->spr_length;++k)
                            if(entry->spr[k]=='`'&&entry->spr[k+1]=='[')++groups;
                        if(groups!=1)merge=0;
                    } else {
                        char part[256];size_t n=stop-at;
                        if(!n||n>=sizeof part){merge=0;break;}
                        memcpy(part,text+at,n);part[n]=0;
                        memset(native,0,sizeof native);q.text=part;
                        struct reloq61_result part_result={0};
                        if(reloq61_generate(&q,&part_result)||part_result.error||
                           part_result.unsupported||part_result.phonemes_length>=sizeof native) {
                            merge=0;break;
                        }
                        const char *one=strstr(native,"`[");
                        if(!one||strstr(one+2,"`["))merge=0;
                    }
                    at=stop<end?stop+1:end;
                }
            }
            if(merge) {
                unsigned char *merged=malloc(8192);size_t used=2,groups=0;
                if(!merged){free(phones);return -2;}
                merged[0]='`';merged[1]='[';
                const char *scan=(const char *)phones,*open;
                while((open=strstr(scan,"`["))!=NULL) {
                    const char *close=strchr(open+2,']');
                    if(!close||used+(size_t)(close-open)>=8192){groups=0;break;}
                    for(const char *p=open+2;p<close;++p) {
                        unsigned char c=(unsigned char)*p;
                        if(groups&&c=='1'&&p>open+2&&p[-1]=='.')c='2';
                        merged[used++]=c;
                    }
                    ++groups;scan=close+1;
                }
                if(groups>1) {
                    merged[used++]=']';merged[used]=0;
                    free(phones);phones=merged;result.phonemes_length=used;
                } else free(merged);
            }
        }
    }
    *out=phones;*out_length=result.phonemes_length;return 0;
}

/* Keep the original byte offsets when joining a known compound. Treating
 * the hyphen as a separate morpheme delays an index before the second
 * constituent until the end of the word. */
static size_t german_compound_prefix(const unsigned char *word,size_t length)
{
    static const char *const forms[]={"multi-touch-screen","multitouch-screen","multi-touch","touch-screen","app-store"};
    for(size_t i=0;i<sizeof forms/sizeof *forms;++i) {
        size_t j=0;
        while(j<length&&forms[i][j]) {
            unsigned char c=word[j];
            if(c>='A'&&c<='Z')c+='a'-'A';
            if(c!=(unsigned char)forms[i][j])break;
            ++j;
        }
        if(!forms[i][j]&&(j==length||german_letter(word[j])||word[j]=='-'))return j;
    }
    return 0;
}

/* A native compound can split a final dictionary constituent as an inflected
 * stem before Root lookup. When a supplied entry is missing from the complete
 * pronunciation, resolve just that lexical token with the existing compound
 * rules. The surrounding sentence remains in the native sentence planner. */
static int german_dictionary_compound_input(unsigned char **text,size_t **source,size_t *length,int tags)
{
    const struct reloq_lexicon_resolver *resolver=reloq61_dictionary_resolver();
    const struct reloq_lexicon *overlay=reloq61_dictionary_overlay_current();
    if(!memchr(*text,'-',*length))return 0;
    struct reloq_lexicon empty={0};if(!overlay)overlay=&empty;
    const struct reloq_lexicon_resolver *previous=reloq_lexicon_resolver_scope(resolver);
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct german_shared_buffer b={0};int changed=0,spelling=0,status=0;
    struct reloq61_text_options options=reloq61_text_options_current();
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,0);
        if(t.length&&(tags||t.kind==RELOQ_TAG_SPR||t.kind==RELOQ_TAG_PROMINENCE)) {
            if(tags&&t.kind==RELOQ_TAG_SPELL)spelling=t.value;
            if(tags&&t.kind==RELOQ_TAG_DICTIONARY)options.dictionary_disabled=!t.value;
            if(changed&&german_shared_append(&b,a+i,map+i,t.length,0)){status=-1;break;}
            i+=t.length;continue;
        }
        if(spelling||!german_word_byte(a[i])||(i&&german_word_byte(a[i-1]))) {
            if(changed&&german_shared_append(&b,a+i,map+i,1,0)){status=-1;break;}
            ++i;continue;
        }
        size_t end=i;while(end<n&&(german_word_byte(a[end])||
            (a[end]=='-'&&end+1<n&&german_word_byte(a[end+1]))))++end;
        int has_hyphen=memchr(a+i,'-',end-i)!=NULL,lexical=0,defaults=0;
        size_t computer_prefix=0;
        const struct reloq_lexicon_override *whole=NULL;
        /* The abbreviation switch does not disable Main/Root entries. */
        if(has_hyphen&&end-i<256)
            (void)reloq_lexicon_find_override(overlay,a+i,end-i,&whole);
        if(has_hyphen&&!whole&&end-i<256) {
            for(size_t at=i;at<end;) {
                size_t stop=at;while(stop<end&&a[stop]!='-')++stop;
                const struct reloq_lexicon_override *entry=NULL;
                if(at==i&&stop<end&&reloq61_german_computer_noun(a+at,stop-at)&&
                   reloq61_german_computer_head(a+stop+1,end-stop-1)) {
                    computer_prefix=stop-i;defaults=1;
                }
                if(reloq_lexicon_find_override(overlay,a+at,stop-at,&entry)==1){lexical=1;break;}
                if(at>i&&reloq61_german_computer_part(a+at,stop-at))defaults=1;
                at=stop<end?stop+1:end;
            }
        }
        if(has_hyphen&&!whole&&!lexical&&end-i<256) {
            size_t prefix=german_compound_prefix(a+i,end-i);
            if(prefix&&(!defaults||!memchr(a+i+prefix,'-',end-i-prefix))) {
                if(!changed){if(german_shared_append(&b,a,map,i,0)){status=-1;break;}changed=1;}
                size_t start=i;
                for(size_t at=i;at<i+prefix;++at)if(a[at]=='-') {
                    if(german_shared_append(&b,a+start,map+start,at-start,0)){status=-1;break;}
                    start=at+1;
                }
                if(status||german_shared_append(&b,a+start,map+start,end-start,0)){status=-1;break;}
                i=end;continue;
            }
        }
        unsigned char *preferred=NULL;size_t preferred_n=0;
        unsigned char native[4096];size_t native_n=0;
        unsigned char parts[RELOQ61_COMPOUND_CAPACITY];
        int native_word=0;
        if(lexical||defaults) {
            struct reloq61_text_options previous_options=reloq61_text_options_scope(options);
            int result=german_native_compound_preferred(a,map,i,end,overlay,&preferred,&preferred_n,&native_word);
            reloq61_text_options_scope(previous_options);
            if(result==-2){free(preferred);status=-1;break;}
            if(result) {free(preferred);preferred=NULL;}
        }
        /* The native lexer splits at the hyphen before its Root lookup. A
         * complete explicit entry must therefore win before composition. */
        const unsigned char *pron=whole?whole->spr:NULL;
        size_t pron_n=whole?whole->spr_length:0;
        if(preferred) {
            /* If the real native pronunciation already contains the
             * supplied constituent phones, keep the original spelling for
             * sentence analysis. Replacing it with isolated SPR groups can
             * move the sentence focus onto an acronym in a longer compound. */
            struct reloq61_text_options previous_options=reloq61_text_options_scope(options);
            int matches=native_word||
                german_native_compound_matches(a+i,end-i,preferred,preferred_n);
            /* For a written separator the closed form can already have
             * the correct phones, e.g. the linking s in Verlaufsordner.
             * Accept it only if it agrees with the resolved constituents. */
            if(!matches&&computer_prefix&&end-i<sizeof parts) {
                memcpy(parts,a+i,computer_prefix);
                memcpy(parts+computer_prefix,a+i+computer_prefix+1,end-i-computer_prefix-1);
                native_word=german_native_compound_matches(parts,end-i-1,preferred,preferred_n);
            }
            reloq61_text_options_scope(previous_options);
            if(matches) {
                free(preferred);preferred=NULL;
            }
        }
        if(preferred&&native_word) {
            /* A written hyphen may have a regular closed pronunciation.
             * Keep the original marker convention for this spelling. */
            pron=parts;pron_n=end-i-1;
        } else if(preferred) {
            const unsigned char *open=(const unsigned char *)strstr((char *)preferred,"`[");
            const unsigned char *close=open?(const unsigned char *)strchr((char *)open,']'):NULL;
            if(open&&close) {
                if(!strstr((char *)close+1,"`[")) {
                    pron=open;pron_n=(size_t)(close+1-open);
                    if(reloq_rules61_word(0x40000,a+i,end-i,native,sizeof native,&native_n)==1&&
                       native_n==pron_n&&!memcmp(native,pron,pron_n))pron=NULL;
                } else if(has_hyphen) {
                    /* Keep the native letter/word structure visible to
                     * sentence analysis, while retaining entries the native
                     * compound did not itself use. */
                    if(!changed){if(german_shared_append(&b,a,map,i,0)){free(preferred);status=-1;break;}changed=1;}
                    if(german_append_compound_parts(&b,a,map,i,end,overlay)){free(preferred);status=-1;break;}
                    free(preferred);i=end;continue;
                }
            }
        }
        if(pron) {
            if(!changed){if(german_shared_append(&b,a,map,i,0)){free(preferred);status=-1;break;}changed=1;}
            for(size_t j=0;j<pron_n;++j) {
                /* Separate adjacent generated annotations. Without this,
                 * an initialism followed by another compound member can
                 * be interpreted as literal annotation characters. */
                if(j&&pron[j]=='`'&&pron[j-1]==']'&&
                   german_shared_append(&b,(const unsigned char *)" ",NULL,1,map[i])) {status=-1;break;}
                if(german_shared_append(&b,pron+j,NULL,1,map[i])) {status=-1;break;}
            }
            if(status){free(preferred);break;}
        } else if(changed&&german_shared_append(&b,a+i,map+i,end-i,0)){free(preferred);status=-1;break;}
        free(preferred);i=end;
    }
    reloq_lexicon_resolver_scope(previous);reloq61_dictionary_resolver_release(resolver);
    if(status){free(b.bytes);free(b.map);return -1;}
    if(!changed){free(b.bytes);free(b.map);return 0;}
    if(german_shared_append(&b,(const unsigned char *)"",NULL,0,n))goto fail_compound;
    b.bytes[b.used]=0;b.map[b.used]=map[n];free(*text);free(*source);
    *text=b.bytes;*source=b.map;*length=b.used;return 0;
fail_compound:free(b.bytes);free(b.map);return -1;
}

#include "reloq_german_er_compounds.inc"
#include "reloq_german_wachsen.inc"

/* Only an explicitly supplied pronunciation longer than the native lexer's
 * 100-letter token limit is projected early. All other text, compound parts
 * and sentence analysis still go through the ordinary native Root stage. */
static int german_long_overlay_input(unsigned char **text,size_t **source,size_t *length,int tags)
{
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct german_shared_buffer b={0};int spelling=0,changed=0;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,0);
        if(t.length&&(tags||t.kind==RELOQ_TAG_SPR||t.kind==RELOQ_TAG_PROMINENCE)) {
            if(tags&&t.kind==RELOQ_TAG_SPELL)spelling=t.value;
            if(changed&&german_shared_append(&b,a+i,map+i,t.length,0))goto fail;
            i+=t.length;continue;
        }
        size_t end=i;
        if(!spelling&&german_word_byte(a[i])&&(!i||!german_word_byte(a[i-1])))
            while(end<n&&german_word_byte(a[end]))++end;
        const struct reloq_lexicon_override *entry=end>i+100?
            reloq61_dictionary_long_override(a+i,end-i):NULL;
        if(entry) {
            if(!changed){if(german_shared_append(&b,a,map,i,0))goto fail;changed=1;}
            if(german_shared_append(&b,entry->spr,NULL,entry->spr_length,map[i]))goto fail;
            i=end;continue;
        }
        if(changed&&german_shared_append(&b,a+i,map+i,1,0))goto fail;
        ++i;
    }
    if(!changed){free(b.bytes);free(b.map);return 0;}
    if(german_shared_append(&b,(const unsigned char *)"",NULL,0,n))goto fail;
    b.bytes[b.used]=0;b.map[b.used]=map[n];
    free(*text);free(*source);*text=b.bytes;*source=b.map;*length=b.used;return 0;
fail:free(b.bytes);free(b.map);return -1;
}

static int german_currency_amount(const unsigned char *a,size_t start,size_t end)
{
    while(start<end&&(a[start]==' '||a[start]=='\t'||a[start]==0xa0))++start;
    if(start==end || (start&&german_word_byte(a[start-1])))return 0;
    size_t digits=0,group=0,groups=0;
    unsigned char first=a[start];
    for(size_t i=start;i<end;++i) {
        unsigned char ch=a[i];
        if(ch>='0'&&ch<='9'){++digits;++group;continue;}
        if(ch==',') {
            if(i+3!=end||a[i+1]<'0'||a[i+1]>'9'||a[i+2]<'0'||a[i+2]>'9')return 0;
            break;
        }
        if(ch!='.'&&ch!=' '&&ch!='\t'&&ch!=0xa0)return 0;
        if(!group || (groups?group!=3:group>3))return 0;
        ++groups;group=0;
        while(i+1<end&&(a[i+1]==' '||a[i+1]=='\t'||a[i+1]==0xa0))++i;
    }
    if(!group||(groups&&group!=3)||digits>12||(digits>1&&first=='0'))return 0;
    return 1;
}

/* Native German currency grammar recognizes a spaced euro sign as the
 * monetary form, while equivalent EUR/Euro spellings otherwise take its
 * ordinary decimal branch. Canonicalize only a unit directly following a
 * numeric token, after caller Main aliases and outside character spelling.
 * Keep source offsets for public index and word-control projection. */
static int german_currency_input(unsigned char **text,size_t **source,size_t *length,int tags)
{
    const unsigned char *a=*text;const size_t *map=*source,n=*length;
    struct german_shared_buffer b={0};int spelling=0,changed=0;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=tags?reloq_inline_tag_read(a+i,n-i,0):(struct reloq_inline_tag){0};
        if(t.length) {
            if(t.kind==RELOQ_TAG_SPELL)spelling=t.value;
            if(changed&&german_shared_append(&b,a+i,map+i,t.length,0))goto fail;
            i+=t.length;continue;
        }
        size_t unit=0;
        if(!spelling && a[i]==0x80)unit=1;
        else if(!spelling && n-i>=3 && (a[i]=='e'||a[i]=='E') &&
                (a[i+1]=='u'||a[i+1]=='U') && (a[i+2]=='r'||a[i+2]=='R')) {
            unit=3;
            if(i+unit<n && (a[i+unit]=='o'||a[i+unit]=='O'))++unit;
            if(i+unit<n && german_word_byte(a[i+unit]))unit=0;
        }
        size_t prior=i;
        while(prior && (a[prior-1]==' '||a[prior-1]=='\t'||a[prior-1]==0xa0))--prior;
        if(unit && prior && a[prior-1]>='0' && a[prior-1]<='9') {
            size_t start=prior;
            while(start && ((a[start-1]>='0'&&a[start-1]<='9')||
                            a[start-1]=='.'||a[start-1]==','))--start;
            while(start<prior&&a[start]=='.')++start;
            /* A group of exactly three digits can have another numeric group
             * before a space. Do not absorb an unrelated preceding number. */
            for(;;) {
                if(prior-start<3||a[start]<'0'||a[start]>'9'||
                   a[start+1]<'0'||a[start+1]>'9'||a[start+2]<'0'||a[start+2]>'9'||
                   (start+3<prior&&a[start+3]!=','&&a[start+3]!='.'))break;
                size_t before=start;
                while(before&&(a[before-1]==' '||a[before-1]=='\t'||a[before-1]==0xa0))--before;
                if(before==start||!before||a[before-1]<'0'||a[before-1]>'9')break;
                while(before&&((a[before-1]>='0'&&a[before-1]<='9')||a[before-1]=='.'))--before;
                if(!german_currency_amount(a,before,prior))break;
                start=before;
            }
            if(!german_currency_amount(a,start,prior))unit=0;
        } else unit=0;
        const int needs_space=unit && prior==i;
        const int convert=unit && (a[i]!=0x80 || needs_space);
        if(convert) {
            if(!changed) {
                if(german_shared_append(&b,a,map,i,0))goto fail;
                changed=1;
            }
            if(needs_space && german_shared_append(&b,(const unsigned char *)" ",NULL,1,map[i]))goto fail;
            const unsigned char euro=0x80;
            if(german_shared_append(&b,&euro,NULL,1,map[i]))goto fail;
            i+=unit;continue;
        }
        if(changed&&german_shared_append(&b,a+i,map+i,1,0))goto fail;
        ++i;
    }
    if(!changed){free(b.bytes);free(b.map);return 0;}
    if(german_shared_append(&b,(const unsigned char *)"",NULL,0,n))goto fail;
    b.bytes[b.used]=0;b.map[b.used]=map[n];
    free(*text);free(*source);*text=b.bytes;*source=b.map;*length=b.used;return 0;
fail:free(b.bytes);free(b.map);return -1;
}

int reloq_rules61_phonemes(int language,const unsigned char *text,size_t length,
    int tags,const int voice[8],const struct reloq61_mark *indices,size_t count,
    reloq61_phoneme_sink sink,reloq61_index_sink index_sink,void *context)
{
    unsigned char *input=NULL;size_t *map=NULL,n=0;
    int family=language>>16;
    int status=english_input(text,length,tags,
        family==6||family==8||family==10||family==18,&input,&map,&n);
    if(status)return status;
    /* The three contour controls act solely on the rendered F0. Do not
     * feed them to a phoneme-only request as words or voice changes. */
    if(tags) {
        size_t out=0;
        for(size_t i=0;i<n;) {
            struct reloq_inline_tag t=reloq_inline_tag_read(input+i,n-i,1);
            size_t take=t.length?t.length:1;
            if(!reloq_intonation_tag(t.kind)) {
                if(out!=i) {
                    memmove(input+out,input+i,take);
                    memmove(map+out,map+i,take*sizeof *map);
                }
                out+=take;
            }
            i+=take;
        }
        if(out<n){input[out]=0;map[out]=map[n];n=out;}
    }
    struct wordseg_marks wordseg_marks={.phoneme=indices,.phoneme_count=count};
    int trusted_tags=0;
    if(context_before_wordseg(&input,&map,&n,language,&wordseg_marks)||
       wordseg_input(&input,&map,&n,language,&wordseg_marks)||
       context_abbreviations_input(&input,&map,&n,language,&wordseg_marks,&trusted_tags)) {
        free(input);free(map);return -2;
    }
    if(trusted_tags)tags=1;
    if(large_number_input(&input,&map,&n,language,tags)){free(input);free(map);return -2;}
    if(family==1)reloq_english_currency_case(input,n,tags);
    if(language==0x40000) {
        german_compact_input(input,map,&n,tags);
        if(german_main_input(&input,&map,&n,tags)){free(input);free(map);return -2;}
        if(german_dictionary_compound_input(&input,&map,&n,tags)){free(input);free(map);return -2;}
        if(german_er_compound_input(&input,&map,&n,tags)){free(input);free(map);return -2;}
        if(german_wachsen_input(input,n,tags)){free(input);free(map);return -2;}
        if(german_long_overlay_input(&input,&map,&n,tags)){free(input);free(map);return -2;}
        if(german_currency_input(&input,&map,&n,tags)){free(input);free(map);return -2;}
    }
    struct reloq61_mark *marks=count?malloc(count*sizeof *marks):NULL;
    if(count&&!marks){free(input);free(map);return -2;}
    size_t at=0;
    for(size_t i=0;i<count;++i) {
        if(indices[i].offset>length||(i&&indices[i].offset<indices[i-1].offset)) {
            free(input);free(map);free(marks);return -1;
        }
        while(at<n&&map[at]<indices[i].offset)++at;
        marks[i]=indices[i];marks[i].offset=at;
    }
    struct reloq61_request q={.language=language,.annotations=1,.phonemes_only=1,
        .text=(char *)input,.marks=marks,.mark_count=count,
        .phoneme_indices=1,.index=index_sink,.context=context};
    memcpy(q.voice,voice,sizeof q.voice);
    struct reloq61_result result={0};
    struct context_dictionary_admission dictionary_admission;
    struct reloq61_dictionary_filter filter={0};
    if(family==1&&reloq61_dictionary_context_community(reloq_wordseg_current().dictionary)) {
        context_dictionary_admission_init(&dictionary_admission,input,map,n,&wordseg_marks);
        filter=(struct reloq61_dictionary_filter){context_dictionary_skip,&dictionary_admission};
    }
    struct reloq61_dictionary_filter previous_filter=reloq61_dictionary_filter_scope(filter);
    status=reloq61_generate_phonemes(&q,&result,sink,context);
    reloq61_dictionary_filter_scope(previous_filter);
    free(input);free(map);free(marks);return status;
}

/* Each word is analyzed for this request. No word or pronunciation result
 * survives in thread-local storage. */
int reloq_rules61_word(int language,const unsigned char *word,size_t length,
    unsigned char *out,size_t capacity,size_t *written)
{
    if(!word||!written||(!out&&capacity))return -1;
    if(!length||length>=256)return 0;
    unsigned char bytes[256],spr[2048];size_t bytes_n=0,n=0;char phonemes[4096];
    if(language==0x40000) {memcpy(bytes,word,length);bytes[length]=0;bytes_n=length;}
    else if(reloq_german_input_encode(word,length,bytes,sizeof bytes,&bytes_n,NULL))return 0;
    struct reloq61_request q={.language=language,.annotations=1,.phonemes_only=1,
        .voice={0,50,65,30,0,0,50,100},.text=(char *)bytes,
        .phonemes=phonemes,.phonemes_capacity=sizeof phonemes};
    struct reloq61_result r;
    if(reloq61_generate(&q,&r))return 0;
    char *a=strstr(phonemes,"`["),*b=a?strchr(a,']'):NULL;
    if(!a||!b||strstr(b+1,"`[")||(size_t)(b+1-a)>=sizeof spr)return 0;
    n=(size_t)(b+1-a);memcpy(spr,a,n);spr[n]=0;
    int status;
    if(language==0x40000)status=reloq_german_lexicon_validate_spr(spr,n,NULL)==1;
    else {
        struct reloq_english_phone *p=NULL;size_t count=0;
        int parsed=language==0x10001?reloq_english_parse_british(spr,n,&p,&count,NULL):
            reloq_english_parse(spr,n,&p,&count,NULL);
        status=!parsed&&count>0;free(p);
    }
    if(!status)return 0;
    *written=n;if(capacity<=n)return -2;
    memcpy(out,spr,n+1);return 1;
}

struct rule_span {
    struct reloq61_curve curve[62];
    struct reloq61_curve male_af;
    int af_marked;
    int32_t from,to,volume,step,pitch,native_pitch,speed,slow_wpm;
    int64_t tick,pitch_tick;size_t pitch_source;
    struct reloq_german_voice_model model;
};
struct quiet_cut { int64_t from,to,after; int milliseconds,trim_onset; };
/* Internal marker IDs 0..7 are the native voice fields, 8 and 9
 * carry slow speed and pitch glide. Contour controls travel beside words. */
enum { CONTROL_F0_MIN=10, CONTROL_F0_MAX, CONTROL_F0_RANGE, CONTROL_F0_CONTOUR };
static int contour_parameter(enum reloq_inline_kind kind)
{
    switch(kind) {
    case RELOQ_TAG_F0_MIN:return CONTROL_F0_MIN;
    case RELOQ_TAG_F0_MAX:return CONTROL_F0_MAX;
    case RELOQ_TAG_F0_RANGE:return CONTROL_F0_RANGE;
    case RELOQ_TAG_F0_CONTOUR:return CONTROL_F0_CONTOUR;
    default:return -1;
    }
}
static void set_contour(struct reloq_intonation *c,int parameter,int value)
{
    if(parameter==CONTROL_F0_MIN)c->minimum_hz=value;
    else if(parameter==CONTROL_F0_MAX)c->maximum_hz=value;
    else if(parameter==CONTROL_F0_RANGE)c->range_percent=value;
    else if(parameter==CONTROL_F0_CONTOUR)c->contour=value;
}

struct rule_control { int64_t tick;size_t ordinal;int parameter,value,projected; };
struct cjk_pitch_marker { int code,pitch,native_pitch,volume,glide_ms; };
static int cjk_has_latin_words(const unsigned char *a,size_t n)
{
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.length){i+=t.length;continue;}
        unsigned c=a[i++];
        if((c>='A'&&c<='Z')||(c>='a'&&c<='z'))return 1;
    }
    return 0;
}
extern int reloq61_generate_with_pauses(const struct reloq61_request *,struct reloq61_result *,
    int,void (*)(void *,int64_t,int64_t,int64_t,size_t,int32_t),void *);
struct rule_playback;
struct rule_plan {
    struct rule_span *spans;size_t count,capacity;
    struct quiet_cut *cuts;size_t cut_count,cut_capacity;
    const int *pause_ms;
    const unsigned char *pause_text;
    const size_t *pause_map;
    size_t pause_length,pause_cursor,original_length;
    int64_t ticks,*indices;size_t index_count;
    int64_t pitch_tick;
    const size_t *control_sources;size_t pitch_source;
    const int *control_glides;
    struct rule_control *controls;size_t control_count,control_capacity,control_consumed;
    struct cjk_pitch_marker *pitch_markers;size_t pitch_marker_count;
    struct reloq_session *session;
    int language,memory,retracted_filter,retracted_st,word_volume,cjk_volume,managed_voice_controls,word_pitch,native_pitch,word_speed,german_af_markers,original_clock;
    struct reloq_german_voice_model word_model;
    int base_voice[8];
    struct contour_transfer *transfer;
    struct rule_playback *playback;
};
static int process_spans(struct rule_plan *,int final);
static void release_spans(struct rule_plan *);
static struct rule_span *new_span(struct rule_plan *s)
{
    if(reloq_session_cancelled(s->session))return NULL;
    release_spans(s);
    if(s->count==s->capacity) {
        size_t cap=s->capacity?s->capacity*2:16;
        if(cap<s->capacity||cap>SIZE_MAX/sizeof *s->spans){s->memory=1;return NULL;}
        void *n=realloc(s->spans,cap*sizeof *s->spans);
        if(!n){s->memory=1;return NULL;}s->spans=n;s->capacity=cap;
    }
    return s->spans+s->count++;
}
static int take_span(void *context,int32_t from,int32_t to,
    const struct reloq61_curve curves[62],int32_t volume)
{
    struct rule_plan *s=context;struct rule_span *f=new_span(s);
    if(!f)return 1;
    memcpy(f->curve,curves,sizeof f->curve);
    f->af_marked=0;
    if(s->german_af_markers) {
        struct reloq61_curve *c=f->curve+8;f->male_af=*c;
        if(c->val_l>=RELOQ61_DE_AF_MARK){c->val_l-=RELOQ61_DE_AF_MARK;f->male_af.val_l=c->val_l>2?c->val_l-2:0;f->af_marked=1;}
        if(c->val_r>=RELOQ61_DE_AF_MARK){c->val_r-=RELOQ61_DE_AF_MARK;f->male_af.val_r=c->val_r>2?c->val_r-2:0;f->af_marked=1;}
    }
    f->from=from;f->to=to;f->volume=s->cjk_volume&&volume>=10000?
        (volume-10000)/100:s->word_volume;f->step=1;f->tick=s->ticks;f->pitch=s->word_pitch;f->native_pitch=s->native_pitch;
    f->slow_wpm=s->cjk_volume&&volume>=10000?(volume-10000)%100:0;
    f->model=s->word_model;f->speed=s->word_speed;f->pitch_tick=s->pitch_tick;f->pitch_source=s->pitch_source;
    s->ticks+=to-from;return s->playback?process_spans(s,0):0;
}
/* General fallback for a provider window whose step is not one ms. */
static int take_frame(void *context,const int32_t p[62],int32_t volume)
{
    struct rule_plan *s=context;struct rule_span *f=new_span(s);
    if(!f)return 1;
    for(unsigned k=0;k<62;++k)f->curve[k]=(struct reloq61_curve){0,p[k],p[0],p[k]};
    f->af_marked=0;
    if(s->german_af_markers&&p[8]>=RELOQ61_DE_AF_FRAME) {
        int packed=p[8]-RELOQ61_DE_AF_FRAME;
        int ordinary=packed/RELOQ61_DE_AF_PACK,male=packed%RELOQ61_DE_AF_PACK;
        f->curve[8]=(struct reloq61_curve){0,ordinary,p[0],ordinary};
        f->male_af=(struct reloq61_curve){0,male,p[0],male};f->af_marked=1;
    }
    f->from=0;f->to=p[0];f->step=p[0];f->volume=s->cjk_volume&&volume>=10000?
        (volume-10000)/100:s->word_volume;f->tick=s->ticks;f->pitch=s->word_pitch;f->native_pitch=s->native_pitch;
    f->slow_wpm=s->cjk_volume&&volume>=10000?(volume-10000)%100:0;
    f->model=s->word_model;f->speed=s->word_speed;f->pitch_tick=s->pitch_tick;f->pitch_source=s->pitch_source;
    s->ticks+=p[0];return s->playback?process_spans(s,0):0;
}
static void take_index(void *context,int32_t index,int64_t tick)
{
    struct rule_plan *s=context;
    if(index>=0&&(size_t)index<s->index_count && s->indices[index]!=INT64_MAX &&
       s->indices[index]!=0)s->indices[index]=tick;
}
static void take_control(void *context,int parameter,int value,int64_t tick,size_t ordinal)
{
    struct rule_plan *s=context;
    if(s->control_count>=s->control_capacity||ordinal>=s->control_capacity){s->memory=1;return;}
    if(parameter==2) {
        /* A second, very close target may arrive after the first has been
         * projected. The earlier target cannot be applied after the later
         * one, even if its coarticulation window extends past this marker. */
        int changed=0;
        for(size_t i=s->control_consumed;i<s->control_count;++i) {
            struct rule_control *c=s->controls+i;
            if(c->parameter==2&&c->projected&&c->ordinal<ordinal&&c->tick>tick) {
                c->tick=tick;changed=1;
            }
        }
        if(changed)for(size_t i=s->control_consumed+1;i<s->control_count;++i) {
            struct rule_control c=s->controls[i];size_t j=i;
            while(j>s->control_consumed&&(s->controls[j-1].tick>c.tick||
                  (s->controls[j-1].tick==c.tick&&s->controls[j-1].ordinal>c.ordinal))) {
                s->controls[j]=s->controls[j-1];--j;
            }
            s->controls[j]=c;
        }
    }
    size_t at=s->control_count++;
    while(at>s->control_consumed&&(s->controls[at-1].tick>tick ||
        (s->controls[at-1].tick==tick&&s->controls[at-1].ordinal>ordinal))) {
        s->controls[at]=s->controls[at-1];--at;
    }
    s->controls[at]=(struct rule_control){tick,ordinal,parameter,value,0};
}
static int32_t curve_value(const struct reloq61_curve *c,int32_t at)
{
    if(c->val_l==c->val_r || c->at_l==c->at_r)return c->val_l;
    float offset=(float)(at-c->at_l);
    offset*=(float)(c->val_r-c->val_l);offset/=(float)(c->at_r-c->at_l);
    return (int32_t)((float)c->val_l+offset);
}
#include "reloq_contour_transfer.inc"

/* A native span has immutable endpoints. Prepare its constant controls once,
 * then evaluate only changing fields at the original integer frame times. */
struct span_controls {
    float fixed[62];
    unsigned char moving[61];
    unsigned count;
};
static void prepare_controls(const struct rule_span *span,struct span_controls *p)
{
    p->count=0;p->fixed[0]=(float)span->step;
    for(unsigned k=1;k<62;++k) {
        const struct reloq61_curve *c=span->curve+k;
        p->fixed[k]=(float)c->val_l;
        if(c->val_l!=c->val_r&&c->at_l!=c->at_r)p->moving[p->count++]=(unsigned char)k;
    }
}
static void read_controls(const struct span_controls *p,const struct rule_span *span,
    int32_t at,float controls[62])
{
    memcpy(controls,p->fixed,sizeof p->fixed);
    for(unsigned j=0;j<p->count;++j) {
        unsigned k=p->moving[j];controls[k]=(float)curve_value(span->curve+k,at);
    }
}
static int us_area_code(const unsigned char *a,size_t n,size_t j)
{
    if(j>=n || n-j<13 || a[j]!='(' || a[j+4]!=')')return 0;
    for(size_t i=j+1;i<j+4;++i)if(a[i]<'0'||a[i]>'9')return 0;
    size_t k=j+5;
    while(k<n && (a[k]==' '||a[k]=='\t'))++k;
    if(n-k<8 || a[k+3]!='-')return 0;
    for(size_t i=k;i<k+8;++i)if(i!=k+3 && (a[i]<'0'||a[i]>'9'))return 0;
    return n-k==8 || a[k+8]<'0' || a[k+8]>'9';
}

/* Interpret only a boundary already reported by the native rules. The
 * preceding word callback gives the start of the current source token.
 * Some languages report several boundaries at the same offset, especially
 * parentheses and continuous CJK text. Consume their marks in source order. */
static int pause_duration(struct rule_plan *s,size_t source)
{
    const unsigned char *a=s->pause_text;
    size_t n=s->pause_length;
    size_t i=source>s->pause_cursor?source:s->pause_cursor;
    int seen_word=0,space=0;
    while(i<n) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.length) {
            i+=t.length;
            if(t.kind==RELOQ_TAG_PAUSE && t.value>0) {
                s->pause_cursor=i;
                return -1; /* caller-specified break */
            }
            if(t.kind==RELOQ_TAG_SPR)seen_word=1;
            continue;
        }
        size_t begin=i;
        uint32_t cp=a[i++];
        if(cp>=128 && (s->cjk_volume||s->language==0x120000)) {
            size_t end=begin;
            if(reloq_utf8_next(a,n,&end,&cp)==1)i=end;
        }
        if(cp==' '||cp=='\t') {space=seen_word;continue;}
        if((cp=='.'||cp==','||cp==':'||cp=='-') && begin && i<n &&
           a[begin-1]>='0'&&a[begin-1]<='9'&&a[i]>='0'&&a[i]<='9')continue;
        int kind;
        switch(cp) {
        case '.':case 0x3002:case 0xff0e:
            kind=s->pause_map[begin]<s->original_length?RELOQ_ECI_PAUSE_PERIOD:RELOQ_ECI_PAUSE_OTHER;
            break;
        case ':':case 0xff1a:kind=RELOQ_ECI_PAUSE_COLON;break;
        case '!':case 0xff01:kind=RELOQ_ECI_PAUSE_EXCLAMATION;break;
        case '?':case 0xff1f:kind=RELOQ_ECI_PAUSE_QUESTION;break;
        case ',':case 0x3001:case 0xff0c:kind=RELOQ_ECI_PAUSE_COMMA;break;
        case ';':case 0xff1b:kind=RELOQ_ECI_PAUSE_SEMICOLON;break;
        case '(':case 0xff08:
            if(s->language==0x10000 && us_area_code(a,n,begin)) {
                s->pause_cursor=begin+5;
                /* The same group separator as in 555-555-5555. */
                return s->pause_ms[RELOQ_ECI_PAUSE_OTHER-RELOQ_ECI_PAUSE_PERIOD];
            }
            kind=RELOQ_ECI_PAUSE_OPEN_PAREN;break;
        case ')':case 0xff09:kind=RELOQ_ECI_PAUSE_CLOSE_PAREN;break;
        case '-':
            if(begin && i<n && a[begin-1]!=' ' && a[i]!=' ' && a[i]!='-')continue;
            /* fall through */
        case 0x96:case 0x97:case 0x2013:case 0x2014:kind=RELOQ_ECI_PAUSE_DASH;break;
        case '\n':case '\r':case 0x85:case 0x2026:kind=RELOQ_ECI_PAUSE_OTHER;break;
        default:
            if(space && !s->cjk_volume)return s->pause_ms[RELOQ_ECI_PAUSE_OTHER-RELOQ_ECI_PAUSE_PERIOD];
            seen_word=1;continue;
        }
        s->pause_cursor=i;
        return s->pause_ms[kind-RELOQ_ECI_PAUSE_PERIOD];
    }
    return s->pause_ms[RELOQ_ECI_PAUSE_OTHER-RELOQ_ECI_PAUSE_PERIOD];
}

/* A requested break adjacent to punctuation belongs to the caller. Its
 * first silent frames are not part of the punctuation pause. */
static int follows_with_break(const struct rule_plan *s)
{
    for(size_t i=s->pause_cursor;i<s->pause_length;) {
        unsigned char c=s->pause_text[i];
        if(c==' '||c=='\t'){++i;continue;}
        struct reloq_inline_tag t=reloq_inline_tag_read(s->pause_text+i,s->pause_length-i,1);
        if(!t.length)break;
        if(t.kind==RELOQ_TAG_PAUSE && t.value>0)return 1;
        i+=t.length;
    }
    return 0;
}
static void take_pause(void *context,int64_t from,int64_t to,int64_t after,size_t source,
                       int32_t factor)
{
    struct rule_plan *s=context;
    int ms=s->pause_ms?pause_duration(s,source):-1;
    if(to<=from)return;
    if(s->pause_ms) {
        if(ms<0 || ms==RELOQ_ECI_PAUSE_NATIVE || factor<=0)return;
        /* The native silence rule has just chosen this boundary. Use its
         * per-word fixed-point percentage (100.0000% at ECI speed 50),
         * including inline speed changes and WPM. Keep its ms rounding.
         * The product of 5000 and a slow voice factor needs 64 bits. */
        ms=(int)(((int64_t)ms*factor+500000)/1000000);
    } else if(to-from<=3)return;
    if(s->cut_count==s->cut_capacity) {
        size_t cap=s->cut_capacity?s->cut_capacity*2:8;
        if(cap<s->cut_capacity||cap>SIZE_MAX/sizeof *s->cuts){s->memory=1;return;}
        void *p=realloc(s->cuts,cap*sizeof *s->cuts);if(!p){s->memory=1;return;}
        s->cuts=p;s->cut_capacity=cap;
    }
    /* At maximum speed a real comma can have just three ticks. Retain
     * the release and still schedule the override at its last tick. */
    int64_t start=to-from>3?from+3:to-1;
    s->cuts[s->cut_count++]=(struct quiet_cut){start,to,after,ms,ms>=0&&!follows_with_break(s)};
}
/* Map original UTF-8 offsets to a complete SPR boundary. Inserting an
 * index inside a phoneme group would change the token stream. */
static size_t annotation_boundary(const unsigned char *a,size_t n,const size_t *map,size_t offset,size_t *cursor)
{
    if(!offset){*cursor=0;return 0;}
    size_t boundary=n;
    /* Source positions normally arrive in increasing order. Resume at the
     * unadjusted match, so each annotation token is scanned only once while
     * preserving the original punctuation and inside-word adjustments. */
    for(size_t j=*cursor;j<n;) {
        if(map[j]>=offset){boundary=j;break;}
        struct reloq_inline_tag t=reloq_inline_tag_read(a+j,n-j,1);
        j+=t.length?t.length:1;
    }
    *cursor=boundary;
    /* An AddText piece ending in punctuation lets the private ECI parser
     * finish a stretch before the following index arrives. Put the mark
     * at the preceding complete word edge, leaving punctuation and the
     * next text in one parser piece. This keeps the PCM independent of
     * source fragment/index positions. EOF is delivered after all audio. */
    while(boundary&&strchr(".,!?;:\n() \t",a[boundary-1]))--boundary;
    /* A source index within ordinary text belongs to the complete token.
       Native SPR groups were already skipped atomically above. */
    if(boundary&&boundary<n) {
        unsigned char previous=a[boundary-1],current=a[boundary];
        int left=(previous>='A'&&previous<='Z')||(previous>='a'&&previous<='z')||
            (previous>='0'&&previous<='9')||previous>=128||previous=='\'';
        int right=(current>='A'&&current<='Z')||(current>='a'&&current<='z')||
            (current>='0'&&current<='9')||current>=128||current=='\'';
        if(left&&right)while(boundary<n) {
            unsigned char c=a[boundary];
            if(!((c>='A'&&c<='Z')||(c>='a'&&c<='z')||
                 (c>='0'&&c<='9')||c>=128||c=='\''))break;
            ++boundary;
        }
    }
    return boundary;
}

/* CJK providers carry word-scoped volume in each acoustic span but do not
 * deliver private index events at the word's acoustic boundary. Use a
 * reserved stream of native volume annotations to carry pitch transitions;
 * the host restores the real volume before producing PCM. The marker values
 * stay in the native saturated-volume range, so they do not change the
 * native acoustic parameters of a word. */
static int cjk_pitch_input(unsigned char **input,size_t **source,size_t *length,
    const struct reloq_german_generic_pitch_mark *pitches,size_t pitch_count,
    size_t original_length,int initial_pitch,int initial_native_pitch,int initial_volume,
    int use_pitch_marks,int use_native_pitch,
    struct cjk_pitch_marker **markers,size_t *marker_count)
{
    unsigned char *a=*input;size_t *map=*source,n=*length,events=pitch_count;
    int has_pitch=pitch_count!=0;
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.kind==RELOQ_TAG_PITCH||t.kind==RELOQ_TAG_VOLUME||t.kind==RELOQ_TAG_PRESET) {
            if(events==SIZE_MAX)return -1;
            ++events;
            if(t.kind!=RELOQ_TAG_VOLUME)has_pitch=1;
        }
        i+=t.length?t.length:1;
    }
    if(!has_pitch)return 0;
    if(events>(SIZE_MAX-n-1)/64 || n+events*64+1>SIZE_MAX/sizeof *map ||
       events>SIZE_MAX/sizeof **markers)return -1;
    size_t capacity=n+events*64+1,out=0,count=0,pi=0;
    unsigned char *bytes=malloc(capacity);size_t *positions=malloc(capacity*sizeof *positions);
    struct cjk_pitch_marker *found=malloc(events*sizeof *found);
    if(!bytes||!positions||!found){free(bytes);free(positions);free(found);return -1;}
    int pitch=initial_pitch,native_pitch=initial_native_pitch,volume=initial_volume,code=initial_volume;
    int pending_glide=-1;
    for(size_t i=0;i<=n;) {
        while(pi<pitch_count && pitches[pi].annotation_offset<=map[i]) {
            size_t offset=pitches[pi].annotation_offset;int value=pitches[pi++].native_pitch;
            if(offset>original_length||value<0||value>100)goto invalid;
            if((!use_pitch_marks&&offset)||offset==original_length||value==pitch)continue;
            pitch=value;code=code<81||code>=100?81:code+1;
            found[count++]=(struct cjk_pitch_marker){code,pitch,native_pitch,volume,pending_glide};
            pending_glide=-1;
            int written=snprintf((char *)bytes+out,capacity-out,"`vv%d ",code);
            if(written<0||(size_t)written>=capacity-out)goto invalid;
            for(int j=0;j<written;++j)positions[out++]=offset;
        }
        if(i==n)break;
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        size_t size=t.length?t.length:1;
        if(t.kind==RELOQ_TAG_F0_GLIDE) {
            /* The next existing acoustic pitch marker carries this setting.
             * A separate private index would disturb CJK word timing. */
            pending_glide=t.value;i+=size;continue;
        }
        int next_pitch=pitch,next_native_pitch=native_pitch,next_volume=volume;
        if(t.kind==RELOQ_TAG_PITCH) {
            next_pitch=t.value;
            if(use_native_pitch&&!reloq_pitch_is_hz(t.value)) {
                next_native_pitch=t.value;
                memcpy(bytes+out,a+i,size);memcpy(positions+out,map+i,size*sizeof *map);out+=size;
            }
        }
        else if(t.kind==RELOQ_TAG_VOLUME)next_volume=t.value;
        else if(t.kind==RELOQ_TAG_PRESET) {
            struct reloq_inline_word v={0};reloq_inline_preset(&v,t.value);
            next_pitch=v.pitch;next_volume=v.volume;
            if(use_native_pitch) {
                next_native_pitch=v.pitch;
                memcpy(bytes+out,a+i,size);memcpy(positions+out,map+i,size*sizeof *map);out+=size;
            } else {
                int written=snprintf((char *)bytes+out,capacity-out,"`vs%d `vf%d ",v.speed,v.inflection);
                if(written<0||(size_t)written>=capacity-out)goto invalid;
                for(int j=0;j<written;++j)positions[out++]=map[i];
            }
        } else {
            memcpy(bytes+out,a+i,size);memcpy(positions+out,map+i,size*sizeof *map);out+=size;
        }
        if(next_pitch!=pitch||next_native_pitch!=native_pitch||next_volume!=volume) {
            pitch=next_pitch;native_pitch=next_native_pitch;volume=next_volume;
            code=code<81||code>=100?81:code+1;
            found[count++]=(struct cjk_pitch_marker){code,pitch,native_pitch,volume,pending_glide};
            pending_glide=-1;
            int written=snprintf((char *)bytes+out,capacity-out,"`vv%d ",code);
            if(written<0||(size_t)written>=capacity-out)goto invalid;
            for(int j=0;j<written;++j)positions[out++]=map[i];
        }
        i+=size;
    }
    if(pi!=pitch_count)goto invalid;
    bytes[out]=0;positions[out]=map[n];free(a);free(map);
    *input=bytes;*source=positions;*length=out;*markers=found;*marker_count=count;return 1;
invalid:
    free(bytes);free(positions);free(found);return -1;
}
struct rule_delivery {
    reloq_session_pcm_sink sink;void *context;double gain;
    int16_t pending[1024];size_t used,limit,next_limit;
    size_t trailing_zeros,edge_limit;
    int after_pause;
};
static int rule_send(struct rule_delivery *d)
{
    if(!d->used)return 0;
    int status=d->sink(d->context,d->pending,d->used);
    d->used=0;d->limit=d->next_limit;return status;
}
static int rule_pcm(void *context,const int16_t *pcm,size_t count)
{
    struct rule_delivery *d=context;
    while(count) {
        size_t n=d->limit-d->used;if(n>count)n=count;
        for(size_t i=0;i<n;++i) {
            long x=lround(pcm[i]*d->gain);
            d->pending[d->used+i]=(int16_t)(x>32767?32767:x< -32768?-32768:x);
        }
        d->used+=n;
        if(d->used==d->limit&&rule_send(d))return -1;
        pcm+=n;count-=n;
    }
    return 0;
}
static int rule_zeros(struct rule_delivery *d,size_t count)
{
    while(count) {
        size_t n=d->limit-d->used;if(n>count)n=count;
        memset(d->pending+d->used,0,n*sizeof d->pending[0]);
        d->used+=n;
        if(d->used==d->limit && rule_send(d))return -1;
        count-=n;
    }
    return 0;
}
static int rule_flush(struct rule_delivery *d)
{
    if(rule_zeros(d,d->trailing_zeros))return -1;
    d->trailing_zeros=0;
    return rule_send(d);
}
/* A release (especially /s/) can already have decayed to digital zero
 * before the provider reports the pause. Retain only the length of that
 * zero run. Replay it unchanged at every other boundary, including indices.
 * Test the native samples before volume scaling, never gate quiet speech. */
static int custom_pcm(void *context,const int16_t *pcm,size_t count)
{
    struct rule_delivery *d=context;
    /* A long silent or muted passage isn't release or onset padding.
     * Bound both ends in speech time, storing only a sample count. */
    const size_t limit=d->edge_limit;
    if(d->after_pause) {
        /* The first nonzero sample can be several frames after a cut. */
        size_t i=0;
        while(i<count && !pcm[i])++i;
        if(d->trailing_zeros+i<=limit) {
            if(i==count){d->trailing_zeros+=count;return 0;}
            d->trailing_zeros=0;
            pcm+=i;count-=i;
        }
        d->after_pause=0;
    }
    size_t end=count;
    while(end && !pcm[end-1])--end;
    if(end || d->trailing_zeros>=limit) {
        if(rule_zeros(d,d->trailing_zeros)||rule_pcm(d,pcm,end))return -1;
        d->trailing_zeros=0;
    }
    d->trailing_zeros+=count-end;
    return 0;
}
/* Compact windows can be rendered as soon as their native word rules
 * finish. Only a source-silent run waits for the requested pause policy. */
struct rule_playback {
    struct reloq_german_voice_model model;
    const struct reloq_german_generic_settings *settings;
    const struct reloq_german_generic_pitch_mark *pitches;
    size_t index_count,pitch_count,next,next_pitch,next_cut,read;
    size_t next_control,prepared_pitch;
    struct rule_span voice;
    int32_t at;
    int64_t last_pitch_tick;
    size_t last_pitch_source;
    int pause_mode,final,result,fragment_pitch;
    double pitch_scale,base_pitch,time_fraction;
    struct reloq_intonation intonation;
    struct reloq_intonation *intonation_state;
    int pitch_glide_ms;
    int *pitch_glide_state;
    size_t next_pitch_marker;
    int cjk_marker_code,cjk_marker_pitch,cjk_marker_native_pitch,cjk_marker_volume;
    int cjk_prepared_code,cjk_pending_pitch,cjk_pending;
    int64_t cjk_prepared_due,cjk_pending_due;
    struct reloq_pitch_glide pitch_glide;
    int slow_wpm;
    /* Native Eloquence reads the acoustic targets every five milliseconds.
     * Keep that clock independent of sparse-span and output-buffer edges. */
    float acoustic_controls[62], male_af;
    int64_t acoustic_tick;
    int acoustic_valid, af_marked;
    struct rule_delivery delivery;
    reloq_german_generic_index_sink index_sink;
    void *context;
};
static void set_glide_time(struct rule_playback *p,int value)
{
    /* Changing duration must not move an in-progress curve discontinuously. */
    if(p->pitch_glide_ms>0&&value>0&&p->pitch_glide.initialized) {
        p->pitch_glide.elapsed_ms*=((double)value/p->pitch_glide_ms);
        if(p->pitch_glide.elapsed_ms>value)p->pitch_glide.elapsed_ms=value;
    }
    p->pitch_glide_ms=value;
    if(p->pitch_glide_state)*p->pitch_glide_state=value;
}
static void release_spans(struct rule_plan *s)
{
    /* Absolute ticks and marks are independent of these consumed windows.
     * Retain a window only while playback still holds part of a pause. */
    if(s->playback&&s->playback->read==s->count) {
        s->count=0;s->playback->read=0;
    }
}
static int32_t neutral_endpoint(const struct reloq_voice_filter *model,unsigned parameter,int32_t value)
{
    if(model->head_size==50&&!model->female)return value;
    /* The native anatomy map is monotone, with integer endpoint rounding.
       Recover the nearest neutral endpoint before applying the new word's
       anatomy. Unchanged words never enter this conversion. */
    int32_t lo=0,hi=20000;
    while(lo<hi) {
        int32_t mid=lo+(hi-lo)/2;
        if(reloq_voice_filter_endpoint(model,parameter,mid)<value)lo=mid+1;
        else hi=mid;
    }
    return lo;
}
static void word_voice_frame(const struct rule_plan *s,const struct rule_span *f,float c[62])
{
    const int *v=s->base_voice;
    const struct reloq_german_voice_model *m=&f->model;
    if(m->gender!=v[0]||m->head_size!=v[1]) {
        struct reloq_voice_filter old={v[1],v[0],m->sample_rate,(250-v[1])/2,24};
        struct reloq_voice_filter next={m->head_size,m->gender,m->sample_rate,(250-m->head_size)/2,24};
        const unsigned char centres[]={9,13,15,17,19};
        for(unsigned k=0;k<5;++k) {
            unsigned j=centres[k];
            c[j]=(float)reloq_voice_filter_endpoint(&next,k+1,neutral_endpoint(&old,k+1,(int32_t)c[j]));
            static const int male[]={70,100,150,330,260};
            static const int female[3][5]={{300,200,150,300,500},{200,100,350,500,500},{350,100,350,1000,1000}};
            int before=v[0]?female[v[1]<30?1:v[5]==100?2:0][k]:male[k];
            int after=m->gender?female[m->head_size<30?1:m->breathiness==100?2:0][k]:male[k];
            if(k>=2) {
                before=reloq_voice_filter_endpoint(&old,k+6,before);
                after=reloq_voice_filter_endpoint(&next,k+6,after);
            }
            c[j+1]*=(float)after/before;
        }
    }
    if(m->gender!=v[0]||m->head_size!=v[1]||m->breathiness!=v[5]) {
        int old_open=v[0]?(v[1]<=40?85:100):56+43*v[5]/100;
        int new_open=m->gender?(m->head_size<=40?85:100):56+43*m->breathiness/100;
        if(c[2]>0)c[3]=fminf(100,c[3]*new_open/old_open);
        if(c[2]>0) {
            int old_tilt=(v[0]?36:35)*v[5]/100+(v[0]&&v[1]<30?18:0);
            int new_tilt=(m->gender?36:35)*m->breathiness/100+(m->gender&&m->head_size<30?18:0);
            c[4]=fmaxf(c[4]-old_tilt,0)+(float)new_tilt;
        }
    }
    if(m->roughness!=v[4]&&c[2]>0) {
        float native=4*v[4]/10;
        if(c[6]<=native)c[6]=(float)(4*m->roughness/10);
    }
    if(m->breathiness!=v[5]&&c[2]>0) {
        c[7]=fmaxf(c[7]-50*v[5]/100,0)+(float)(50*m->breathiness/100);
        if(m->breathiness==100)c[2]=0;
    }
}
/* A word-level voice tag can shrink the bank after the language has
 * planned its frication. Preserve the nearest nonzero upper band only
 * if all audible bands and the independent bypass would otherwise be
 * silent. The voicing, envelope and filter timing stay in the same frame. */
static void word_frication(const struct rule_plan *s,const struct reloq_german_voice_model *m,
                           struct reloq_core_noise_frame *noise)
{
    if(m->sample_rate>11025||noise->af_level<=0||noise->bypass_level!=0||
       (m->gender==s->base_voice[0]&&m->head_size==s->base_voice[1]))return;
    unsigned active=noise->max_fricative_formants?(unsigned)noise->max_fricative_formants:
        (unsigned)noise->tract.highest_formant;
    unsigned planned=reloq_voice_native_poles(s->base_voice[0],s->base_voice[1],(int)m->sample_rate);
    if(!active||active>=planned)return;
    for(unsigned i=0;i<active;++i)if(noise->af_levels[i])return;
    for(unsigned i=active;i<planned;++i) {
        if(noise->af_levels[i]<=0)continue;
        noise->af_levels[active-1]=noise->af_levels[i];
        break;
    }
}
static double pitch_ratio(int target,int native_baseline)
{
    double baseline=reloq_voice_pitch_f0_scale(native_baseline);
    if(reloq_pitch_is_hz(target)) {
        /* The provider emits its baseline in whole tenths of a hertz.
         * Undo that rounding before applying the absolute Hz request. */
        double tenths=trunc(1189.15*baseline);
        return 10.0*(target-RELOQ_PITCH_HZ_OFFSET)/tenths;
    }
    return reloq_voice_pitch_f0_scale(target)/baseline;
}
/* Pitch markers arrive at the start of the provider's cross-phone
 * interpolation. Prefer its midpoint when a significant formant transition
 * starts there: the earlier portion still belongs perceptually to the
 * preceding voiced phone. Do not add a delay at silence or initial speech.
 * Buffer the short planned region around a marker until its next acoustic
 * target is available; the native word and public index clocks stay intact. */
static int pitch_boundary(const struct rule_plan *s,const struct rule_playback *p,
    int64_t tick,int64_t *due)
{
    const struct rule_span *current=s->spans+p->read;
    *due=tick;
    if(tick<=0)return 1;
    int32_t at=current->from+(int32_t)(tick-current->tick);
    if(at<current->from)at=current->from;
    if(curve_value(current->curve+2,at)<=0)return 1;
    int64_t boundary=tick;
    /* Some language modules attach the word marker before the current
     * phoneme's final endpoint. Use the next near endpoint, not a fixed
     * time offset. */
    int64_t nearest=INT64_MAX;
    const unsigned timing[]={9,2};
    for(size_t k=0;k<sizeof timing/sizeof timing[0];++k) {
        const struct reloq61_curve *c=current->curve+timing[k];
        int64_t right=current->tick+c->at_r-current->from;
        if(right>=tick&&right<nearest)nearest=right;
    }
    if(nearest!=INT64_MAX&&nearest<=tick+80)boundary=nearest;
    const struct rule_span *last=s->spans+s->count-1;
    if(last->tick+last->to-last->from<=boundary+2&&!p->final)return 0;
    int64_t shortest=INT64_MAX,best=tick;
    const unsigned fields[]={2,9,13};
    const int thresholds[]={6,80,120};
    for(size_t k=0;k<sizeof fields/sizeof fields[0];++k) {
        for(size_t j=p->read;j<s->count;++j) {
            const struct rule_span *f=s->spans+j;
            if(f->tick>boundary+2)break;
            if(f->tick+f->to-f->from<=boundary)continue;
            const struct reloq61_curve *c=f->curve+fields[k];
            int64_t left=f->tick+c->at_l-f->from,right=f->tick+c->at_r-f->from;
            int64_t delta=(int64_t)c->val_r-c->val_l;
            if(left<boundary-2||left>boundary+2||right<=boundary||
               (delta>=-thresholds[k]&&delta<=thresholds[k]))continue;
            if(right-left<shortest) {
                shortest=right-left;
                best=p->fragment_pitch?right:left+(right-left+1)/2;
            }
        }
    }
    /* A SAPI voice switch can coincide with the start of the preceding
     * vowel's decay. Keep the old F0 until voicing ends. A short hold
     * sometimes separates the mark and the decay (e.g. final nasals).
     * Follow the existing amplitude targets, never add silence or shift
     * a public word or bookmark event. */
    if(p->fragment_pitch) {
        int64_t edge=boundary;
        for(size_t j=p->read;j<s->count;++j) {
            const struct rule_span *f=s->spans+j;
            if(f->tick>edge+2)break;
            const struct reloq61_curve *c=f->curve+2;
            int64_t left=f->tick+c->at_l-f->from,right=f->tick+c->at_r-f->from;
            if(right<=edge)continue;
            if(left>edge+2)break;
            if(c->val_l==0) {
                if(f->tick>best)best=f->tick;
                break;
            }
            if(c->val_r==0) {
                if(right>best)best=right;
                break;
            }
            if(c->val_l!=c->val_r||edge!=boundary||right>tick+80)break;
            edge=right;
            if(!p->final&&s->ticks<=edge+2)return 0;
        }
    }
    if(best>tick)*due=best;
    return 1;
}
static int prepare_pitch_boundaries(struct rule_plan *s,struct rule_playback *p,
    int64_t tick)
{
    /* Public indices keep their own native timing. Only the private pitch
     * marker is projected onto the acoustic transition. */
    if(p->next_pitch<p->pitch_count&&p->prepared_pitch!=p->next_pitch) {
        size_t at=p->index_count+p->next_pitch;
        if(s->indices[at]>=0&&s->indices[at]<=tick) {
            int64_t due;
            if(!pitch_boundary(s,p,s->indices[at],&due))return 0;
            if(p->next_pitch+1<p->pitch_count) {
                int64_t next=s->indices[at+1];
                if(next>=0&&next<due)due=next;
            }
            s->indices[at]=due;p->prepared_pitch=p->next_pitch;
        }
    }
    if(s->pitch_markers) {
        const struct rule_span *f=s->spans+p->read;
        if(f->volume!=p->cjk_marker_code&&f->volume!=p->cjk_prepared_code) {
            size_t next=p->next_pitch_marker;
            while(next<s->pitch_marker_count&&s->pitch_markers[next].code!=f->volume)++next;
            if(next<s->pitch_marker_count) {
                int64_t due=tick;
                if(s->pitch_markers[next].pitch!=p->cjk_marker_pitch&&
                   !pitch_boundary(s,p,tick,&due))return 0;
                p->cjk_prepared_code=f->volume;p->cjk_prepared_due=due;
            }
        }
    }
    for(size_t j=p->next_control;j<s->control_count&&s->controls[j].tick<=tick;) {
        struct rule_control *c=s->controls+j;
        if(c->parameter!=2||c->projected){++j;continue;}
        int64_t due;
        if(!pitch_boundary(s,p,c->tick,&due))return 0;
        c->projected=1;
        if(due>c->tick) {
            struct rule_control delayed=*c;delayed.tick=due;
            size_t where=j;
            while(where+1<s->control_count&&
                  (s->controls[where+1].tick<due||
                   (s->controls[where+1].tick==due&&s->controls[where+1].ordinal<delayed.ordinal))) {
                s->controls[where]=s->controls[where+1];++where;
            }
            s->controls[where]=delayed;
            /* Everything already in the queue after this event retains its
             * own clock, including vfg and volume controls. */
            if(where==j)++j;
        } else ++j;
    }
    return 1;
}
static int render_until(struct rule_plan *s,int64_t limit)
{
    struct rule_playback *p=s->playback;
    struct span_controls prepared={0};const struct rule_span *previous=NULL;
    while(p->read<s->count) {
        const struct rule_span *f=s->spans+p->read;
        if(p->at<f->from)p->at=f->from;
        if(p->at>=f->to){++p->read;p->at=0;continue;}
        int32_t at=p->at;int64_t tick=f->tick+at-f->from;
        if(tick>=limit)break;
        if(!prepare_pitch_boundaries(s,p,tick))return 0;
        p->at+=f->step;
        while(p->next_cut<s->cut_count&&tick>=s->cuts[p->next_cut].to)++p->next_cut;
        if(p->next_cut<s->cut_count && tick>=s->cuts[p->next_cut].from) {
            struct quiet_cut *cut=s->cuts+p->next_cut;
            if(s->pause_ms) {
                /* Use the duration scheduled by the native pause callback.
                 * Only the very slow WPM extension below the rule system's
                 * minimum is applied by the renderer. */
                if(cut->milliseconds>=0) {
                    int slow=s->cjk_volume?f->slow_wpm:p->slow_wpm;
                    int64_t ms=cut->milliseconds;
                    if(slow>=21 && slow<=39)ms=(ms*20+(slow-20)/2)/(slow-20);
                    else if(slow>0 && slow<5)ms=(ms*5+slow/2)/slow;
                    int64_t hz=reloq_session_sample_rate(s->session);
                    size_t left=(size_t)((hz*ms+500)/1000);
                    p->delivery.trailing_zeros=0;
                    p->delivery.after_pause=cut->trim_onset;
                    cut->milliseconds=-1;
                    while(left) {
                        size_t n=left>512?512:left;
                        if(reloq_session_cancelled(s->session)){p->result=RELOQ_DE_UTTERANCE_CANCELLED;return 1;}
                        if(rule_zeros(&p->delivery,n)){p->result=RELOQ_DE_UTTERANCE_SINK;return 1;}
                        left-=n;
                    }
                }
                continue;
            }
            if(p->final && cut->after==s->ticks)continue;
        }
        while(p->next<p->index_count && s->indices[p->next]>=0 && s->indices[p->next]<=tick) {
            size_t ordinal=p->next++;
            if(rule_flush(&p->delivery)){p->result=RELOQ_DE_UTTERANCE_SINK;return 1;}
            if(p->index_sink&&p->index_sink(p->context,ordinal)) {
                p->result=RELOQ_DE_UTTERANCE_SINK;return 1;
            }
        }
        while(p->next_pitch<p->pitch_count && s->indices[p->index_count+p->next_pitch]>=0 &&
              s->indices[p->index_count+p->next_pitch]<=tick) {
            p->last_pitch_tick=s->indices[p->index_count+p->next_pitch];
            p->last_pitch_source=p->pitches[p->next_pitch].annotation_offset;
            p->pitch_scale=reloq_voice_pitch_f0_scale(p->pitches[p->next_pitch++].native_pitch)/p->base_pitch;
        }
        if(previous!=f){prepare_controls(f,&prepared);previous=f;}
        float controls[62];
        if(s->original_clock) {
            int64_t acoustic_tick=tick-tick%5;
            if(!p->acoustic_valid || p->acoustic_tick!=acoustic_tick) {
                read_controls(&prepared,f,at,p->acoustic_controls);
                p->af_marked=f->af_marked;
                if(f->af_marked)p->male_af=(float)curve_value(&f->male_af,at);
                p->acoustic_tick=acoustic_tick;p->acoustic_valid=1;
            }
            memcpy(controls,p->acoustic_controls,sizeof controls);
        } else read_controls(&prepared,f,at,controls);
        /* A provider fallback frame can cover more than one millisecond;
         * the latched targets must not replace its actual duration. */
        controls[0]=(float)f->step;
        const struct rule_span *voice=f;
        if(s->control_capacity) {
            while(p->next_control<s->control_count&&s->controls[p->next_control].tick<=tick) {
                const struct rule_control *change=s->controls+p->next_control++;
                s->control_consumed=p->next_control;
                int parameter=change->parameter,value=change->value;
                if(s->control_glides&&s->control_glides[change->ordinal]>=0)
                    set_glide_time(p,s->control_glides[change->ordinal]);
                if(parameter==7)p->voice.volume=value;
                else if(parameter==2){p->voice.pitch=value;p->voice.pitch_tick=change->tick;
                    p->voice.pitch_source=s->control_sources[change->ordinal];}
                else if(parameter==6)p->voice.speed=value;
                else if(parameter==0)p->voice.model.gender=value;
                else if(parameter==1)p->voice.model.head_size=value;
                else if(parameter==4)p->voice.model.roughness=value;
                else if(parameter==5)p->voice.model.breathiness=value;
                else if(parameter==8)p->slow_wpm=value;
                else if(parameter==9)set_glide_time(p,value);
                else {
                    set_contour(&p->intonation,parameter,value);
                    if(p->intonation_state)*p->intonation_state=p->intonation;
                }
            }
            if(s->managed_voice_controls)voice=&p->voice;
        }
        struct rule_span cjk_voice;
        if(s->pitch_markers) {
            if(p->cjk_pending&&p->cjk_pending_due<=tick) {
                p->cjk_marker_pitch=p->cjk_pending_pitch;p->cjk_pending=0;
            }
            if(f->volume!=p->cjk_marker_code) {
                size_t next=p->next_pitch_marker;
                while(next<s->pitch_marker_count&&s->pitch_markers[next].code!=f->volume)++next;
                if(next<s->pitch_marker_count) {
                    const struct cjk_pitch_marker *marker=s->pitch_markers+next;
                    /* Do not reverse consecutive target changes when another
                     * marker arrives before the preceding projection. */
                    if(p->cjk_pending) {
                        p->cjk_marker_pitch=p->cjk_pending_pitch;p->cjk_pending=0;
                    }
                    p->next_pitch_marker=next+1;p->cjk_marker_code=marker->code;
                    if(p->cjk_prepared_code==marker->code&&p->cjk_prepared_due>tick) {
                        p->cjk_pending=1;p->cjk_pending_pitch=marker->pitch;
                        p->cjk_pending_due=p->cjk_prepared_due;
                    } else p->cjk_marker_pitch=marker->pitch;
                    p->cjk_prepared_code=-1;
                    p->cjk_marker_native_pitch=marker->native_pitch;
                    p->cjk_marker_volume=marker->volume;
                    if(marker->glide_ms>=0)set_glide_time(p,marker->glide_ms);
                }
            }
            cjk_voice=*voice;cjk_voice.volume=p->cjk_marker_volume;
            voice=&cjk_voice;
        }
        if(!voice->model.gender) {
            if(s->original_clock&&p->af_marked)controls[8]=p->male_af;
            else if(!s->original_clock&&f->af_marked)controls[8]=(float)curve_value(&f->male_af,at);
        }
        word_voice_frame(s,voice,controls);
        double pitch_scale=s->pitch_markers?pitch_ratio(p->cjk_marker_pitch,s->base_voice[2]):
            voice->pitch>=0&&(voice->pitch_tick>p->last_pitch_tick||
            (voice->pitch_tick==p->last_pitch_tick&&voice->pitch_source>=p->last_pitch_source))?
            pitch_ratio(voice->pitch,voice->native_pitch):p->pitch_scale;
        if(p->pitch_glide_ms)
            pitch_scale=reloq_pitch_glide_value(&p->pitch_glide,pitch_scale,p->pitch_glide_ms);
        else {
            /* Keep the current target, so enabling the tag immediately
             * before a pitch change starts from the preceding pitch. */
            if(!p->pitch_glide.initialized||p->pitch_glide.target!=pitch_scale) {
                memset(&p->pitch_glide,0,sizeof p->pitch_glide);
                (void)reloq_pitch_glide_value(&p->pitch_glide,pitch_scale,1);
            }
            p->pitch_glide.elapsed_ms=500;
        }
        if(s->pitch_markers)pitch_scale/=pitch_ratio(p->cjk_marker_native_pitch,s->base_voice[2]);
        if(s->transfer)controls[1]=borrowed_pitch(s,p->intonation.contour,tick,controls[1],controls[2]);
        if(pitch_scale!=1)controls[1]=(float)(controls[1]*pitch_scale);
        if(p->intonation.range_percent!=100||p->intonation.minimum_hz||p->intonation.maximum_hz) {
            /* Match the whole-tenths reference used by pitch_ratio so a
             * flat contour follows both fixed-Hz requests and pitch glides. */
            double base=0;
            if(p->intonation.range_percent!=100) {
                int native=s->pitch_markers?p->cjk_marker_native_pitch:voice->native_pitch;
                base=trunc(1189.15*reloq_voice_pitch_f0_scale(native))*pitch_scale;
            }
            controls[1]=reloq_intonation_target(p->intonation,controls[1],base);
        }
        if(memcmp(&p->model,&voice->model,sizeof p->model)) {
            p->model=voice->model;
            int head=p->model.head_size,gender=p->model.gender;
            long source=gender?(head<30?5:3):4;
            if(reloq_voice_native_poles(gender,head,(int)p->model.sample_rate)==3&&
               !(gender&&head<30))source=7;
            unsigned reference=reloq_headsize_reference_formants(gender,head,p->model.sample_rate);
            if(reloq_session_source_levels(s->session,source,gender?-3:-5,6,gender?-7:0,reference)) {
                p->result=RELOQ_DE_UTTERANCE_INVALID;return 1;
            }
        }
        reloq_german_voice_model_frame(&p->model,controls);
        float top_bypass=reloq_headsize_blend(p->model.gender,p->model.head_size,
            p->model.sample_rate,controls);
        struct reloq_core_voiced_frame frame;
        unsigned formants=reloq_german_voice_model_formants(&p->model);
        if(top_bypass>0&&p->model.sample_rate<=11025)++formants;
        if(reloq_frame_adapter_map(controls,formants,&frame)) {
            p->result=RELOQ_DE_UTTERANCE_INVALID;return 1;
        }
        frame.noise.legacy_headsize_frication=s->language==0x90000;
        frame.noise.tract.top_pole_bypass=top_bypass;
        if(p->model.sample_rate==8000 && !p->model.gender && top_bypass>0) {
            /* Keep the dev31 frication bank while the independent voiced
             * cascade adds its fourth pole near the boundary. */
            frame.noise.max_fricative_formants=(int)formants-1;
            frame.voice_level_adjustment=reloq_headsize_8k_voice_adjustment(
                p->model.gender,p->model.head_size,p->model.sample_rate);
        }
        word_frication(s,&p->model,&frame.noise);
        frame.noise.s_frication=controls[8]>0&&(controls[38]>controls[37]+10||controls[39]>controls[37]+10);
        if(s->retracted_filter) {
            /* Castilian and Greek share an acoustic core. Their /s/ can have
             * A4F-A3F == 10 dB, below the older generic
             * classifier's strict >10 test. Hold its bandwidth limit over
             * the AF release, rather than switching at each rounded tail. */
            if(controls[8]<=0)s->retracted_st=0;
            else if(controls[38]>controls[37]+5||controls[39]>controls[37]+5)
                s->retracted_st=1;
            frame.noise.limit_frication_extension=s->retracted_st;
        }
        p->delivery.gain=p->settings->volume/100.0*reloq_voice_volume_gain(voice->volume);
        if(reloq_session_float_volume(s->session)) {
            if(reloq_session_linear_gain(s->session,(float)p->delivery.gain)) {
                p->result=RELOQ_DE_UTTERANCE_INVALID;return 1;
            }
            p->delivery.gain=1;
        }
        int slow_wpm=s->cjk_volume?f->slow_wpm:p->slow_wpm;
        if((voice->speed>=0&&voice->speed!=s->base_voice[6])||slow_wpm) {
            double ratio=1;
            if(voice->speed>=0&&voice->speed!=s->base_voice[6])
                ratio=reloq_voice_speed_time_scale(voice->speed)/reloq_voice_speed_time_scale(s->base_voice[6]);
            if(slow_wpm>=21&&slow_wpm<=39)ratio*=20.0/(slow_wpm-20);
            else if(slow_wpm)ratio*=5.0/slow_wpm;
            p->time_fraction+=f->step*ratio;
            int milliseconds=(int)p->time_fraction;p->time_fraction-=milliseconds;
            if(!milliseconds)continue;
            frame.noise.duration_ms=(float)milliseconds;
        }
        size_t completed=0;
        int status=reloq_session_render_frames(s->session,&frame,1,
            s->pause_ms?custom_pcm:rule_pcm,&p->delivery,&completed);
        if(status) {
            p->result=status==RELOQ_SESSION_CANCELLED?RELOQ_DE_UTTERANCE_CANCELLED:RELOQ_DE_UTTERANCE_SINK;
            return 1;
        }
        if(p->pitch_glide_ms)
            reloq_pitch_glide_advance(&p->pitch_glide,frame.noise.duration_ms,p->pitch_glide_ms);
    }
    return 0;
}
static int process_spans(struct rule_plan *s,int final)
{
    struct rule_playback *p=s->playback;
    if(p->result)return 1;
    p->final=final;
    int64_t limit=s->ticks;
    if(!final&&s->transfer)limit=contour_ready(s->transfer,limit);
    if(!final&&p->pause_mode&&s->cut_count) {
        const struct quiet_cut *tail=s->cuts+s->cut_count-1;
        /* A following spoken span proves this was an internal pause.
           Until then hold only its known quiet body, never stop closures. */
        if(s->ticks<=tail->after&&limit>tail->from)limit=tail->from;
    }
    return render_until(s,limit);
}
static int rule_cancelled(void *context)
{return reloq_session_cancelled(context);}

int reloq_language_rules_render(int language,const unsigned char *text,size_t length,int tags,int native_volume,int default_wpm,int original_clock,int pitch_glide_ms,int *pitch_glide_state,
    struct reloq_intonation *intonation_state,int fragment_pitch,const int *pause_ms,size_t original_length,
    const struct reloq_german_generic_settings *settings,
    const struct reloq_german_generic_index *indices,size_t index_count,
    const struct reloq_german_generic_pitch_mark *pitches,size_t pitch_count,
    struct reloq_session *session,reloq_session_pcm_sink sink,
    reloq_german_generic_index_sink index_sink,void *context)
{
    if(!text||!settings||!session||!sink||(index_count&&!indices)||(pitch_count&&!pitches)||
       index_count>INT32_MAX||pitch_count>(size_t)INT32_MAX-index_count)return RELOQ_DE_UTTERANCE_INVALID;
    if(settings->native_pitch_plus_one<0)return RELOQ_DE_UTTERANCE_INVALID;
    int configured_pitch=settings->native_pitch_plus_one?settings->native_pitch_plus_one-1:
        language==0x40000?65:settings->pitch;
    if(!reloq_pitch_valid(configured_pitch))return RELOQ_DE_UTTERANCE_INVALID;
    /* The provider accepts only ECI 0..100. Its curves are rescaled in the
     * renderer below when the requested baseline is expressed in Hz. */
    int provider_pitch=reloq_pitch_is_hz(configured_pitch)?65:configured_pitch;
    unsigned char *a=NULL;size_t *map=NULL,n=0;
    struct rule_plan plan={.session=session,.language=language,.index_count=index_count+pitch_count,.original_clock=original_clock,
        .retracted_filter=language==0x20000||language==0x120000,
        .word_volume=native_volume,.word_pitch=-1,
        .native_pitch=provider_pitch,
        .word_speed=-1};
    plan.word_model=(struct reloq_german_voice_model){
        settings->head_size_plus_one?settings->head_size_plus_one-1:50,
        settings->roughness,settings->breathiness,settings->gender,reloq_session_sample_rate(session)};
    struct reloq61_mark *marks=NULL;int result=RELOQ_DE_UTTERANCE_INVALID;
    struct reloq61_mark *volumes=NULL;size_t volume_count=0;size_t *control_sources=NULL;
    int *control_glides=NULL;
    int family=language>>16;
    plan.cjk_volume=family==6||family==8||family==10;
    int input_status=english_input(text,length,tags,family==6||family==8||family==10||family==18,&a,&map,&n);
    if(input_status==-2)goto memory;
    if(input_status)goto done;
    /* Leading pitch controls are already in force at the first sound. Do
     * not insert an acoustic word marker for them: in CJK that marker can
     * otherwise arrive after the first word has begun. Keep tag-only input
     * on the ordinary path so its state and indices are still delivered. */
    struct reloq_intonation intonation=intonation_state?*intonation_state:reloq_default_intonation();
    int leading_glide=0,has_payload=0;
    if(tags)for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.kind==RELOQ_TAG_SPR||t.kind==RELOQ_TAG_PAUSE){has_payload=1;break;}
        if(t.length){i+=t.length;continue;}
        if(!strchr(" \t\r\n",a[i])){has_payload=1;break;}
        ++i;
    }
    if(has_payload)for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.kind==RELOQ_TAG_F0_GLIDE||reloq_intonation_tag(t.kind)) {
            if(t.kind==RELOQ_TAG_F0_GLIDE){pitch_glide_ms=t.value;leading_glide=1;}
            else set_contour(&intonation,contour_parameter(t.kind),t.value);
            memmove(a+i,a+i+t.length,n-i-t.length+1);
            memmove(map+i,map+i+t.length,(n-i-t.length+1)*sizeof *map);
            n-=t.length;continue;
        }
        if(t.kind==RELOQ_TAG_SPR||t.kind==RELOQ_TAG_PAUSE)break;
        if(t.length){i+=t.length;continue;}
        if(!strchr(" \t\r\n",a[i]))break;
        ++i;
    }
    struct wordseg_marks wordseg_marks={.indices=indices,.index_count=index_count,
        .pitches=pitches,.pitch_count=pitch_count};
    int trusted_tags=0;
    if(context_before_wordseg(&a,&map,&n,language,&wordseg_marks))goto memory;
    if(wordseg_input(&a,&map,&n,language,&wordseg_marks))goto memory;
    if(context_abbreviations_input(&a,&map,&n,language,&wordseg_marks,&trusted_tags))goto memory;
    if(trusted_tags)tags=1;
    if(large_number_input(&a,&map,&n,language,tags))goto memory;
    if(family==1)reloq_english_currency_case(a,n,tags);
    if(language==0x40000)german_compact_input(a,map,&n,tags);
    if(tags&&!plan.cjk_volume&&normalize_word_voice_controls(&a,&map,&n,family==18))goto memory;
    if(language==0x40000&&german_main_input(&a,&map,&n,tags))goto memory;
    if(language==0x40000&&german_dictionary_compound_input(&a,&map,&n,tags))goto memory;
    if(language==0x40000&&german_er_compound_input(&a,&map,&n,tags))goto memory;
    if(language==0x40000&&german_wachsen_input(a,n,tags))goto memory;
    if(language==0x40000&&german_long_overlay_input(&a,&map,&n,tags))goto memory;
    if(language==0x40000&&german_currency_input(&a,&map,&n,tags))goto memory;
    if(default_wpm) {
        /* Input has already been sanitized according to the caller's tag
         * setting. Add only this trusted control afterwards so WPM works
         * even when ordinary text tags are disabled. Map it to source 0. */
        char prefix[16];int count=snprintf(prefix,sizeof prefix,"`vwpm%d ",default_wpm);
        if(count<=0||(size_t)count>=sizeof prefix||n>SIZE_MAX-(size_t)count-1||
           n+(size_t)count+1>SIZE_MAX/sizeof *map)goto memory;
        size_t shift=(size_t)count;
        unsigned char *new_a=malloc(n+shift+1);size_t *new_map=malloc((n+shift+1)*sizeof *new_map);
        if(!new_a||!new_map){free(new_a);free(new_map);goto memory;}
        memcpy(new_a,prefix,shift);memcpy(new_a+shift,a,n+1);
        for(size_t i=0;i<shift;++i)new_map[i]=0;
        memcpy(new_map+shift,map,(n+1)*sizeof *map);
        free(a);free(map);a=new_a;map=new_map;n+=shift;tags=1;
    }
    int has_wpm=0,has_very_slow_wpm=0,has_glide=pitch_glide_ms!=0;
    int minimum_wpm=178;
    if(tags)for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.kind==RELOQ_TAG_WPM){
            has_wpm=1;
            if(t.value<5)has_very_slow_wpm=1;
            if(t.value>0 && t.value<minimum_wpm)minimum_wpm=t.value;
        }
        if(t.kind==RELOQ_TAG_F0_GLIDE&&t.value)has_glide=1;
        i+=t.length?t.length:1;
    }
    int cjk_exact_pitch=plan.cjk_volume && reloq_pitch_is_hz(configured_pitch);
    int cjk_any_pitch=plan.cjk_volume&&pitch_count!=0,cjk_native_preset=0;
    if(plan.cjk_volume && tags)for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.kind==RELOQ_TAG_PITCH) {
            cjk_any_pitch=1;
            if(reloq_pitch_is_hz(t.value))cjk_exact_pitch=1;
        }
        if(t.kind==RELOQ_TAG_PRESET){cjk_any_pitch=1;cjk_native_preset=1;}
        i+=t.length?t.length:1;
    }
    int cjk_glide=0;
    /* In the Chinese English-donor path inserting a synthetic annotation
     * can introduce a new pause. Keep its existing timing until that path
     * exposes a non-disruptive acoustic word boundary. */
    if(plan.cjk_volume&&(has_glide||cjk_exact_pitch||cjk_any_pitch)&&
       !(family==6&&cjk_has_latin_words(a,n))) {
        /* Japanese has no non-disruptive acoustic boundary for interior
         * eciInsertPitch marks yet; a synthetic tag there changes its word
         * analysis. Keep that existing behavior while supporting text tags.
         * Route explicit VB and Hertz changes through the host so neither
         * the initial jump nor the glide precedes its acoustic boundary.
         * Native voice presets retain their other voice attributes. */
        size_t cjk_pitch_count=family==8?0:pitch_count;
        cjk_glide=cjk_pitch_input(&a,&map,&n,pitches,cjk_pitch_count,length,configured_pitch,provider_pitch,native_volume,
            family!=8,cjk_native_preset&&!cjk_exact_pitch,
            &plan.pitch_markers,&plan.pitch_marker_count);
        if(cjk_glide<0)goto memory;
        if(cjk_glide&&family!=8){pitch_count=0;plan.index_count=index_count;}
    }
    int managed_controls=!plan.cjk_volume || (cjk_exact_pitch&&!cjk_glide);
    plan.managed_voice_controls=managed_controls;
    /* Speed changes must reach the native duration planner for every scale.
     * A renderer-side time multiplier cannot reproduce its per-phone rules. */
    if(managed_controls&&native_preset_speed_tags(&a,&map,&n))goto memory;
    if(plan.cjk_volume) {
        /* CJK lexers can treat even a redundant command as a token break.
         * No-op voice controls must leave native segmentation untouched. Actual
         * changes retain the module's acoustic-word parameter schedule. */
        int values[8]={settings->gender,
            settings->head_size_plus_one?settings->head_size_plus_one-1:50,
            configured_pitch,
            settings->native_inflection_plus_one?settings->native_inflection_plus_one-1:30,
            settings->roughness,settings->breathiness,
            settings->native_speed?(settings->native_speed<0?0:settings->native_speed):settings->rate,
            native_volume};
        size_t out=0;
        for(size_t i=0;i<n;) {
            struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
            size_t count=t.length?t.length:1;
            int parameter=-1;
            switch(t.kind) {
            case RELOQ_TAG_GENDER:parameter=0;break;
            case RELOQ_TAG_HEAD_SIZE:parameter=1;break;
            case RELOQ_TAG_PITCH:if(!pitch_count)parameter=2;break;
            case RELOQ_TAG_INFLECTION:parameter=3;break;
            case RELOQ_TAG_ROUGHNESS:parameter=4;break;
            case RELOQ_TAG_BREATHINESS:parameter=5;break;
            case RELOQ_TAG_SPEED:if(!has_wpm)parameter=6;break;
            case RELOQ_TAG_VOLUME:parameter=7;break;
            default:break;
            }
            int omit=parameter>=0&&values[parameter]==t.value;
            if(parameter>=0)values[parameter]=t.value;
            if(t.kind==RELOQ_TAG_PRESET) {
                struct reloq_inline_word v={0};reloq_inline_preset(&v,t.value);
                int preset[8]={v.gender,v.head_size,v.pitch,v.inflection,v.roughness,v.breathiness,v.speed,v.volume};
                omit=!memcmp(values,preset,sizeof values)&&!pitch_count;
                memcpy(values,preset,sizeof values);
            }
            if(!omit){memmove(a+out,a+i,count);memmove(map+out,map+i,count*sizeof *map);out+=count;}
            i+=count;
        }
        n=out;a[n]=0;map[n]=length;
    }
    if(managed_controls&&native_preset_inflection_tags(&a,&map,&n))goto memory;
    /* Voice tags travel beside text, and are applied at the native word
     * callback. Native analysis must see the unchanged lexical sentence. */
    for(size_t i=0;i<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
        if(t.kind==RELOQ_TAG_F0_GLIDE||reloq_intonation_tag(t.kind))++volume_count;
        if(has_very_slow_wpm&&!plan.cjk_volume&&(t.kind==RELOQ_TAG_WPM||t.kind==RELOQ_TAG_SPEED||
                              t.kind==RELOQ_TAG_PRESET))++volume_count;
        if(managed_controls) {
            if(t.kind==RELOQ_TAG_PITCH||t.kind==RELOQ_TAG_VOLUME||
               t.kind==RELOQ_TAG_GENDER||t.kind==RELOQ_TAG_HEAD_SIZE||
               t.kind==RELOQ_TAG_ROUGHNESS||t.kind==RELOQ_TAG_BREATHINESS)++volume_count;
            else if(t.kind==RELOQ_TAG_PRESET)volume_count+=6;
        }
        i+=t.length?t.length:1;
    }
    if(volume_count) {
        if(volume_count>SIZE_MAX/sizeof *volumes)goto memory;
        volumes=malloc(volume_count*sizeof *volumes);if(!volumes)goto memory;
        control_sources=malloc(volume_count*sizeof *control_sources);if(!control_sources)goto memory;
        if(plan.cjk_volume) {
            control_glides=malloc(volume_count*sizeof *control_glides);if(!control_glides)goto memory;
            for(size_t j=0;j<volume_count;++j)control_glides[j]=-1;
            plan.control_glides=control_glides;
        }
        if(volume_count>SIZE_MAX/sizeof *plan.controls)goto memory;
        plan.controls=malloc(volume_count*sizeof *plan.controls);if(!plan.controls)goto memory;
        plan.control_capacity=volume_count;
        size_t out=0,control=0;int pending_cjk_glide=-1;
        for(size_t i=0;i<n;) {
            struct reloq_inline_tag t=reloq_inline_tag_read(a+i,n-i,1);
            size_t count=t.length?t.length:1;
            if(plan.cjk_volume&&t.kind==RELOQ_TAG_F0_GLIDE) {
                pending_cjk_glide=t.value;i+=count;continue;
            }
            /* At 1--4 WPM the native 16-bit duration cells can wrap, even in
             * the reference. Generate at 5 and stretch its control frames as
             * they are synthesized, retaining the pitch and word boundaries. */
            if(has_very_slow_wpm&&!plan.cjk_volume&&(t.kind==RELOQ_TAG_WPM||t.kind==RELOQ_TAG_SPEED||
                                   t.kind==RELOQ_TAG_PRESET)) {
                int slow=t.kind==RELOQ_TAG_WPM&&t.value<5?t.value:0;
                control_sources[control]=map[i];
                volumes[control++]=(struct reloq61_mark){out+(t.kind==RELOQ_TAG_WPM?count:0),slow,8};
                if(slow) {
                    for(size_t j=i+5;j<i+count;++j)a[j]='0';
                    a[i+count-1]='5';
                }
            }
            int parameter=reloq_intonation_tag(t.kind)?contour_parameter(t.kind):
                t.kind==RELOQ_TAG_F0_GLIDE?9:!managed_controls?-1:
                t.kind==RELOQ_TAG_GENDER?0:t.kind==RELOQ_TAG_HEAD_SIZE?1:
                t.kind==RELOQ_TAG_PITCH?2:
                t.kind==RELOQ_TAG_ROUGHNESS?4:t.kind==RELOQ_TAG_BREATHINESS?5:
                t.kind==RELOQ_TAG_VOLUME?7:-1;
            if(parameter>=0) {
                if(control_glides&&pending_cjk_glide>=0) {
                    control_glides[control]=pending_cjk_glide;pending_cjk_glide=-1;
                }
                control_sources[control]=map[i];volumes[control++]=(struct reloq61_mark){out,t.value,parameter};
            }
            else if(managed_controls&&t.kind==RELOQ_TAG_PRESET) {
                struct reloq_inline_word v={0};reloq_inline_preset(&v,t.value);
                int preset[]={v.gender,v.head_size,v.pitch,v.inflection,v.roughness,v.breathiness,v.speed,v.volume};
                for(int k=0;k<8;++k) {
                    if(k==3||k==6)continue;
                    if(control_glides&&pending_cjk_glide>=0) {
                        control_glides[control]=pending_cjk_glide;pending_cjk_glide=-1;
                    }
                    control_sources[control]=map[i];volumes[control++]=(struct reloq61_mark){out,preset[k],k};
                }
            } else {
                memmove(a+out,a+i,count);memmove(map+out,map+i,count*sizeof *map);out+=count;
            }
            i+=count;
        }
        n=out;a[n]=0;map[n]=length;volume_count=control;
        plan.control_capacity=control;
        for(size_t i=0;i<volume_count;++i)
            while(volumes[i].offset<n&&strchr(" \t\r\n",a[volumes[i].offset]))++volumes[i].offset;
    }
    /* The US phone grammar needs the opening parenthesis even when the
     * area code starts the utterance. Keep the leading punctuation cleanup
     * for ordinary parenthetical numbers, dates and list items. */
    /* Leading punctuation has no preceding spoken word to pause after. */
    for(size_t j=0;j<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+j,n-j,1);
        if(t.kind==RELOQ_TAG_SPR || (t.kind==RELOQ_TAG_SPELL&&t.value))break;
        if(!t.length&&!strchr(".,!?;:\n() \t",a[j]))break;
        if(!t.length && language==0x10000 && us_area_code(a,n,j))break;
        if(!t.length&&strchr(".,!?;:\n()",a[j]))a[j]=' ';
        j+=t.length?t.length:1;
    }
    if(plan.index_count) {
        if(plan.index_count>SIZE_MAX/sizeof *plan.indices)goto memory;
        plan.indices=malloc(plan.index_count*sizeof *plan.indices);if(!plan.indices)goto memory;
        for(size_t i=0;i<plan.index_count;++i)plan.indices[i]=-1;
    }
    size_t mark_count=index_count+pitch_count;
    if(mark_count) {
        if(mark_count>SIZE_MAX/sizeof *marks)goto memory;
        marks=malloc(mark_count*sizeof *marks);if(!marks)goto memory;
        size_t i=0,p=0,cursor=0,previous_offset=0;
        for(size_t j=0;j<mark_count;++j) {
            int is_index=p==pitch_count||(i<index_count&&indices[i].annotation_offset<=pitches[p].annotation_offset);
            size_t offset=is_index?indices[i].annotation_offset:pitches[p].annotation_offset;
            if(offset>length)goto done;
            if(!is_index&&(pitches[p].native_pitch<0||pitches[p].native_pitch>100))goto done;
            /* Preserve behaviour for callers with out-of-order inputs. */
            if(j&&offset<previous_offset)cursor=0;
            marks[j]=(struct reloq61_mark){annotation_boundary(a,n,map,offset,&cursor),
                (int32_t)(is_index?i:index_count+p),
                is_index&&plan.cjk_volume?RELOQ61_SOURCE_INDEX_ONLY:-1};
            previous_offset=offset;
            if(j&&marks[j].offset<marks[j-1].offset)goto done;
            if(is_index)++i;else ++p;
        }
    }
    /* Preserve the existing frontend's Unicode, numeric and index ownership;
     * all connected phonetic timing and targets now come from native rules. */
    struct reloq61_request q={.language=language,.annotations=1,.text=(char *)a,
        .marks=marks,.mark_count=mark_count,.frame=take_frame,.index=take_index,.context=&plan,
        .span=take_span,.sample_rate=reloq_session_sample_rate(session)==8000?8000:0,
        .output_rate=(int)reloq_session_sample_rate(session)};
    q.german_affricate_markers=plan.german_af_markers=language==0x40000;
    q.cjk_slow_wpm=plan.cjk_volume&&has_very_slow_wpm;
    q.cjk_has_wpm=plan.cjk_volume&&has_wpm;
    q.controls=volumes;q.control_count=volume_count;q.control=take_control;plan.control_sources=control_sources;
    q.voice[0]=settings->gender;
    q.voice[1]=settings->head_size_plus_one?settings->head_size_plus_one-1:50;
    q.voice[2]=provider_pitch;
    q.voice[3]=settings->native_inflection_plus_one?settings->native_inflection_plus_one-1:30;
    q.voice[4]=settings->roughness;q.voice[5]=settings->breathiness;
    q.voice[6]=settings->native_speed?(settings->native_speed<0?0:settings->native_speed):settings->rate;
    q.voice[7]=managed_controls?100:native_volume;
    memcpy(plan.base_voice,q.voice,sizeof plan.base_voice);
    if(!plan.cjk_volume) {
        int transfer=intonation.contour&&intonation.contour!=language;
        for(size_t i=0;i<volume_count&&!transfer;++i)
            transfer=volumes[i].pitch==CONTROL_F0_CONTOUR&&volumes[i].index&&volumes[i].index!=language;
        if(transfer) {
            plan.transfer=calloc(1,sizeof *plan.transfer);
            if(!plan.transfer)goto memory;
            plan.transfer->initial_contour=intonation.contour;
            q.syllable=observe_meter;q.syllable_context=plan.transfer;
        }
    }
    /* Only an explicit trailing pause protects the final silence. A p0
       reset or an earlier pause must not disable the entire policy. */
    int explicit_pause=0;
    for(size_t j=0;j<n;) {
        struct reloq_inline_tag t=reloq_inline_tag_read(a+j,n-j,1);
        if(t.kind==RELOQ_TAG_PAUSE)explicit_pause=t.value>0;
        else if(t.kind==RELOQ_TAG_SPR || (!t.length &&
            !strchr(".,!?;:\n()[]{}\"' \t",a[j])))explicit_pause=0;
        j+=t.length?t.length:1;
    }
    for(size_t i=0;i<index_count;++i) {
        if(!indices[i].annotation_offset)plan.indices[i]=0;
        else if(indices[i].annotation_offset>=length)plan.indices[i]=INT64_MAX;
    }
    for(size_t i=0;i<pitch_count;++i) {
        if(!pitches[i].annotation_offset)plan.indices[index_count+i]=0;
        else if(pitches[i].annotation_offset>=length)plan.indices[index_count+i]=INT64_MAX;
    }
    struct rule_playback playback={
        .prepared_pitch=SIZE_MAX,.fragment_pitch=fragment_pitch&&!plan.cjk_volume,
        .voice={.volume=native_volume,.pitch=-1,.native_pitch=q.voice[2],.speed=-1,
            .model={q.voice[1],q.voice[4],q.voice[5],q.voice[0],reloq_session_sample_rate(session)}},
        .model={q.voice[1],q.voice[4],q.voice[5],q.voice[0],reloq_session_sample_rate(session)},
        .settings=settings,.pitches=pitches,.index_count=index_count,.pitch_count=pitch_count,
        .intonation=intonation,.intonation_state=intonation_state,
        .pitch_glide_ms=pitch_glide_ms,.pitch_glide_state=pitch_glide_state,
        .cjk_prepared_code=-1,
        .cjk_marker_code=native_volume,.cjk_marker_pitch=configured_pitch,
        .cjk_marker_native_pitch=provider_pitch,.cjk_marker_volume=native_volume,
        .pause_mode=!explicit_pause&&settings->pause_mode==1,
        .pitch_scale=reloq_pitch_is_hz(configured_pitch)?pitch_ratio(configured_pitch,provider_pitch):
            language==0x40000&&!settings->native_pitch_plus_one?
            (150.0+settings->pitch)/200.0:1,
        .base_pitch=reloq_voice_pitch_f0_scale(q.voice[2]),.last_pitch_tick=INT64_MIN,
        .delivery={.sink=sink,.context=context,.gain=1,
            /* 100 ms of edge padding at the original 178 WPM. */
            .edge_limit=(size_t)reloq_session_sample_rate(session)*178/(10*minimum_wpm),
            .limit=(size_t)reloq_session_sample_rate(session)/100,
            .next_limit=(size_t)reloq_session_sample_rate(session)/50},
        .index_sink=index_sink,.context=context};
    plan.playback=&playback;
    if(leading_glide&&pitch_glide_state)*pitch_glide_state=pitch_glide_ms;
    if(intonation_state)*intonation_state=intonation;
    struct reloq61_result r;
    /* A refused PCM/span callback need not stop the frontend's remaining
     * input. Let native text rules observe the same owner cancellation so
     * a following NVDA utterance does not wait for the old text's EOF. */
    struct reloq61_cancel_check previous_cancel=reloq61_cancel_scope(
        (struct reloq61_cancel_check){rule_cancelled,session});
    int previous_dictionary_scope=language==0x40000?reloq61_dictionary_text_scope(1):0;
    struct context_dictionary_admission dictionary_admission;
    struct reloq61_dictionary_filter filter={0};
    if(family==1&&reloq61_dictionary_context_community(reloq_wordseg_current().dictionary)) {
        context_dictionary_admission_init(&dictionary_admission,a,map,n,&wordseg_marks);
        filter=(struct reloq61_dictionary_filter){context_dictionary_skip,&dictionary_admission};
    }
    struct reloq61_dictionary_filter previous_filter=reloq61_dictionary_filter_scope(filter);
    plan.pause_ms=pause_ms;plan.pause_text=a;plan.pause_length=n;
    plan.pause_map=map;plan.original_length=original_length;
    int status=reloq61_generate_with_pauses(&q,&r,settings->pause_mode,
        (playback.pause_mode||pause_ms)?take_pause:NULL,&plan);
    reloq61_dictionary_filter_scope(previous_filter);
    if(language==0x40000)reloq61_dictionary_text_scope(previous_dictionary_scope);
    reloq61_cancel_scope(previous_cancel);
    if(reloq_session_cancelled(session)){result=RELOQ_DE_UTTERANCE_CANCELLED;goto done;}
    if(plan.memory)goto memory;
    if(playback.result){result=playback.result;goto done;}
    /* Every production phonetic rule is native C. A provider error stops
     * the stream; it never switches acoustic implementations mid-sentence. */
    if(status) {
        if(getenv("RELOQ_RULE_DEBUG"))fprintf(stderr,"rules61 status=%d unsupported=%d error=%d spans=%zu\n",status,r.unsupported,r.error,plan.count);
        goto done;
    }
    for(size_t i=0;i<plan.index_count;++i)
        if(plan.indices[i]<0 || plan.indices[i]==INT64_MAX)plan.indices[i]=plan.ticks;
    if(process_spans(&plan,1)) {
        if(plan.memory)goto memory;
        result=playback.result;goto done;
    }
    if(rule_flush(&playback.delivery)){result=RELOQ_DE_UTTERANCE_SINK;goto done;}
    while(playback.next<index_count) {
        size_t ordinal=playback.next++;
        if(index_sink&&index_sink(context,ordinal)){result=RELOQ_DE_UTTERANCE_SINK;goto done;}
    }
    result=RELOQ_DE_UTTERANCE_OK;goto done;
memory:result=RELOQ_DE_UTTERANCE_MEMORY;
done:free_transfer(plan.transfer);free(a);free(map);free(marks);free(volumes);free(control_sources);free(control_glides);free(plan.controls);free(plan.pitch_markers);free(plan.spans);free(plan.cuts);free(plan.indices);return result;
}

int reloq_english_rules_render(const unsigned char *text,size_t length,int tags,int native_volume,
    const struct reloq_german_generic_settings *settings,
    const struct reloq_german_generic_index *indices,size_t index_count,
    const struct reloq_german_generic_pitch_mark *pitches,size_t pitch_count,
    struct reloq_session *session,reloq_session_pcm_sink sink,
    reloq_german_generic_index_sink index_sink,void *context)
{
    return reloq_language_rules_render(0x10000,text,length,tags,native_volume,0,0,0,NULL,
        NULL,0,NULL,length,settings,indices,index_count,pitches,pitch_count,session,sink,index_sink,context);
}
