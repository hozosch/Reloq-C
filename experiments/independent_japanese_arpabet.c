/* Independent research-only English-to-Japanese mora candidates.
 * General vowel insertion is described by the Phonetic Society of Japan:
 * https://www.jstage.jst.go.jp/article/onseikenkyu/19/1/19_KJ00010049463/_pdf
 * Stress alignment follows our source-based canonical-family experiment.
 * No reference synthesizer or legacy Japanese rule table is read. */
#include "independent_japanese_latin.h"
#include <stdint.h>
#include <string.h>

#define MAX_TOKENS 80u
#define MAX_MORAE 240u
#define MAX_PHONEME 11u

typedef struct { const char *name; char base, tail; const char *compatible; } Vowel;
static const Vowel vowels[] = {
    {"AA",'a',0,"ao"}, {"AE",'a',0,"a"}, {"AH",'a',0,"auo"}, {"AO",'o','L',"o"},
    {"AW",'a','u',"au"}, {"AY",'a','i',"ai"}, {"EH",'e',0,"e"}, {"ER",'a','L',"aue"},
    {"EY",'e','i',"ei"}, {"IH",'i',0,"i"}, {"IY",'i','L',"i"}, {"OW",'o','L',"o"},
    {"OY",'o','i',"oi"}, {"UH",'u',0,"u"}, {"UW",'u','L',"u"}
};
typedef struct { const char *name, *row[5], *alone; } Consonant;
/* Row order is a, i, u, e, o. A space separates two moras. */
static const Consonant consonants[] = {
    {"B", {"ba","bi","bu","be","bo"},"bu"},
    {"P", {"pa","pi","pu","pe","po"},"pu"},
    {"D", {"da",NULL,NULL,"de","do"},"do"},
    {"T", {"ta",NULL,NULL,"te","to"},"to"},
    {"K", {"ka","ki","ku","ke","ko"},"ku"},
    {"G", {"ga","gi","gu","ge","go"},"gu"},
    {"S", {"sa","Si","su","se","so"},"su"},
    {"Z", {"za",NULL,"zu","ze","zo"},"zu"},
    {"HH",{"ha","hi","fu","he","ho"},NULL},
    {"M", {"ma","mi","mu","me","mo"},"mu"},
    {"N", {"na","ni","nu","ne","no"},NULL},
    {"L", {"ra","ri","ru","re","ro"},"ru"},
    {"R", {"ra","ri","ru","re","ro"},"ru"},
    {"V", {"ba","bi","bu","be","bo"},"bu"},
    {"W", {"wa","u i","u","u e","u o"},"u"},
    {"Y", {"ya","i","yu","i e","yo"},"i"},
    {"F", {NULL,NULL,"fu",NULL,NULL},"fu"},
    {"NG",{NULL,NULL,NULL,NULL,NULL},NULL}
};

typedef struct { int vowel, consonant, stress; } Token;
typedef struct { char phone[MAX_PHONEME + 1]; } Mora;

static int whitespace(unsigned char c)
{ return c==' ' || c=='\t' || c=='\n' || c=='\r' || c=='\v' || c=='\f'; }
static int column(char vowel)
{
    static const char order[] = "aiueo";
    const char *p = strchr(order, vowel);
    return p ? (int)(p - order) : -1;
}
static char lower(char c) { return c >= 'A' && c <= 'Z' ? (char)(c + ('a' - 'A')) : c; }
static int name_match(const char *begin, size_t length, const char *name)
{ return strlen(name) == length && !memcmp(begin, name, length); }

static int parse(const char *input, size_t length, Token *out, size_t *count)
{
    size_t pos = 0, n = 0;
    if (!input || !length || length > 1024) return 0;
    while (pos < length) {
        size_t first, chars;
        int v = -1, c = -1, stress = -1;
        while (pos < length && whitespace((unsigned char)input[pos])) ++pos;
        if (pos == length) break;
        first = pos;
        while (pos < length && input[pos] >= 'A' && input[pos] <= 'Z') ++pos;
        chars = pos - first;
        if (!chars || chars > 3) return 0;
        if (pos < length && input[pos] >= '0' && input[pos] <= '2') stress = input[pos++] - '0';
        if (pos < length && !whitespace((unsigned char)input[pos])) return 0;
        for (size_t j=0; j<sizeof vowels/sizeof *vowels; ++j)
            if (name_match(input + first, chars, vowels[j].name)) { v = (int)j; break; }
        for (size_t j=0; j<sizeof consonants/sizeof *consonants; ++j)
            if (name_match(input + first, chars, consonants[j].name)) { c = (int)j; break; }
        if ((v >= 0 && stress < 0) || (v < 0 && (c < 0 || stress >= 0)) || n >= MAX_TOKENS) return 0;
        out[n++] = (Token){v,c,stress};
    }
    *count = n;
    return n != 0;
}

static int append(Mora *out, size_t *count, const char *groups)
{
    const char *p = groups;
    if (!p) return 0;
    while (*p) {
        const char *end = strchr(p,' ');
        size_t n = end ? (size_t)(end-p) : strlen(p);
        if (!n || n > MAX_PHONEME || *count >= MAX_MORAE) return 0;
        memcpy(out[*count].phone,p,n); out[*count].phone[n]=0; ++*count;
        if (!end) break;
        p = end + 1;
    }
    return 1;
}

static int add_vowel(Mora *out, size_t *count, const char *base, char tail)
{
    size_t length;
    char *last;
    if (!append(out,count,base)) return 0;
    if (!tail) return 1;
    if (tail == 'L') {
        last = out[*count-1].phone;
        length = strlen(last);
        if (!length || !strchr("aeiou",last[length-1])) return 0;
        last[length-1] = (char)(last[length-1] - ('a' - 'A'));
        return 1;
    }
    if (tail == 'i') return append(out,count,"i");
    if (tail == 'u') return append(out,count,"u");
    return 0;
}

static int add_nasal(Mora *out, size_t count)
{
    char *phone; size_t length;
    if (!count) return 0;
    phone = out[count-1].phone; length = strlen(phone);
    if (!length || length >= MAX_PHONEME || !strchr("aeiou",lower(phone[length-1]))) return 0;
    phone[length++]='N'; phone[length]=0; return 1;
}

static char mora_vowel(const Mora *mora)
{
    size_t length = strlen(mora->phone);
    while (length) {
        char c = lower(mora->phone[--length]);
        if (strchr("aeiou",c)) return c;
    }
    return 0;
}

static int stress_position(const Token *tokens, size_t ntokens, const Mora *mora,
                           size_t nmora, size_t *position)
{
    const Vowel *nuclei[MAX_TOKENS];
    uint16_t dp[MAX_TOKENS+1][MAX_MORAE+1];
    size_t n = 0, primary = SIZE_MAX, primary_count = 0;
    for (size_t i=0; i<ntokens; ++i) if (tokens[i].vowel >= 0) {
        nuclei[n] = &vowels[tokens[i].vowel];
        if (tokens[i].stress == 1) { primary = n; ++primary_count; }
        ++n;
    }
    if (!n || !nmora || primary_count != 1) return 0;
    for (size_t i=n+1; i-- > 0;) {
        for (size_t j=nmora+1; j-- > 0;) {
            if (i==n) dp[i][j]=(uint16_t)((nmora-j)*2);
            else if (j==nmora) dp[i][j]=(uint16_t)((n-i)*3);
            else {
                char vowel = mora_vowel(&mora[j]);
                unsigned match = dp[i+1][j+1] + (vowel && strchr(nuclei[i]->compatible,vowel) ? 0u : 4u);
                unsigned gap = dp[i][j+1] + 2u, drop = dp[i+1][j] + 3u;
                dp[i][j]=(uint16_t)(match <= gap && match <= drop ? match : gap <= drop ? gap : drop);
            }
        }
    }
    for (size_t i=0,j=0; i<n;) {
        if (j==nmora) return 0;
        char vowel = mora_vowel(&mora[j]);
        unsigned match = dp[i+1][j+1] + (vowel && strchr(nuclei[i]->compatible,vowel) ? 0u : 4u);
        unsigned gap = dp[i][j+1] + 2u, drop = dp[i+1][j] + 3u;
        if (match <= gap && match <= drop) {
            if (i==primary) { *position=j; return 1; }
            ++i; ++j;
        } else if (gap <= drop) ++j;
        else { if (i==primary) return 0; ++i; }
    }
    return 0;
}

int rjp_latin_arpabet_candidate(const char *pronunciation, size_t length,
                                char *output, size_t capacity, size_t *written)
{
    Token tokens[MAX_TOKENS]; Mora mora[MAX_MORAE];
    size_t ntokens = 0, nmora = 0, stress = 0, needed = 3, pos = 0;
    static const char *const bare[] = {"a","i","u","e","o"};
    if (!written) return 0;
    *written=0;
    if (!output || !parse(pronunciation,length,tokens,&ntokens)) return 0;
    for (size_t i=0; i<ntokens;) {
        Token current=tokens[i];
        if (current.vowel >= 0) {
            const Vowel *v=&vowels[current.vowel]; int col=column(v->base);
            if (col < 0 || !add_vowel(mora,&nmora,bare[col],v->tail)) return 0;
            ++i; continue;
        }
        const Consonant *c=&consonants[current.consonant];
        if (i+1<ntokens && tokens[i+1].vowel>=0) {
            const Vowel *v=&vowels[tokens[i+1].vowel]; int col=column(v->base);
            if (col < 0 || !add_vowel(mora,&nmora,c->row[col],v->tail)) return 0;
            i+=2;
        } else if (name_match(c->name,strlen(c->name),"N") ||
                   name_match(c->name,strlen(c->name),"NG")) {
            if (!add_nasal(mora,nmora)) return 0;
            ++i;
        } else {
            if (!append(mora,&nmora,c->alone)) return 0;
            ++i;
        }
    }
    if (!stress_position(tokens,ntokens,mora,nmora,&stress)) return 0;
    for (size_t i=0; i<nmora; ++i) needed += 2 + strlen(mora[i].phone);
    *written=needed;
    if (capacity <= needed) return -1;
    output[pos++]='`'; output[pos++]='[';
    for (size_t i=0; i<nmora; ++i) {
        size_t n=strlen(mora[i].phone);
        output[pos++]='.'; output[pos++]=i==stress ? '1' : '0';
        memcpy(output+pos,mora[i].phone,n); pos+=n;
    }
    output[pos++]=']'; output[pos]=0;
    return 1;
}
