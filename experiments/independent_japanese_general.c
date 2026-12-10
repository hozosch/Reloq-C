/* General source-independent English loanword phonotactics, research only.
 * The vowel-insertion convention is described by the Phonetic Society of
 * Japan: https://www.jstage.jst.go.jp/article/onseikenkyu/19/1/19_KJ00010049463/_pdf
 * No legacy Japanese spelling table or reference output is used here. */
#include "independent_japanese_general.h"
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define MAX_ARPA_BYTES 65535u
#define MAX_MORA_PHONE 15u

typedef struct { const char *name; char base, tail; } Vowel;
static const Vowel vowels[]={
    {"AA",'a',0}, {"AE",'a',0}, {"AH",'a',0}, {"AO",'o','L'},
    {"AW",'a','u'}, {"AY",'a','i'}, {"EH",'e',0}, {"ER",'a','L'},
    {"EY",'e','i'}, {"IH",'i',0}, {"IY",'i','L'}, {"OW",'o','L'},
    {"OY",'o','i'}, {"UH",'u',0}, {"UW",'u','L'}
};

/* Row order is a, i, u, e, o. Multiple morae are separated by a space. */
typedef struct { const char *name, *row[5], *palatal[5], *alone; } Consonant;
static const Consonant consonants[]={
    {"B", {"ba","bi","bu","be","bo"},{"bya","bi","byu","bye","byo"},"bu"},
    {"CH",{"'tS'a","'tS'i","'tS'u","'tS'e","'tS'o"},{"'tS'a","'tS'i","'tS'u","'tS'e","'tS'o"},"'tS'i"},
    {"D", {"da","di","du","de","do"},{"'dZ'a","'dZ'i","'dZ'u","'dZ'e","'dZ'o"},"do"},
    {"DH",{"za","'dZ'i","zu","ze","zo"},{"'dZ'a","'dZ'i","'dZ'u","'dZ'e","'dZ'o"},"zu"},
    {"F", {"fa","fi","fu","fe","fo"},{"fya","fi","fyu","fe","fyo"},"fu"},
    {"G", {"ga","gi","gu","ge","go"},{"gya","gi","gyu","gye","gyo"},"gu"},
    {"HH",{"ha","hi","fu","he","ho"},{"hya","hi","hyu","hye","hyo"},"fu"},
    {"JH",{"'dZ'a","'dZ'i","'dZ'u","'dZ'e","'dZ'o"},{"'dZ'a","'dZ'i","'dZ'u","'dZ'e","'dZ'o"},"'dZ'i"},
    {"K", {"ka","ki","ku","ke","ko"},{"kya","ki","kyu","kye","kyo"},"ku"},
    {"L", {"ra","ri","ru","re","ro"},{"rya","ri","ryu","rye","ryo"},"ru"},
    {"M", {"ma","mi","mu","me","mo"},{"mya","mi","myu","mye","myo"},"mu"},
    {"N", {"na","ni","nu","ne","no"},{"nya","ni","nyu","nye","nyo"},"nu"},
    {"NG",{"ga","gi","gu","ge","go"},{"gya","gi","gyu","gye","gyo"},"gu"},
    {"P", {"pa","pi","pu","pe","po"},{"pya","pi","pyu","pye","pyo"},"pu"},
    {"R", {"ra","ri","ru","re","ro"},{"rya","ri","ryu","rye","ryo"},"ru"},
    {"S", {"sa","Si","su","se","so"},{"Sa","Si","Su","Se","So"},"su"},
    {"SH",{"Sa","Si","Su","Se","So"},{"Sa","Si","Su","Se","So"},"Su"},
    {"T", {"ta","ti","tu","te","to"},{"'tS'a","'tS'i","'tS'u","'tS'e","'tS'o"},"to"},
    {"TH",{"sa","Si","su","se","so"},{"Sa","Si","Su","Se","So"},"su"},
    {"V", {"ba","bi","bu","be","bo"},{"bya","bi","byu","bye","byo"},"bu"},
    {"W", {"wa","u i","u","u e","u o"},{"wa","u i","u","u e","u o"},"u"},
    {"Y", {"ya","i","yu","i e","yo"},{"ya","i","yu","i e","yo"},"i"},
    {"Z", {"za","'dZ'i","zu","ze","zo"},{"'dZ'a","'dZ'i","'dZ'u","'dZ'e","'dZ'o"},"zu"},
    {"ZH",{"'dZ'a","'dZ'i","'dZ'u","'dZ'e","'dZ'o"},{"'dZ'a","'dZ'i","'dZ'u","'dZ'e","'dZ'o"},"'dZ'i"}
};
typedef struct { int vowel, consonant, stress; } Token;
typedef struct { char phone[MAX_MORA_PHONE+1]; unsigned stress; } Mora;

static int space(unsigned char c)
{ return c==' '||c=='\t'||c=='\n'||c=='\r'||c=='\v'||c=='\f'; }
static unsigned char lower(unsigned char c)
{ return c>='A'&&c<='Z'?(unsigned char)(c+('a'-'A')):c; }
static int column(char c)
{ static const char order[]="aiueo";const char *p=c?strchr(order,c):NULL;return p?(int)(p-order):-1; }
static int match(const char *start,size_t n,const char *name)
{ return strlen(name)==n&&!memcmp(start,name,n); }
static int ends_with(const char *word,size_t length,const char *suffix)
{
    size_t n=strlen(suffix);
    if(n>length)return 0;
    for(size_t i=0;i<n;++i)
        if(lower((unsigned char)word[length-n+i])!=(unsigned char)suffix[i])return 0;
    return 1;
}

static int parse(const char *input,size_t length,Token *out,size_t *count)
{
    size_t pos=0,n=0;
    while(pos<length) {
        while(pos<length&&space((unsigned char)input[pos]))++pos;
        if(pos==length)break;
        size_t first=pos;int v=-1,c=-1,stress=-1;
        while(pos<length&&input[pos]>='A'&&input[pos]<='Z')++pos;
        size_t chars=pos-first;
        if(!chars||chars>2)return 0;
        if(pos<length&&input[pos]>='0'&&input[pos]<='2')stress=input[pos++]-'0';
        if(pos<length&&!space((unsigned char)input[pos]))return 0;
        for(size_t j=0;j<sizeof vowels/sizeof *vowels;++j)
            if(match(input+first,chars,vowels[j].name)){v=(int)j;break;}
        for(size_t j=0;j<sizeof consonants/sizeof *consonants;++j)
            if(match(input+first,chars,consonants[j].name)){c=(int)j;break;}
        if((v>=0&&stress<0)||(v<0&&(c<0||stress>=0)))return 0;
        out[n++]=(Token){v,c,stress};
    }
    *count=n;return n!=0;
}

static int add(Mora *out,size_t capacity,size_t *count,const char *phones,unsigned stress)
{
    const char *p=phones;size_t first=*count;
    if(!p||!*p)return 0;
    while(*p) {
        const char *end=strchr(p,' ');size_t n=end?(size_t)(end-p):strlen(p);
        if(!n||n>MAX_MORA_PHONE||*count>=capacity)return 0;
        memcpy(out[*count].phone,p,n);out[*count].phone[n]=0;
        out[*count].stress=0;++*count;
        if(!end)break;
        p=end+1;
    }
    if(stress&&*count>first)out[*count-1].stress=1;
    return 1;
}

static int nasal(Mora *out,size_t capacity,size_t *count)
{
    if(*count) {
        char *last=out[*count-1].phone;size_t n=strlen(last);
        if(n<MAX_MORA_PHONE&&n&&strchr("aeiouAEIOU",last[n-1])) {
            last[n]='N';last[n+1]=0;return 1;
        }
    }
    return add(out,capacity,count,"uN",0);
}

static unsigned char spelling_vowel(const char *word,size_t length,size_t *at,size_t *position)
{
    while(*at<length&&!strchr("aeiou",lower((unsigned char)word[*at])))++*at;
    if(*at>=length)return 0;
    *position=*at;
    unsigned char result=lower((unsigned char)word[(*at)++]);
    while(*at<length&&strchr("aeiou",lower((unsigned char)word[*at])))++*at;
    return result;
}

static int add_vowel(Mora *out,size_t capacity,size_t *count,const char *phones,
                     char tail,unsigned stress)
{
    if(!add(out,capacity,count,phones,stress))return 0;
    if(tail=='L') {
        char *last=out[*count-1].phone;size_t n=strlen(last);
        if(!n||!strchr("aeiou",last[n-1]))return 0;
        last[n-1]=(char)(last[n-1]-('a'-'A'));
    } else if(tail=='i'||tail=='u') {
        char next[2]={tail,0};if(!add(out,capacity,count,next,0))return 0;
    }
    return 1;
}

int rjp_arpabet_to_japanese(const char *spelling,size_t spelling_length,
                            const char *arpa,size_t arpa_length,unsigned flags,
                            char *output,size_t capacity,size_t *written)
{
    if(!written)return 0;
    *written=0;
    if(!spelling||!spelling_length||!arpa||!arpa_length||arpa_length>MAX_ARPA_BYTES||
       !output||(flags&~127u)||((flags&RJP_GENERAL_FIRST_ACCENT)&&
                              (flags&RJP_GENERAL_ANTEPENULTIMATE_ACCENT)))return 0;
    for(size_t i=0;i<spelling_length;++i) {
        unsigned char c=(unsigned char)spelling[i];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||c=='\''))return 0;
    }
    if(arpa_length>SIZE_MAX/sizeof(Token)-1)return 0;
    Token *tokens=malloc((arpa_length+1)*sizeof *tokens);
    if(!tokens)return 0;
    size_t ntokens=0,nmora=0,orth=0,needed=3,pos=0;int result=0;
    if(!parse(arpa,arpa_length,tokens,&ntokens)||ntokens>(SIZE_MAX-2)/3)goto done;
    size_t limit=ntokens*3+2;
    if(limit>SIZE_MAX/sizeof(Mora))goto done;
    Mora *mora=malloc(limit*sizeof *mora);
    if(!mora)goto done;
    for(size_t i=0;i<ntokens;) {
        Token current=tokens[i];const Consonant *row=NULL;int palatal=0;
        if(current.consonant>=0) {
            row=&consonants[current.consonant];
            if((flags&RJP_GENERAL_POSTVOCALIC_R)&&!strcmp(row->name,"R")&&i&&nmora&&
               tokens[i-1].vowel>=0&&(i+1==ntokens||tokens[i+1].consonant>=0)) {
                const char *before=vowels[tokens[i-1].vowel].name;
                char *last=mora[nmora-1].phone;size_t len=strlen(last);
                if(len&&(!strcmp(before,"AA")||!strcmp(before,"AO"))) {
                    char c=last[len-1];
                    if(c=='a'||c=='o')last[len-1]=(char)(c-('a'-'A'));
                    if(c=='a'||c=='o'||c=='A'||c=='O'){++i;continue;}
                }
            }
            if((flags&RJP_GENERAL_ORTHOGRAPHIC_RULES)&&!strcmp(row->name,"T")&&
               i+2==ntokens&&tokens[i+1].consonant>=0&&
               !strcmp(consonants[tokens[i+1].consonant].name,"S")&&spelling_length>=2&&
               lower((unsigned char)spelling[spelling_length-2])=='t'&&
               lower((unsigned char)spelling[spelling_length-1])=='s') {
                if(!add(mora,limit,&nmora,"'ts'u",0))goto done_mora;
                i+=2;continue;
            }
            if((flags&RJP_GENERAL_ORTHOGRAPHIC_RULES)&&!strcmp(row->name,"S")&&
               i+1==ntokens&&spelling_length&&
               lower((unsigned char)spelling[spelling_length-1])=='z') {
                for(size_t j=0;j<sizeof consonants/sizeof *consonants;++j)
                    if(!strcmp(consonants[j].name,"Z")){row=&consonants[j];break;}
            }
            if((flags&RJP_GENERAL_ORTHOGRAPHIC_RULES)&&!strcmp(row->name,"NG")) {
                if(!nasal(mora,limit,&nmora))goto done_mora;
                if(i+1==ntokens||tokens[i+1].consonant>=0) {
                    if(i+1==ntokens||
                       (strcmp(consonants[tokens[i+1].consonant].name,"G")&&
                        strcmp(consonants[tokens[i+1].consonant].name,"K")))
                        if(!add(mora,limit,&nmora,"gu",0))goto done_mora;
                    ++i;continue;
                }
                for(size_t j=0;j<sizeof consonants/sizeof *consonants;++j)
                    if(!strcmp(consonants[j].name,"G")){row=&consonants[j];break;}
            } else {
            int nasal_phone=!strcmp(row->name,"N")||!strcmp(row->name,"NG")||
                (!strcmp(row->name,"M")&&i+1<ntokens&&tokens[i+1].consonant>=0&&
                 strcmp(consonants[tokens[i+1].consonant].name,"Y"));
            if(nasal_phone&&(i+1==ntokens||tokens[i+1].consonant>=0)) {
                if(!nasal(mora,limit,&nmora))goto done_mora;
                ++i;continue;
            }
            }
            ++i;
            if(i+1<ntokens&&tokens[i].consonant>=0&&
               !strcmp(consonants[tokens[i].consonant].name,"Y")&&tokens[i+1].vowel>=0) {
                palatal=1;++i;
            }
        }
        if(i>=ntokens||tokens[i].vowel<0) {
            if((flags&RJP_GENERAL_CLOSED_SYLLABLE_STOPS)&&row&&nmora&&i>=2&&
               (!strcmp(row->name,"K")||!strcmp(row->name,"P")||!strcmp(row->name,"T"))) {
                Token previous=tokens[i-2];
                int follows_nasal=previous.consonant>=0&&
                    (!strcmp(consonants[previous.consonant].name,"N")||
                     !strcmp(consonants[previous.consonant].name,"NG")||
                     !strcmp(consonants[previous.consonant].name,"M"));
                if(previous.vowel>=0||follows_nasal) {
                    char *last=mora[nmora-1].phone;size_t len=strlen(last);
                    char stop=!strcmp(row->name,"K")?'k':!strcmp(row->name,"P")?'p':'t';
                    if(len&&len<MAX_MORA_PHONE&&strchr("aeiou",last[len-1])) {
                        last[len]=stop;last[len+1]=0;
                    } else if(len&&last[len-1]=='N') {
                        char geminate[MAX_MORA_PHONE+1];
                        size_t rest=strlen(row->alone);
                        if(rest+1>MAX_MORA_PHONE)goto done_mora;
                        geminate[0]=stop;memcpy(geminate+1,row->alone,rest+1);
                        if(!add(mora,limit,&nmora,geminate,0))goto done_mora;
                        continue;
                    }
                }
            }
            if(!row||!add(mora,limit,&nmora,row->alone,0))goto done_mora;
            continue;
        }
        current=tokens[i++];const Vowel *v=&vowels[current.vowel];
        size_t vowel_position=SIZE_MAX;
        unsigned char letter=spelling_vowel(spelling,spelling_length,&orth,&vowel_position);
        char base=v->base,tail=v->tail;
        if((flags&RJP_GENERAL_SCHWA_FROM_SPELLING)&&!strcmp(v->name,"AH")&&
           current.stress==0&&letter&&column((char)letter)>=0)base=(char)letter;
        if(flags&RJP_GENERAL_ORTHOGRAPHIC_RULES) {
            if(row&&(!strcmp(row->name,"SH")||!strcmp(row->name,"ZH"))&&
               !strcmp(v->name,"AH")&&i<ntokens&&tokens[i].consonant>=0&&
               !strcmp(consonants[tokens[i].consonant].name,"N")&&
               (ends_with(spelling,spelling_length,"tion")||
                ends_with(spelling,spelling_length,"tions")||
                ends_with(spelling,spelling_length,"sion")||
                ends_with(spelling,spelling_length,"sions")))base='o';
            if(!strcmp(v->name,"IY")&&letter=='i')tail=0;
            if(!strcmp(v->name,"AE")&&letter=='a'&&vowel_position>0&&row&&
               ((!strcmp(row->name,"K")&&lower((unsigned char)spelling[vowel_position-1])=='c')||
                (!strcmp(row->name,"G")&&lower((unsigned char)spelling[vowel_position-1])=='g')))
                palatal=1;
            if(!strcmp(v->name,"AH")&&current.stress==0&&letter=='e'&&
               vowel_position+1==spelling_length&&row&&i<ntokens&&tokens[i].consonant>=0&&
               (!strcmp(consonants[tokens[i].consonant].name,"L")||
                !strcmp(consonants[tokens[i].consonant].name,"R"))) {
                size_t len=strlen(row->alone);unsigned char last=(unsigned char)row->alone[len-1];
                if(column((char)last)>=0)base=(char)last;
            }
        }
        if((flags&RJP_GENERAL_COMPACT_VOWELS)&&!strcmp(v->name,"EY"))tail=0;
        if((flags&RJP_GENERAL_COMPACT_VOWELS)&&!strcmp(v->name,"OW"))tail=0;
        if((flags&RJP_GENERAL_ORTHOGRAPHIC_RULES)&&!strcmp(v->name,"EY")&&
           (letter=='a'||letter=='e')&&vowel_position+1<spelling_length&&
           (lower((unsigned char)spelling[vowel_position+1])=='i'||
            lower((unsigned char)spelling[vowel_position+1])=='y'))tail='i';
        int col=column(base);if(col<0)goto done_mora;
        static const char *const bare[]={"a","i","u","e","o"};
        const char *phones=row?(palatal?row->palatal[col]:row->row[col]):bare[col];
        if(!add_vowel(mora,limit,&nmora,phones,tail,current.stress==1))goto done_mora;
    }
    if(!nmora)goto done_mora;
    if(flags&RJP_GENERAL_ANTEPENULTIMATE_ACCENT) {
        /* A common loanword hypothesis places accent three morae from the
         * end. Long vowels and a following moraic nasal count separately. */
        size_t total=0,target=0,cumulative=0,chosen=0;
        for(size_t i=0;i<nmora;++i) {
            size_t n=strlen(mora[i].phone);unsigned weight=1;
            if(n&&mora[i].phone[n-1]=='N'){++weight;--n;}
            if(n&&strchr("AEIOU",mora[i].phone[n-1]))++weight;
            total+=weight;
        }
        if(total>3)target=total-3;
        for(size_t i=0;i<nmora;++i) {
            size_t n=strlen(mora[i].phone);unsigned weight=1;
            if(n&&mora[i].phone[n-1]=='N'){++weight;--n;}
            if(n&&strchr("AEIOU",mora[i].phone[n-1]))++weight;
            chosen=i;if(target<cumulative+weight)break;cumulative+=weight;
        }
        for(size_t i=0;i<nmora;++i)mora[i].stress=i==chosen;
    }
    int primary=0;
    for(size_t i=0;i<nmora;++i) {
        if(flags&RJP_GENERAL_FIRST_ACCENT)mora[i].stress=i==0;
        if(mora[i].stress){if(primary)mora[i].stress=0;else primary=1;}
        size_t n=strlen(mora[i].phone);
        if(needed>SIZE_MAX-2-n)goto done_mora;
        needed+=2+n;
    }
    if(!primary)mora[0].stress=1;
    *written=needed;
    if(capacity<=needed){result=-1;goto done_mora;}
    output[pos++]='`';output[pos++]='[';
    for(size_t i=0;i<nmora;++i) {
        size_t n=strlen(mora[i].phone);output[pos++]='.';
        output[pos++]=(char)('0'+mora[i].stress);memcpy(output+pos,mora[i].phone,n);pos+=n;
    }
    output[pos++]=']';output[pos]=0;result=1;
done_mora:
    free(mora);
done:
    free(tokens);return result;
}
