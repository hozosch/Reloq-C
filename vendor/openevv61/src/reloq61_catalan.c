/* Central Catalan, sharing the Castilian voice and prosody tables. */
#include <stdlib.h>
#include <string.h>
#include "delta.h"
#include "reloq61_catalan.h"
#include "delta_lang.h"
#include "reloq_inline_tags.h"
#include "reloq_catalan_characters.h"
#include "reloq_cp1252.h"

extern delta_language delta_lang_eses61;
delta_language delta_lang_caes61;
static char settings[4096];
static unsigned char input_code[256];

void delta_lang_bind_caes61(void)
{
    delta_lang_caes61=delta_lang_eses61;
    delta_lang_caes61.tag="caes61";
    delta_lang_caes61.name="Central Catalan";
    delta_lang_caes61.id=RELOQ61_CATALAN;
    delta_lang_caes61.library_name="Static Engine Central Catalan";
    /* Input keys are indices into the shared alphabet. Only the encoding
     * is shared. Never take a name from the parent character dictionary. */
    const delta_fielddesc *alphabet=&delta_lang_caes61.stmtbl[1].fields[0];
    const char *const *glyph=alphabet->values;
    for(int i=1;i<alphabet->nvalues&&i<=UINT8_MAX;++i)
        if(glyph[i]&&glyph[i][0]&&!glyph[i][1])
            input_code[(unsigned char)glyph[i][0]]=(unsigned char)i;
    const char *source=delta_lang_eses61.ini;
    size_t used=0;
    for(int i=0;i<delta_lang_eses61.ini_size;) {
        if(i+5<=delta_lang_eses61.ini_size&&!memcmp(source+i,"[2.0]",5)) {
            if(used>sizeof settings-6)abort();
            memcpy(settings+used,"[20.0]",6);used+=6;i+=5;
        } else {
            if(used==sizeof settings)abort();
            settings[used++]=source[i++];
        }
    }
    delta_lang_caes61.ini=settings;
    delta_lang_caes61.ini_size=(int32_t)used;
}

/* The input projection disappears before acoustic scheduling. Store the
 * height contrast on the newly inserted vowel itself. The base phone still
 * supplies syllabification, transitions and duration. */
static void *ca_phone(void *state,int32_t token_ref)
{
    delta_state *d=state;
    const delta_token *token=EVV_AT(const delta_token *,token_ref);
    if(!token||!token->value)return NULL;
    int32_t at=EVV_REF(vmover(d,EVV_AT(void *,token->value),4));
    int32_t node=at?vgetsc(d,0,0,at,4):0;
    if(!node||(*EVV_AT(int32_t *,node)&2))return NULL;
    return TFLDS(EVV_AT(void *,node));
}

void reloq61_ca_set_height(void *state,int32_t token_ref,unsigned phone)
{
    void *record=ca_phone(state,token_ref);
    if(record&&*(uint8_t *)delta_record_field(&vstmtbl[4],0,record)==phone)
        *(uint8_t *)delta_record_field(&vstmtbl[4],6,record)=phone==31?1:2;
}

const char *reloq61_ca_special(void *state,int32_t token_ref)
{
    void *record=ca_phone(state,token_ref);
    if(!record)return NULL;
    unsigned name=*(uint8_t *)delta_record_field(&vstmtbl[4],0,record);
    unsigned height=*(uint8_t *)delta_record_field(&vstmtbl[4],6,record);
    if(name==31&&height==1)return "A";
    if(name==30&&height==2)return "E";
    if(name==32&&height==2)return "O";
    if(name==23)return "H";
    return NULL;
}

/* Western ECI input is CP1252. Keep stress and hiatus independent of
 * vowel quality, so the same syllabifier can serve other varieties. */
#include "reloq61_catalan_vowels.h"

/* Bound syllable and stress markers too. The Castilian parser limits
 * a single pronunciation group to 96 bytes, even for an unbroken URL. */
enum { WORD_LIMIT=30, PHONE_LIMIT=2*WORD_LIMIT+8 };
struct ca_output {
    char *text;
    size_t length,capacity;
    int failed;
    int abbreviations;
    reloq61_ca_spr_check valid_spr;
    void *spr_context;
};

static void append(struct ca_output *b,const char *s,size_t n)
{
    if(!n||b->failed)return;
    if(n>=SIZE_MAX-b->length){b->failed=1;return;}
    size_t need=b->length+n+1;
    if(need>b->capacity) {
        size_t cap=need<=SIZE_MAX/2?2*need:need;
        char *p=realloc(b->text,cap);
        if(!p){b->failed=1;return;}
        b->text=p;b->capacity=cap;
    }
    memcpy(b->text+b->length,s,n);b->length+=n;
    b->text[b->length]=0;
}
static void put(struct ca_output *b,const char *s){append(b,s,strlen(s));}
static int one_of(int c,const char *s){return c&&strchr(s,c)!=NULL;}
static int starts(const char *w,const char *s){return !strncmp(w,s,strlen(s));}
static int ends(const char *w,const char *s)
{
    size_t n=strlen(w),m=strlen(s);
    return n>=m&&!strcmp(w+n-m,s);
}
static int listed(const char *w,const char *list)
{
    size_t n=strlen(w);
    if(!n)return 0;
    for(const char *p=list;(p=strstr(p,w));++p)
        if((p==list||p[-1]==' ')&&(!p[n]||p[n]==' '))return 1;
    return 0;
}

static int lower(int c)
{
    if(c==0x8a||c==0x8c||c==0x8e)return c+16;
    if(c==0x9f)return 0xff;
    return (c>='A'&&c<='Z')||(c>=192&&c<=222&&c!=215)?c+32:c;
}
static int letter(int c)
{
    c=lower(c);
    return (c>='a'&&c<='z')||(c>=0xdf&&c<=0xff&&c!=0xf7)||
           c==0x83||c==0x9a||c==0x9c||c==0x9e;
}
static int digit(int c){return c>='0'&&c<='9';}
static char base_letter(int c)
{
    c=lower(c);
    if(c>=224&&c<=229)return 'a';
    if(c==231||c==0xdf||c==0x9a)return 's';
    if(c==0x9e)return 'z';
    if(c==0x83)return 'f';
    if(c==0xe6||c==0x9c)return 'e';
    if(c==0xf0)return 'd';
    if(c==0xf8)return 'o';
    if(c==0xfd||c==0xff)return 'i';
    if(c==0xfe)return 't';
    if(c>=232&&c<=235)return 'e';
    if(c>=236&&c<=239)return 'i';
    if(c>=242&&c<=246)return 'o';
    if(c>=249&&c<=252)return 'u';
    if(c==241)return 'N';
    return (char)c;
}
static int vowel(int c){return one_of(c,"aeiou");}
static int apostrophe(int c){return c=='\''||c==0x92||c==0x91;}
static int space(int c){return c==' '||c=='\t'||c==160;}

/* Return the Central stressed vowel. Written accents take precedence over
 * dictionary hints. Inflections and novel words use productive defaults. */
static char central_mid(const char *w,const char *raw,int at)
{
    char v=w[at];
    if(v!='e'&&v!='o')return v;
    /* Current spelling drops the diacritic in soc. */
    if(!strcmp(w,"soc"))return 'o';
    if(listed(w,"festa festes guilem"))return 'e';
    if(!strcmp(raw,"bueno"))return 'E';
    if(listed(w,"trenta guillem guillems guillema guillemes envers col\267legi col\267legis"))return 'E';
    /* Stressed -oi and its plural keep open o (noi, herois, combois).
     * An explicit accent was handled before the lexical lookup. */
    if(v=='o'&&listed(w+at,"oi ois oira oires")&&!listed(w,"coi cois"))return 'O';
    size_t lo=0,hi=sizeof ca_mid_vowels/sizeof *ca_mid_vowels;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        int cmp=strcmp(raw,ca_mid_vowels[mid].word);
        if(cmp<0)hi=mid;
        else if(cmp>0)lo=mid+1;
        else {
            char quality=ca_mid_vowels[mid].vowel;
            if(lower(quality)==v)return quality;
            break;
        }
    }
    /* The table has feines but lacks its singular. Keep the open e
     * of the diminutive in miqueta without changing feta or treta. */
    if(listed(w,"feina miqueta miquetes"))return 'E';
    if(listed(w,"disset setze menys verda verdes verd verds tecla tecles obert oberta oberts obertes"))return 'E';
    if(listed(w,"jordi jove joves home sobre nostra nostre nostres"))return 'O';
    if(listed(w,"llengua llengues temps veure teva teves seva seves tenen tens sempre fer ser primera primeres tercera terceres correu correus"))return 'e';
    if(listed(w,"bon bons bona bones porta portes cosa coses sol sols nom noms home homes nova noves poble pobles escola escoles hora hores fora resposta respostes ordre obre obren pot pots joc jocs lloc llocs foc focs nou nous sou prou com jo fort forts torn torna toca vol vols volen dol dols"))return 'O';
    if(listed(w,"mon molt molts molta moltes dos son tot tots tota totes no o on gos gossos boca bo amor color por flor fos funciona ordinador lector senyor millor dotze catorze onze"))return 'o';
    if(listed(w,"set tres deu tretze setze zero verd verds terra terres cel peu peus veu veus preu preus res aquesta aquestes aquest aquests esquerra text textos obert oberta cert certa lletra lletres tela adreca"))return 'E';
    const char *tail=w+at;
    /* Productive first-person plural (estem, deixem, parlem). Keep
     * lexical readings above and leave the future in -rem alone. */
    if(!strcmp(tail,"em")&&at>0&&w[at-1]!='r')return 'E';
    if(v=='e'&&(starts(tail,"err")||starts(tail,"ecte")||starts(tail,"ert")||
       listed(tail,"el els eu eus ei eis era eres esa eses endre estre estres")))return 'E';
    if(v=='o'&&(starts(tail,"orr")||starts(tail,"ort")||starts(tail,"ost")||
       listed(tail,"oc ocs ol ols ola oles ova oves osos ou ous")))return 'O';
    return v;
}

/* Central-specific vowel choices are isolated from stress placement and
 * the orthographic rules. A western variety needs its own reduction and
 * lexical vowel inventory as well as different coda and prosody rules. */
static char central_vowel(const char *w,const char *raw,int i,int stress,int secondary,int accent,int verb)
{
    char c=w[i];
    if(i==stress||i==secondary) {
        if(i==accent)return (unsigned char)raw[i]==232?'E':(unsigned char)raw[i]==242?'O':c;
        if(c=='o'&&listed(w,"dona dones"))return verb?'o':'O';
        return central_mid(w,raw,i);
    }
    if(c=='e'&&(one_of(w[i+1],"ae")||(i&&w[i-1]=='e'&&i<stress)))return 'e';
    if(c=='e'||c=='a')return 'A';
    return c=='o'?'u':c;
}

static int prefix_hiatus(const char *w,int i)
{
    /* A productive prefix can suppress the diaeresis on i/u. Avoid
     * treating every initial rei- (rei, reina, reial) as a prefix. */
    if(i==2)return starts(w,"reun")||starts(w,"reimp")||starts(w,"reinic")||
        starts(w,"reint")||starts(w,"reinc")||starts(w,"reins")||starts(w,"reinv")||
        starts(w,"reivind")||starts(w,"reutil")||starts(w,"coinc");
    return i==3&&(starts(w,"preins")||starts(w,"preinf")||starts(w,"preuni"));
}

static int keep_r(const char *w)
{
    return listed(w,"mar mars car cars cor cors or ors por pors pur purs dur durs clar clars curt bar bars far fars par pars rar rars mur murs tir tirs gir girs amor amors favor favors motor motors interior interiors exterior exteriors superior inferiors inferior superiors error errors autor autors valor valors color colors honor honors calor humor futur futurs segur segurs particular particulars popular populars escolar escolars regular regulars familiar familiars militar militars singular singulars caracter caracters per envers")||
        ends(w,"ior")||ends(w,"iors");
}

static int onset_pair(char a,char b)
{
    return (one_of(a,"pbkgftd")&&b=='r')||(one_of(a,"pbkgf")&&b=='l')||
           (a=='d'&&one_of(b,"Zz"))||(a=='t'&&b=='s');
}

/* Phones are syllabified after digraph resolution. The stress index
 * refers to a vowel in the phone string, never a spelling offset. */
enum group_part { WHOLE, AFTER_VOWEL, TENS, FIRST_NUMBER, LAST_NUMBER };
static void syllables(struct ca_output *b,char *ph,int stress,int secondary,enum group_part part)
{
    int first=0;
    if(part!=LAST_NUMBER)put(b,"`[");
    for(int i=0;ph[i];++i) {
        if(!one_of(ph[i],"aeiouAEO"))continue;
        int end=i+1;
        while(ph[end]&&!one_of(ph[end],"aeiouAEO"))++end;
        int stop=end;
        if(ph[end]) {
            if(stop>i+1&&one_of(ph[stop-1],"yw")&&(stop>i+2||ph[end+1]))--stop;
            if(stop>i+1&&!one_of(ph[stop-1],"yw")) {
                --stop;
                if(stop>i+1&&onset_pair(ph[stop-1],ph[stop]))--stop;
            }
        }
        /* The Castilian parser accepts 0 and 1 only. */
        put(b,i==stress||i==secondary?".1":".0");
        append(b,ph+first,(size_t)(stop-first));
        first=stop;
    }
    if(part!=FIRST_NUMBER&&part!=TENS)put(b,"]");
}

/* A weak word loses stress in running speech. Pronouns following a
 * hyphen have their own reduction pattern. */
enum word_result { NO_WORD, WEAK_WORD, STRONG_WORD, OPEN_WORD, LINKED_GLIDE };
static enum word_result word(struct ca_output *b,const unsigned char *src,int n,
                 int prefix,int suffix,int next,int weak,int isolated,int enclitic,int verb,
                 enum group_part part)
{
    char w[WORD_LIMIT+4]={0},raw[WORD_LIMIT+1]={0},ph[PHONE_LIMIT]={0};
    char glide[WORD_LIMIT+1]={0};
    int nucleus[WORD_LIMIT],count=0,accent=-1,secondary=-1;
    for(int i=0;i<n;++i) {
        int c=lower(src[i]);
        raw[i]=(char)c;
        w[i]=base_letter(c);
        if(one_of(c,"\340\341\350\351\355\362\363\372"))accent=i;
    }
    for(int i=0;i<n;++i) {
        char c=w[i],prev=i?w[i-1]:0,after=w[i+1];
        if(!vowel(c))continue;
        if(one_of(c,"iu")&&prefix_hiatus(w,i)) {
            nucleus[count++]=i;
            continue;
        }
        if(c=='u'&&!strcmp(raw,"bueno")) {
            /* The conversational interjection has a short opening glide. */
            glide[i]='w';
        } else if(c=='u'&&one_of(prev,"gq")&&vowel(after)&&i!=accent) {
            glide[i]=one_of(after,"ei")&&src[i]!=0xfc&&src[i]!=0xdc?'-':'w';
        } else if(c=='i'&&after=='x'&&lower(src[i])!=0xef&&vowel(prev)&&i!=accent&&!glide[i-1]) {
            glide[i]='-';
        } else if(c=='i'&&after=='g'&&lower(src[i])!=0xef&&(!w[i+2]||!strcmp(w+i+2,"s"))&&
                  vowel(prev)&&!glide[i-1]&&i!=accent) {
            glide[i]='-';
        } else if(prev=='c'&&starts(raw+i,"ial")) {
            /* Spoken -cial- has one nucleus: o-fi-cials, so-cials.
             * Match the original spelling so í and ï retain hiatus. */
            glide[i]='y';
        } else if(c=='i'&&i>0&&i!=accent&&lower(src[i])!=0xef&&
                  !vowel(prev)&&listed(w+i,"io ions ia ies")) {
            /* Common spoken contractions in -ció and posttonic -ia.
             * Keep an isolated stressed i and the hiatus of dia, via, etc. */
            if((after=='o'&&(accent==i+1||ends(w,"ions")))||
               (one_of(after,"ae")&&accent>=0&&accent<i))glide[i]='y';
        } else if(c=='i'&&vowel(prev)&&!glide[i-1]&&
                  (listed(w+i,"ir int irs irem ireu iria iries irien")||
                   (accent>i&&listed(w+i,"ire ira iran")))) {
            /* Infinitives, gerunds and inflections such as agrair and
             * agrairé have hiatus. Aire and boira have a falling glide. */
        } else if(one_of(c,"iu")&&i!=accent&&lower(src[i])!=0xef&&lower(src[i])!=0xfc&&
                  ((!i&&c=='i'&&vowel(after))||(i==1&&prev=='h'&&vowel(after)&&c=='i')||
                  (vowel(prev)&&!glide[i-1]))) {
            glide[i]=c=='i'?'y':'w';
        }
        if(!glide[i])nucleus[count++]=i;
    }
    if(!count)return NO_WORD;
    int last=n-(raw[n-1]=='s'&&n>1);
    int penult=(vowel(w[last-1])&&!glide[last-1])||ends(w,"en")||ends(w,"in");
    int stress=accent>=0?accent:nucleus[count-1-(penult&&count>1)];
    if(ends(w,"ment")&&count>=3&&(accent>=0||ends(w,"cialment")||
       listed(w,"lentament clarament segurament novament realment generalment normalment exactament directament finalment"))) {
        if(accent>=0)secondary=accent;
        else secondary=nucleus[count-(ends(w,"ament")?3:2)];
        stress=nucleus[count-1];
    }
    if(!isolated&&accent<0&&listed(w,"el la els les un una uns unes de del dels pel pels per en amb al als a i ni que si em et es ens us me te se li ho hi ma ta sa mon ton son mos tos sos"))weak=1;
    /* In tres-cents and tres-centes, stress falls on cent. Standalone
     * tres and the last part of vint-i-tres retain open e. */
    if(part==FIRST_NUMBER&&!strcmp(w,"tres"))weak=1;
    if(weak&&count==1)stress=-1;
    int len=0,st=-1,sec=-1;
    if(prefix)ph[len++]=(char)prefix;
    for(int i=0;i<n;++i) {
        int c=w[i],before=i?w[i-1]:0,d=w[i+1],e=w[i+2];
        int final=i==last-1;
        if(vowel(c)) {
            if(glide[i]) {
                if(glide[i]!='-')ph[len++]=glide[i];
                continue;
            }
            if(i==stress)st=len;
            if(i==secondary)sec=len;
            /* The conjunction keeps [ɔ] even without stress. The
             * standalone letter has stressed [o]. */
            if(n==1&&raw[0]=='o')ph[len++]=weak?'O':'o';
            else ph[len++]=central_vowel(w,raw,i,stress,secondary,accent,verb);
            continue;
        }
        switch(c) {
        case 'h':continue;
        case 'c':
            if(d=='h'){c=final||!e?'k':'C';++i;}
            else c=one_of(d,"ei")?'s':'k';
            break;
        case 'q':c='k';break;
        case 'v':c='b';break;
        case 'w':c='w';break;
        case 'g':
            if(before=='i'&&final){c='C';break;}
            if(one_of(d,"ei"))c='Z';
            break;
        case 'j':c='Z';break;
        case 'l':
            if(d=='l'){c='L';++i;}
            /* In Central speech l·l is a single ordinary l. Keep the
             * dot in the dictionary key and distinguish palatal ll. */
            else if((unsigned char)d==0xb7&&e=='l')i+=2;
            break;
        case 'n':
            if(d=='y'){c='N';++i;}
            else if(one_of(d,"pbmv"))c='m';
            else if(d=='q'||(one_of(d,"gc")&&!one_of(e,"ei")))c='H';
            break;
        case 'y':c='y';break;
        case 'r':
            if(d=='r'){c='R';++i;}
            else if(!i||one_of(before,"nls"))c='R';
            else if(final&&!enclitic&&vowel(before)&&!keep_r(w)&&
                    (count>1||listed(w,"fer ser dir")))continue;
            break;
        case 's':
            /* Both cedilla and sharp s stay voiceless between vowels. */
            if((unsigned char)raw[i]==231||(unsigned char)raw[i]==0xdf)break;
            if(d=='s')++i;
            else if(vowel(before)&&vowel(d))c='z';
            else if(d=='t'&&listed(w,"aquest aquests")&&!vowel(next))continue;
            break;
        case 'x':
            if(starts(w,"fix")||starts(w,"mix")||starts(w,"max")||starts(w,"text")||
               listed(w,"exit exits index proxim proxima proxims proximes connexio connexions complex reflex lux")) {
                ph[len++]='k';c='s';
            } else if(!i||before=='i'||before=='u'||!vowel(before))c='S';
            else if(i==1&&before=='e'&&(vowel(d)||d=='h')){ph[len++]='g';c='z';}
            else {ph[len++]='k';c='s';if(d=='c'&&one_of(e,"ei"))++i;}
            break;
        case 't':
            if(d=='x'){c='C';++i;}
            else if(d=='j'||(d=='g'&&one_of(e,"ei"))){ph[len++]='d';c='Z';++i;}
            else if(d=='z'){ph[len++]='d';c='z';++i;}
            else if(d=='l'&&e=='l'){c='L';i+=2;}
            break;
        case 'b':case 'd':case 'p':case 'k':case 'm':case 'f':case 'z':case 'N':break;
        default:continue;
        }
        if(final) {
            if((one_of(c,"td")&&before=='r'&&d=='s')||
               (one_of(c,"td")&&one_of(before,"ln")&&!(enclitic==2&&before=='n'))||
               (one_of(c,"pb")&&before=='m')||
               (one_of(c,"kg")&&before=='n'))continue;
            if(c=='b')c='p';
            if(c=='d')c='t';
            if(c=='g')c='k';
            if(c=='z')c='s';
        }
        if(c=='s'&&len&&ph[len-1]=='s')continue;
        ph[len++]=(char)c;
    }
    /* dues-centes, dos-cents, tres-cents and sis-cents have a single
     * continuous sibilant where the two spellings meet. */
    if(part==FIRST_NUMBER&&next=='s'&&len&&ph[len-1]=='s')ph[--len]=0;
    if(suffix&&!one_of(suffix,"yw"))ph[len++]=(char)suffix;
    if(listed(w,"amb")&&vowel(next))ph[len++]='b';
    if(listed(w,"molt sant vint")&&vowel(next))ph[len++]='t';
    if(!strcmp(w,"per")&&len)ph[len-1]='r';
    /* Assimilation across a syllable or unbroken word boundary. */
    for(int i=len-1;i>=0;--i) {
        int right=i+1<len?ph[i+1]:next;
        int voiced=one_of(right,"bdgmnrlLvzZNHR")||(i==len-1&&vowel(right));
        if(voiced&&ph[i]=='s')ph[i]='z';
        if(voiced&&ph[i]=='S')ph[i]='Z';
        if(ph[i]=='n'&&one_of(right,"pbm"))ph[i]='m';
        if(ph[i]=='n'&&one_of(right,"kgq"))ph[i]='H';
    }
    /* A following i or ho can form a falling diphthong (pa i vi,
     * aquí ho deixem). Identical adjacent vowels need only one nucleus. */
    int linked=one_of(suffix,"yw")&&st>=0&&len&&one_of(ph[len-1],"aeiouAEO");
    if(linked&&ph[len-1]!=(suffix=='y'?'i':'u'))ph[len++]=(char)suffix;
    /* A stressed vowel can absorb a following schwa.
     * Two adjacent schwas also coalesce (miqueta això). Only drop a
     * whole weak nucleus before a simple onset or s + voiceless stop.
     * Leave hiatus, glides, and syllables with a nasal coda intact. */
    int elide=part==AFTER_VOWEL&&st>0&&ph[0]=='A'&&
        ((!one_of(ph[1],"aeiouAEOyw")&&one_of(ph[2],"aeiouAEO"))||
         (ph[1]=='s'&&one_of(ph[2],"ptk")));
    /* Before a complement, keep the closed e of sense but give the
     * following word the accent. Leave phrase-final sense independent. */
    if(next&&!strcmp(raw,"sense"))st=-1;
    /* Keep the full vowel of the tens (especially open e in trenta)
     * but give only the unit a pitch accent in a compound numeral. */
    syllables(b,ph+elide,part==TENS?-1:st-elide,sec-elide,part);
    if(linked)return LINKED_GLIDE;
    if(st<0)return WEAK_WORD;
    return st==len-1||ph[len-1]=='A'?OPEN_WORD:STRONG_WORD;
}

static const char *const units[]={"zero","un","dos","tres","quatre","cinc",
    "sis","set","vuit","nou","deu","onze","dotze","tretze","catorze",
    "quinze","setze","disset","divuit","dinou"};
static const char *const tens[]={"","","vint","trenta","quaranta","cinquanta",
    "seixanta","setanta","vuitanta","noranta"};

enum gender { ABSOLUTE, MASCULINE, FEMININE };
static void cardinal(struct ca_output *b,uint64_t number,enum gender gender)
{
    /* Long scale. The multiplier of a million/billion is masculine. */
    static const struct {uint64_t value;const char *singular,*plural;} scales[]={
        {UINT64_C(1000000000000000000),"trili\363","trilions"},
        {UINT64_C(1000000000000),"bili\363","bilions"},
        {1000000,"mili\363","milions"},
        {1000,"mil","mil"}
    };
    for(size_t i=0;i<sizeof scales/sizeof *scales;++i) {
        uint64_t scale=scales[i].value;
        if(number<scale)continue;
        uint64_t multiple=number/scale;
        if(multiple!=1||scale!=1000) {
            cardinal(b,multiple,scale==1000&&gender==FEMININE?FEMININE:MASCULINE);
            put(b," ");
        }
        put(b,multiple==1?scales[i].singular:scales[i].plural);
        number%=scale;
        if(!number)return;
        put(b," ");
    }
    if(number>=100) {
        if(number>=200) {
            put(b,number/100==2&&gender==FEMININE?"dues":units[number/100]);
            put(b,gender==FEMININE?"-centes":"-cents");
        } else put(b,"cent");
        number%=100;
        if(!number)return;
        put(b," ");
    }
    if(number>=20) {
        put(b,tens[number/10]);
        if(!(number%10))return;
        put(b,number<30?"-i-":"-");
        number%=10;
    }
    if(number==1)put(b,gender==FEMININE?"una":gender==MASCULINE?"un":"u");
    else if(number==2&&gender==FEMININE)put(b,"dues");
    else put(b,units[number]);
}

static int read_key(const unsigned char *s,char *key,int limit)
{
    int n=0;
    while(n<limit&&letter(s[n])){key[n]=base_letter(s[n]);++n;}
    key[n]=0;
    return n;
}
static const unsigned char *skip_spaces(const unsigned char *s)
{
    while(space(*s))++s;
    return s;
}

static enum gender following_gender(const unsigned char *s)
{
    if(!space(*s))return ABSOLUTE;
    const unsigned char *p=skip_spaces(s);
    if(lower(*p)=='d'&&apostrophe(p[1]))return ABSOLUTE;
    char key[WORD_LIMIT+1];
    read_key(p,key,WORD_LIMIT);
    if(!*key||listed(key,"i o de del dels a al als en es son per amb que entre mes menys fins sobre"))return ABSOLUTE;
    if(listed(key,"dia dies problema problemes programa programes sistema sistemes mapa mapes idioma idiomes tema temes homes cotxes llibres metres euros missatges nombres mesos segons minuts anys"))return MASCULINE;
    if(listed(key,"nit nits part parts ciutat ciutats canco cancons persona persones vegada vegades llum llums unitat unitats xarxa xarxes claus veus sessions opcions notificacions")||
       ends(key,"a")||ends(key,"es")||ends(key,"cio")||ends(key,"cions")||ends(key,"tat")||ends(key,"tats"))return FEMININE;
    return MASCULINE;
}
static void digits(struct ca_output *b,const unsigned char *s,size_t n)
{
    for(size_t i=0;i<n;++i)if(digit(s[i])) {
        if(i)put(b," ");
        cardinal(b,s[i]-'0',ABSOLUTE);
    }
}

/* Accept complete calendar dates only, leaving short fractions alone. */
static size_t calendar_date(struct ca_output *b,const unsigned char *s,size_t i,unsigned day)
{
    static const char *const months[]={"","de gener","de febrer","de mar\347",
        "d'abril","de maig","de juny","de juliol","d'agost","de setembre",
        "d'octubre","de novembre","de desembre"};
    static const unsigned days[]={0,31,28,31,30,31,30,31,31,30,31,30,31};
    int sep=s[i++];
    if(!one_of(sep,"/-")||!digit(s[i])||!day)return 0;
    unsigned month=s[i++]-'0';
    if(digit(s[i]))month=month*10+s[i++]-'0';
    if(!month||month>12||s[i++]!=sep)return 0;
    unsigned year=0;
    for(int k=0;k<4;++k) {
        if(!digit(s[i]))return 0;
        year=year*10+s[i++]-'0';
    }
    int leap=year%4==0&&(year%100!=0||year%400==0);
    if(!year||digit(s[i])||day>days[month]+(month==2&&leap))return 0;
    cardinal(b,day,ABSOLUTE);
    put(b," ");put(b,months[month]);put(b," de ");
    cardinal(b,year,ABSOLUTE);
    return i;
}

static size_t measure(struct ca_output *b,const unsigned char *s,uint64_t value,int fractional)
{
    static const struct {const char *symbol,*one,*many;} units_of_measure[]={
        {"%","per cent","per cent"},
        {"km/h","quil\362metre per hora","quil\362metres per hora"},
        {"km","quil\362metre","quil\362metres"},{"cm","cent\355metre","cent\355metres"},
        {"mm","mil\267l\355metre","mil\267l\355metres"},{"m","metre","metres"},
        {"kg","quilogram","quilograms"},{"g","gram","grams"},
        {"mg","mil\267ligram","mil\267ligrams"},{"min","minut","minuts"},
        {"MB","megabait","megabaits"},{"GB","gigabait","gigabaits"},
        {"\260C","grau Celsius","graus Celsius"}
    };
    const unsigned char *p=skip_spaces(s);
    for(size_t j=0;j<sizeof units_of_measure/sizeof *units_of_measure;++j) {
        const char *symbol=units_of_measure[j].symbol;
        size_t n=strlen(symbol);
        if(!strncmp((const char *)p,symbol,n)&&!letter(p[n])&&!digit(p[n])&&!apostrophe(p[n])) {
            if(!fractional)cardinal(b,value,MASCULINE);
            put(b," ");
            put(b,!fractional&&value==1?units_of_measure[j].one:units_of_measure[j].many);
            return (size_t)(p-s)+n;
        }
    }
    return 0;
}

static size_t number_text(struct ca_output *b,const unsigned char *s)
{
    size_t i=0,count=0;
    uint64_t value=0;
    int overflow=0,separator=0;
    while(digit(s[i])) {
        int d=s[i++]-'0';
        if(value>(UINT64_MAX-d)/10)overflow=1;
        else value=value*10+d;
        ++count;
        if((s[i]=='.'||s[i]==160||s[i]==' ')&&(separator?s[i]==separator:count<=3)&&
           digit(s[i+1])&&digit(s[i+2])&&digit(s[i+3])&&!digit(s[i+4]))separator=s[i++];
    }
    if(count<=2&&one_of(s[i],"/-")) {
        size_t date=calendar_date(b,s,i,(unsigned)value);
        if(date)return date;
    }
    if(count<=2&&value<24&&s[i]==':'&&digit(s[i+1])&&s[i+1]<'6'&&digit(s[i+2])&&!digit(s[i+3])) {
        cardinal(b,value,FEMININE);
        unsigned minutes=10*(s[i+1]-'0')+s[i+2]-'0';
        if(!minutes)put(b," en punt");
        else {put(b," i ");cardinal(b,minutes,MASCULINE);}
        return i+3;
    }
    if(overflow||(s[0]=='0'&&count>1)) {
        digits(b,s,i);
        return i;
    }
    if(value&&value<=10) {
        static const char *const ordinals[]={"","primer","segon","tercer","quart","cinqu\350",
            "sis\350","set\350","vuit\350","nov\350","des\350"};
        static const char *const feminine[]={"","primera","segona","tercera","quarta","cinquena",
            "sisena","setena","vuitena","novena","desena"};
        if(s[i]&&!letter(s[i+1])&&(s[i]=='a'||s[i]==186||s[i]==170||
            s[i]==(value<=4?" rnrt"[value]:232))) {
            put(b,s[i]=='a'||s[i]==170?feminine[value]:ordinals[value]);
            return i+1;
        }
    }
    if(s[i]==','&&digit(s[i+1])) {
        size_t end=i+2+digit(s[i+2]);
        const unsigned char *symbol=skip_spaces(s+end);
        if(*symbol==128) {
            unsigned cents=10*(s[i+1]-'0')+(end==i+3?s[i+2]-'0':0);
            if(value||!cents) {
                cardinal(b,value,MASCULINE);
                put(b,value==1?" euro":value&&value%1000000==0?" d'euros":" euros");
            }
            if(cents) {
                if(value)put(b," i ");
                cardinal(b,cents,MASCULINE);
                put(b,cents==1?" c\350ntim":" c\350ntims");
            }
            return (size_t)(symbol-s)+1;
        }
    }
    if((s[i]==','||s[i]=='.')&&digit(s[i+1])) {
        cardinal(b,value,ABSOLUTE);
        put(b,s[i]==','?" coma ":" punt ");
        size_t start=++i;
        while(digit(s[i]))++i;
        if(i-start<=2&&s[start]!='0')
            cardinal(b,i-start==1?s[start]-'0':10*(s[start]-'0')+s[start+1]-'0',ABSOLUTE);
        else digits(b,s+start,i-start);
        i+=measure(b,s+i,value,1);
    } else {
        size_t used=measure(b,s+i,value,0);
        if(used)return i+used;
        enum gender g=following_gender(s+i);
        const unsigned char *unit=skip_spaces(s+i);
        if(*unit==128)g=MASCULINE;
        cardinal(b,value,g);
        if(value>=1000000&&value%1000000==0&&g!=ABSOLUTE) {
            if(*unit==128) {
                put(b," d'euros");
                return (size_t)(unit-s)+1;
            }
            const unsigned char *start=unit+(lower(*unit)=='h');
            if(vowel(base_letter(*start))&&!(lower(*start)=='i'&&vowel(base_letter(start[1])))) {
                size_t len=0;
                while(len<WORD_LIMIT&&letter(unit[len]))++len;
                if(!letter(unit[len])&&!apostrophe(unit[len])) {
                    put(b," d'");
                    append(b,(const char *)unit,len);
                    return (size_t)(unit-s)+len;
                }
            }
            put(b," de");
        }
        if(*unit==128) {
            put(b,value==1?" euro":" euros");
            return (size_t)(unit-s)+1;
        }
    }
    return i;
}

static const char *character(unsigned char c)
{
    return reloq_ca_character_name(reloq_cp1252_scalar(c));
}

/* The shared engine can request a name on its own, without an ECI
 * spelling command. Resolve the original input token before any language
 * dictionary lookup, including the special handling of the digit one. */
int reloq61_ca_insert_name(void *state)
{
    delta_state *d=state;
    if(!d->lpta.node||!d->rpta.node)return 1;
    int32_t at=EVV_REF(vmover(d,EVV_AT(int32_t *,d->lpta.node),1));
    int32_t end=EVV_REF(vmover(d,EVV_AT(int32_t *,d->rpta.node),1));
    int32_t node=at?vgetsc(d,0,0,at,1):0;
    if(!node||(*EVV_AT(int32_t *,node)&2))return 1;
    int32_t next=*EVV_AT(int32_t *,node+4)&~3;
    if(!next||EVV_REF(vmover(d,EVV_AT(int32_t *,next),1))!=end)return 1;
    const delta_fielddesc *alphabet=&vstmtbl[1].fields[0];
    const char *const *glyph=alphabet->values;
    int key=*(const uint8_t *)delta_record_field(&vstmtbl[1],0,TFLDS(EVV_AT(void *,node)));
    if(key>=alphabet->nvalues||!glyph[key]||!glyph[key][0]||glyph[key][1])return 1;
    const char *name=character((unsigned char)glyph[key][0]);
    if(!name)return 1;
    uint8_t encoded[UINT8_MAX];
    size_t n=0;
    while(*name) {
        unsigned char c=(unsigned char)*name++;
        if(c==0x92)c=39; /* typographic apostrophe in Catalan names */
        if(!input_code[c]||n==sizeof encoded)return 1;
        encoded[n++]=input_code[c];
    }
    return insert_2pt_s(d,1,(uint8_t)n,encoded,0);
}

static int initial(const unsigned char *s)
{
    if(*s=='-')++s;
    s=skip_spaces(s);
    /* Use the spoken onset for assimilation in expressions like a les 11. */
    if(digit(*s)) {
        struct ca_output num={0};
        number_text(&num,s);
        int onset=num.text&&!num.failed?initial((const unsigned char *)num.text):0;
        free(num.text);
        return onset;
    }
    if(lower(*s)=='h')++s;
    if(!letter(*s))return 0;
    int c=base_letter(*s);
    if(c=='v')return 'b';
    if(c=='j'||(c=='g'&&one_of(base_letter(s[1]),"ei")))return 'Z';
    if(c=='c')return one_of(base_letter(s[1]),"ei")?'s':'k';
    return c;
}

/* One prosodic group per compound, with the same word rules for
 * written and expanded numbers. Never join arbitrary hyphenated words. */
static size_t compound(struct ca_output *b,const unsigned char *src,int len,
                       const char *key,int following,int lookup)
{
    const unsigned char *sep=src+len,*tail=sep;
    int twenty=!strcmp(key,"vint");
    int hundreds=listed(key,"dos dues tres quatre cinc sis set vuit nou");
    if(twenty) {
        if(*sep=='-'&&lower(sep[1])=='i'&&sep[2]=='-')tail+=3;
        else if(space(*sep)) {
            tail=skip_spaces(sep);
            if(lower(*tail)!='i'||!space(tail[1]))return 0;
            tail=skip_spaces(tail+1);
        } else return 0;
    } else if(hundreds) {
        if(*sep=='-')++tail;
        else if(space(*sep))tail=skip_spaces(sep);
        else return 0;
    } else {
        if(*sep!='-'||!listed(key,"trenta quaranta cinquanta seixanta setanta vuitanta noranta"))return 0;
        ++tail;
    }
    char right[WORD_LIMIT+1];
    int n=read_key(tail,right,WORD_LIMIT);
    if(!listed(right,hundreds?"cents centes":"u un una dos dues tres quatre cinc sis set vuit nou")
       ||apostrophe(tail[n])||(lookup&&reloq61_ca_entry(tail,n)))return 0;
    if(twenty)put(b,"`[.0bin.0ti");
    else word(b,src,len,0,0,initial(tail),0,1,0,0,hundreds?FIRST_NUMBER:TENS);
    word(b,tail,n,0,0,tail[n]?initial(tail+n):following,0,1,0,0,LAST_NUMBER);
    return (size_t)(tail+n-sep);
}

static const char *abbreviation(const char *key)
{
    static const struct {const char *key,*reading;} abbreviations[]={
        {"sr","senyor"},{"sra","senyora"},{"srs","senyors"},{"sres","senyores"},
        {"dr","doctor"},{"dra","doctora"},{"prof","professor"},{"av","avinguda"},
        {"num","n\372mero"},{"pag","p\340gina"},{"pags","p\340gines"},
        {"aprox","aproximadament"},{"etc","etc\350tera"},{"tel","tel\350fon"}
    };
    for(size_t i=0;i<sizeof abbreviations/sizeof *abbreviations;++i)
        if(!strcmp(key,abbreviations[i].key))return abbreviations[i].reading;
    return NULL;
}

static int wh_question(const unsigned char *s)
{
    char w[WORD_LIMIT+1];
    read_key(s,w,WORD_LIMIT);
    if(listed(w,"com on quan qui quin quina quins quines quant quanta quants quantes perque"))return 1;
    if(!strcmp(w,"que"))return 1;
    return !strcmp(w,"per")&&space(s[3])&&lower(*skip_spaces(s+3))=='q';
}

/* An unstressed SPR on its own can still receive a pitch movement.
 * Attach up to three proclitics to the following stressed word. Keep
 * standalone pronunciations if no host follows or the SPR would overflow.
 * Only generated pronunciations are eligible, never user annotations. */
struct proclitics {
    size_t boundary,begin[4],end[4];
    int count;
};

static void sentence(struct ca_output *,const unsigned char *,size_t *,int,int,struct proclitics *);
static void expansion(struct ca_output *b,const char *s,int next)
{
    struct proclitics group={0};
    if(s&&*s)sentence(b,(const unsigned char *)s,NULL,0,next,&group);
}
static void spell(struct ca_output *b,const unsigned char *s,size_t n)
{
    for(size_t i=0;i<n;++i) {
        const char *name=character(s[i]);
        if(name) {
            if(i)put(b," ");
            expansion(b,name,0);
        }
    }
}

static void group_words(struct ca_output *b,struct proclitics *g,size_t old,enum word_result result)
{
    if(b->failed||result==NO_WORD)return;
    if(g->count==3&&result==WEAK_WORD)g->count=0;
    g->begin[g->count]=old;
    g->end[g->count]=b->length;
    if(result==WEAK_WORD){++g->count;return;}
    int last=g->count;
    g->count=0;
    if(!last||b->length-g->begin[0]>96)return;
    size_t dst=g->begin[0]+2;
    for(int k=0;k<=last;++k) {
        size_t start=g->begin[k]+2,len=g->end[k]-start-1;
        char *p=b->text+start;
        /* Before a vowel, i becomes the onset of the next syllable.
         * Unaccented que loses its schwa before a stressed vowel. */
        if(k<last) {
            size_t next=g->begin[k+1]+2;
            int glide=len==3&&!memcmp(p,".0i",3)&&one_of(b->text[next+2],"aeouAEO");
            int que=len==4&&!memcmp(p,".0kA",4)&&b->text[next+1]=='1'&&
                    one_of(b->text[next+2],"aeiouEO");
            if(glide||que) {
                b->text[dst++]='.';
                b->text[dst++]=b->text[next+1];
                b->text[dst++]=glide?'y':'k';
                p=b->text+next+2;
                len=g->end[++k]-next-3;
            }
        }
        memmove(b->text+dst,p,len);
        dst+=len;
    }
    b->text[dst++]=']';
    b->text[dst]=0;
    b->length=dst;
    if(g->begin[0]<g->boundary)g->boundary=dst;
}

static void sentence(struct ca_output *b,const unsigned char *s,size_t *map,int tags,int following,
                     struct proclitics *group)
{
    size_t n=strlen((const char *)s);
    int spelling=0,new_clause=1,fall=0,after_vowel=0;
    char previous[WORD_LIMIT+1]={0};
    for(size_t i=0;i<n&&!b->failed;) {
        /* A nested expansion can start immediately after a complete
         * pronunciation, for instance the minus sign in 123-456. Put the
         * boundary before measuring the next word for stress and marks. */
        if(b->length&&b->text[b->length-1]==']'&&(letter(s[i])||digit(s[i])))
            put(b," ");
        size_t from=i,old=b->length;
        size_t pending=group->count?group->begin[0]:old;
        if(map)group->boundary=old;
        int c=s[i],ordinary=0;
        enum group_part part=after_vowel?AFTER_VOWEL:WHOLE;
        if(!space(c))after_vowel=0;
        struct reloq_inline_tag tag=tags?reloq_inline_tag_read(s+i,n-i,1):(struct reloq_inline_tag){0};
        if(tag.length) {
            /* The parent scanner treats touching annotations as one
             * unknown token. Keep controls and pronunciations separate,
             * even when a client supplies no surrounding whitespace. */
            if(b->length&&!space(b->text[b->length-1]))put(b," ");
            if(tag.kind==RELOQ_TAG_SPELL) {
                spelling=tag.value;
                i+=tag.length;
                /* Unicode admission wraps spelling runs in spaced controls.
                 * Consume the separator, preserving actual spaces inside. */
                if(spelling&&s[i]==' ')++i;
            } else {
                if(tag.kind==RELOQ_TAG_DICTIONARY)b->abbreviations=tag.value;
                /* A prominence marker with no word to modify is literal.
                 * Validate only caller-supplied phonetic groups. Read a
                 * rejected group with the same names and phones as review. */
                int literal=0;
                if(tag.kind==RELOQ_TAG_PROMINENCE) {
                    int next=*skip_spaces(s+i+tag.length);
                    literal=!next||one_of(next,".,;:!?\r\n");
                } else if(tag.kind==RELOQ_TAG_SPR) {
                    literal=spelling||(b->valid_spr&&
                        b->valid_spr(b->spr_context,(const char *)s+i,tag.length)==0);
                }
                if(literal)spell(b,s+i,tag.length);
                else append(b,(const char *)s+i,tag.length);
                i+=tag.length;
                if(s[i]&&!space(s[i])&&!one_of(s[i],".,;:!?"))put(b," ");
            }
        } else if(spelling) {
            if(c!=' '||strncmp((const char *)s+i+1,"`ts0",4)) {
                spell(b,s+i,1);
                put(b," ");
            }
            ++i;
        } else if(map&&(digit(c)||(one_of(lower(c),"ld")&&apostrophe(s[i+1])&&digit(s[i+2])))) {
            struct ca_output num={0};
            if(!digit(c)) {
                append(&num,(const char *)s+i,2);
                i+=2;
            }
            i+=number_text(&num,s+i);
            if(num.failed)b->failed=1;
            else if(num.text) {
                sentence(b,(const unsigned char *)num.text,NULL,0,initial(s+i),group);
                ordinary=1;
            }
            free(num.text);
            new_clause=0;
            previous[0]=0;
        } else if(letter(c)) {
            int prefix=0,suffix=0;
            if(one_of(lower(c),"ldmtns")&&apostrophe(s[i+1])&&letter(s[i+2])) {
                prefix=lower(c);i+=2;
            }
            size_t begin=i;
            int has_vowel=0,all_caps=1;
            while(i<n&&i-begin<WORD_LIMIT&&(letter(s[i])||
                 (i>begin&&s[i]==183&&lower(s[i-1])=='l'&&lower(s[i+1])=='l'))) {
                has_vowel|=vowel(base_letter(s[i]));
                if(lower(s[i])==s[i])all_caps=0;
                ++i;
            }
            int len=(int)(i-begin);
            if(apostrophe(s[i])&&one_of(lower(s[i+1]),"lsmtn")&&!letter(s[i+2])) {
                suffix=lower(s[i+1]);i+=2;
            }
            char key[WORD_LIMIT+1];
            read_key(s+begin,key,WORD_LIMIT);
            int next=s[i]?initial(s+i):following;
            int isolated=!from&&!next&&!*skip_spaces(s+i);
            int weak=from&&s[from-1]=='-'&&listed(key,"me te se nos vos los ne ho hi li les la lo");
            const char *entry=map?reloq61_ca_entry(s+from,i-from):NULL;
            /* Attach o to the following alternative. Only a choice
             * inside the clause changes the question's final contour. */
            int choice=!entry&&i==from+1&&lower(c)=='o'&&space(s[i])&&next;
            if(new_clause){fall=wh_question(s+from);new_clause=0;}
            else if(choice)fall=1;
            if(choice)weak=1;
            const char *abbr=map&&b->abbreviations&&!prefix&&!suffix&&s[i]=='.'&&
                (!s[i+1]||space(s[i+1])||digit(s[i+1]))?abbreviation(key):NULL;
            size_t joined=0;
            if(entry) {
                /* Do not look up the replacement again. Keep explicit
                 * dictionary SPR under the native annotation validator. */
                if(strchr(entry,'`'))append(b,(const char *)s+from,i-from);
                else expansion(b,entry,next);
            }
            else if(abbr) {
                sentence(b,(const unsigned char *)abbr,NULL,0,initial(s+i+1),group);
                ordinary=1;
                if(s[i+1]&&*skip_spaces(s+i+1))++i;
            }
            else if(!prefix&&!suffix&&(s[i]=='-'||space(s[i]))&&
                    (joined=compound(b,s+begin,len,key,following,map!=NULL))) {
                i+=joined;
                group_words(b,group,old,STRONG_WORD);
            }
            else if(map&&(!has_vowel||(all_caps&&listed(key,"nvda usb pdf html gps dni tv pc cpu sms tts"))||
                     (isolated&&len==1&&lower(c)==231)))spell(b,s+begin,len);

            else if(!strcmp(key,"ho")&&!prefix&&!suffix)put(b,"`[.0u]");
            else if(!strcmp(key,"hi")&&!suffix&&(!prefix||prefix=='n')) {
                const unsigned char *ha=skip_spaces(s+i);
                /* Central hi ha forms a single syllable. Respect punctuation,
                 * explicit controls, dictionaries and longer verbs. */
                int linked=space(s[i])&&lower(ha[0])=='h'&&lower(ha[1])=='a'&&
                    !letter(ha[2])&&!apostrophe(ha[2])&&(!map||!reloq61_ca_entry(ha,2));
                if(linked) {
                    put(b,prefix?"`[.1nya]":"`[.1ya]");
                    i=(size_t)(ha-s)+2;
                } else put(b,prefix?"`[.0ni]":"`[.0i]");
            }
            else {
                int enclitic=0;
                if(s[i]=='-') {
                    char pronoun[WORD_LIMIT+1];
                    read_key(s+i+1,pronoun,WORD_LIMIT);
                    if(listed(pronoun,"hi ho"))enclitic=2;
                    else if(listed(pronoun,"me te se nos vos los ne li les la lo"))enclitic=1;
                    /* Keep the tap and the following unstressed vowel in
                     * the same group: anar-hi, fer-ho. The pronoun may
                     * have its own dictionary reading or apostrophe. */
                    if(enclitic==2&&!suffix&&ends(key,"r")&&one_of(lower(s[i+2]),"io")&&
                       !apostrophe(s[i+3])&&(!map||!reloq61_ca_entry(s+i+1,2))) {
                        suffix=pronoun[1]=='i'?'i':'u';
                        i+=3;
                    }
                }
                /* Modern spelling uses dona/dones for both the noun and
                 * verb. Clitics and a subject help recover the closed o. */
                int verb=enclitic||prefix||suffix||listed(previous,"ell ella tu em et es ens li els ho no qui que");
                if(!verb&&listed(key,"dona dones")&&!listed(previous,"la les una unes aquesta aquestes")) {
                    char after[WORD_LIMIT+1];
                    read_key(skip_spaces(s+i),after,WORD_LIMIT);
                    verb=listed(after,"el els la les un una uns unes per a al als");
                }
                const unsigned char *link=skip_spaces(s+i);
                /* In ja està the accent falls on the verb. */
                int weak_ja=0;
                if(!prefix&&!suffix&&!strcmp(key,"ja")&&space(s[i])&&lower(*link)=='e') {
                    char host[WORD_LIMIT+1];
                    int n=read_key(link,host,WORD_LIMIT);
                    weak_ja=listed(host,"estic estas esta estem esteu estan")&&
                            !apostrophe(link[n])&&(!map||!reloq61_ca_entry(link,n));
                }
                int link_len=lower(*link)=='i'?1:
                    lower(*link)=='h'&&lower(link[1])=='o'?2:0;
                if(!suffix&&space(s[i])&&link_len&&space(link[link_len])&&
                   (!map||!reloq61_ca_entry(link,link_len))) {
                    const unsigned char *after=skip_spaces(link+link_len);
                    if((letter(*after)||digit(*after))&&!vowel(initial(after)))
                        suffix=link_len==1?'y':'w';
                }
                /* Retain the initial schwa of estem after the stressed
                 * i in aquí, without introducing a pause. */
                if(part==AFTER_VOWEL&&!strcmp(previous,"aqui")&&!strcmp(key,"estem"))
                    part=WHOLE;
                enum word_result result=word(b,s+begin,len,prefix,suffix,next,weak||weak_ja,isolated,enclitic,verb,part);
                if(result==LINKED_GLIDE)i=(size_t)(link-s)+link_len;
                /* Both ja està and sense amics can share a schwa
                 * across the word boundary even after losing stress. */
                after_vowel=space(s[i])&&(result==OPEN_WORD||
                    (result==WEAK_WORD&&listed(key,"ja sense")));
                group_words(b,group,old,result);
                ordinary=result!=NO_WORD;
            }
            strcpy(previous,key);
        } else {
            ++i;
            if(c=='?'&&fall)put(b,".");
            else if(c=='-'&&digit(s[i]))expansion(b,"menys ",0);
            else if(c=='-'||apostrophe(c)||c==160)put(b," ");
            else if(space(c)||one_of(c,".,;:!?\r\n"))append(b,(const char *)s+from,1);
            /* Separate paired punctuation from generated pronunciations.
             * Otherwise the downstream scanner can spell the entire
             * preceding phonetic annotation as part of the same token. */
            else if(one_of(c,"\"()\202\204\205\213\223\224\226\227\233\253\273")||
                    ((c==0xa1||c==0xbf)&&*skip_spaces(s+i))) {
                put(b," ");append(b,(const char *)s+from,1);put(b," ");
            } else {
                put(b," ");expansion(b,character(c),0);put(b," ");
            }
            if(!space(c))previous[0]=0;
            if(one_of(c,".!?;:\n")){new_clause=1;fall=0;}
        }
        if(!ordinary&&!space(c))group->count=0;
        /* Never insert an ECI control or mark in the middle of an SPR. */
        if(map) {
            /* A number or abbreviation may have supplied the host. */
            if(group->boundary!=old)
                for(size_t k=from;k&&map[k-1]>pending;--k)map[k-1]=group->boundary;
            map[from]=group->boundary;
            for(size_t k=from+1;k<=i;++k)map[k]=b->length;
        }
    }
}

int reloq61_ca_text(const char *text,int tags,int abbreviations,
                    reloq61_ca_spr_check valid_spr,void *context,char **out,size_t **map)
{
    size_t n=strlen(text);
    if(n>=SIZE_MAX/sizeof(size_t))return -1;
    size_t *positions=calloc(n+1,sizeof *positions);
    struct ca_output b={.abbreviations=abbreviations,.valid_spr=valid_spr,.spr_context=context};
    if(!positions)return -1;
    struct proclitics group={0};
    sentence(&b,(const unsigned char *)text,positions,tags,0,&group);
    if(!b.text)b.text=calloc(1,1);
    if(b.failed||!b.text){free(b.text);free(positions);return -1;}
    *out=b.text;*map=positions;
    return 0;
}
