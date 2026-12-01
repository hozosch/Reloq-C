/* Read-only input projection for English consonant spelling runs. No caller
 * registers, fence configuration, records or backtracking state are changed. */
#include "delta.h"
#include "reloq61_english_word_edges.h"
#include "reloq_english_word_edges.h"
#include "reloq61_spr_output.h"
#include <string.h>

static const unsigned char alphabet[]={
#include "reloq61_english_alphabet.inc"
};

static unsigned char ascii_lower(unsigned char c)
{return c>='A'&&c<='Z'?(unsigned char)(c+('a'-'A')):c;}

int32_t reloq61_english_previous_syllable(void *state,int32_t output)
{
    if(!state || !output)return 0;
    const delta_loc *p=EVV_AT(const delta_loc *,output);
    return p && p->kind==DK_SYNC?p->value:0;
}

/* A phonetic tag's .0/.1/.2 marks are explicit syllable starts, not merely
 * stress hints. The stock English onset rule recalculates them and can move
 * an s across the mark. Source and phone projections share graph positions,
 * so locate each supplied mark on the actual phone and use that boundary for
 * both pronunciation output and acoustic planning. Preserve adjacent vowel
 * phones within an explicit syllable, but let the native onset rule split
 * an unmarked vowel after a consonant. Joining that vowel to the previous
 * nucleus can clip existing dictionary pronunciations. */
void reloq61_english_explicit_syllable(void *state,int32_t vowel_arg,
    int32_t output,int32_t previous)
{
    delta_state *d=state;
    if(!d || !d->vars || !vowel_arg || !output || deltaErrorThrown(d))return;
    const delta_loc *vowel=EVV_AT(const delta_loc *,vowel_arg);
    delta_loc *result=EVV_AT(delta_loc *,output);
    if(!vowel || !result || vowel->kind!=DK_SYNC || result->kind!=DK_SYNC ||
       !vowel->value || !result->value)return;
    int32_t begin=vgetsc(d,1,1,vowel->value,4);
    int32_t word=begin?vgetsc(d,0,0,begin,4):0;
    if(!word || (*EVV_AT(int32_t *,word)&2))return;
    int32_t left=*EVV_AT(int32_t *,word)&~3;
    int32_t right=*EVV_AT(int32_t *,word+4)&~3;
    void *a=vmover(d,EVV_AT(void *,left),1);
    void *b=vmover(d,EVV_AT(void *,right),1);
    if(!a || !b)return;
    int32_t at=EVV_REF(a),end=EVV_REF(b);
    struct source_char {int32_t at;uint16_t group;unsigned char ch;};
    struct source_char source[2048];size_t n=0;
    while(at!=end && n<sizeof source/sizeof source[0]) {
        int32_t node=vgetsc(d,0,0,at,1);
        if(!node || (*EVV_AT(int32_t *,node)&2))return;
        void *fields=TFLDS(EVV_AT(void *,node));
        unsigned id=*(unsigned char *)delta_record_field(&vstmtbl[1],0,fields);
        if(id>=sizeof alphabet)return;
        source[n++]=(struct source_char){at,0,alphabet[id]};
        int32_t edge=*EVV_AT(int32_t *,node+4)&~3;
        if(!edge || edge==at)return;
        void *next=vmover(d,EVV_AT(void *,edge),1);
        if(!next)return;
        at=EVV_REF(next);
    }
    if(at!=end)return;
    unsigned groups=0;
    for(size_t i=0;i+1<n;++i) {
        if(source[i].ch!='`' || source[i+1].ch!='[')continue;
        size_t j=i+2;int marked=0;
        while(j<n && source[j].ch!=']') {
            if(source[j].ch=='.' && j+1<n &&
               source[j+1].ch>='0' && source[j+1].ch<='9')marked=1;
            ++j;
        }
        if(j==n)return;
        if(marked) {
            ++groups;
            for(size_t k=i;k<=j;++k)source[k].group=(uint16_t)groups;
        }
        i=j;
    }
    if(!groups)return;

    void *first=vmover(d,EVV_AT(void *,begin),2);
    if(!first)return;
    at=EVV_REF(first);int32_t candidate=0;unsigned candidate_group=0,previous_group=0;
    int consonant_since_vowel=0;
    size_t index=0;
    for(unsigned guard=0;at && guard<2048;++guard) {
        struct reloq61_spr_phone phone;
        if(!reloq61_spr_phone_at(d,at,&phone))return;
        int32_t point=*EVV_AT(int32_t *,phone.node)&~3;
        void *source_point=vmover(d,EVV_AT(void *,point),1);
        if(!source_point)return;
        int32_t source_ref=EVV_REF(source_point);
        size_t found=index;
        while(found<n && source[found].at!=source_ref)++found;
        /* A dictionary root can be preceded by generated phones that project
         * to intermediate graph nodes rather than a source character. */
        unsigned group=0;
        if(found<n) {index=found;group=source[index].group;}
        if(group && source[index].ch=='.' && index+1<n &&
           source[index+1].group==group && source[index+1].ch>='0' &&
           source[index+1].ch<='9') {
            candidate=point;candidate_group=group;
        }
        if(point==vowel->value) {
            if(group && candidate && candidate_group==group)
                result->value=candidate;
            else if(group && previous_group==group && previous && !consonant_since_vowel)
                result->value=previous;
            return;
        }
        if(reloq61_spr_feature(d,&phone,1)==1) {
            candidate=0;candidate_group=0;previous_group=group;consonant_since_vowel=0;
        } else if(previous_group) {
            consonant_since_vowel=1;
        }
        if(phone.after==at)return;
        at=phone.after;
    }
}

/* Require an ordinary spelling containing productive trans- followed by
 * the stop actually being considered. In particular, a phonetic dictionary
 * replacement is not ordinary spelling and keeps its explicit pronunciation. */
static int trans_stop_spelling(delta_state *d,int32_t word_begin,unsigned stop)
{
    int32_t word=vgetsc(d,0,0,word_begin,4);
    if(!word || (*EVV_AT(int32_t *,word)&2))return 0;
    int32_t left=*EVV_AT(int32_t *,word)&~3;
    int32_t right=*EVV_AT(int32_t *,word+4)&~3;
    void *start=vmover(d,EVV_AT(void *,left),1);
    void *finish=vmover(d,EVV_AT(void *,right),1);
    if(!start || !finish)return 0;
    int32_t at=EVV_REF(start),end=EVV_REF(finish);
    unsigned char spelling[256];size_t length=0;
    while(at!=end && length<sizeof spelling) {
        int32_t node=vgetsc(d,0,0,at,1);
        if(!node || (*EVV_AT(int32_t *,node)&2))return 0;
        void *fields=TFLDS(EVV_AT(void *,node));
        unsigned id=*(unsigned char *)delta_record_field(&vstmtbl[1],0,fields);
        if(id>=sizeof alphabet)return 0;
        unsigned char letter=ascii_lower(alphabet[id]);
        if(letter<'a' || letter>'z')return 0;
        spelling[length++]=letter;
        int32_t edge=*EVV_AT(int32_t *,node+4)&~3;
        if(!edge || edge==at)return 0;
        void *next=vmover(d,EVV_AT(void *,edge),1);
        if(!next)return 0;
        at=EVV_REF(next);
    }
    if(at!=end)return 0;
    for(size_t i=0;i+5<length;++i) {
        if(memcmp(spelling+i,"trans",5))continue;
        unsigned char next=spelling[i+5];
        if((stop==7 && (next=='c'||next=='k')) ||
           (stop==2 && next=='p') || (stop==4 && next=='t'))return 1;
    }
    return 0;
}

/* The native onset rule returns the left edge of the next syllable. If that
 * edge puts the s of trans- before a following p/t/k, move it past that s.
 * The normal syllable, duration and acoustic rules then do the rest. Checking
 * both source spelling and the immediately preceding phones avoids moving
 * a later s+t in e.g. transvestite or an explicit phonetic pronunciation. */
void reloq61_english_trans_syllable(void *state,int32_t output)
{
    delta_state *d=state;
    if(!d || !d->vars || !output || deltaErrorThrown(d))return;
    delta_loc *position=EVV_AT(delta_loc *,output);
    if(!position || position->kind!=DK_SYNC || !position->value)return;
    struct reloq61_spr_phone current,next;
    if(!reloq61_spr_phone_at(d,position->value,&current) ||
       reloq61_spr_feature(d,&current,0)!=14 ||
       !reloq61_spr_phone_at(d,current.after,&next))return;
    unsigned stop=reloq61_spr_feature(d,&next,0);
    if(stop!=2 && stop!=4 && stop!=7)return;
    int32_t word_begin=vgetsc(d,1,1,position->value,4);
    if(!word_begin || !trans_stop_spelling(d,word_begin,stop))return;
    void *first=vmover(d,EVV_AT(void *,word_begin),2);
    if(!first)return;
    int32_t at=EVV_REF(first);unsigned ids[5]={0},types[5]={0};size_t count=0;
    for(unsigned guard=0;at && guard<256;++guard) {
        struct reloq61_spr_phone phone;
        if(!reloq61_spr_phone_at(d,at,&phone))return;
        size_t slot=count++%5;
        ids[slot]=reloq61_spr_feature(d,&phone,0);
        types[slot]=reloq61_spr_feature(d,&phone,1);
        if(phone.node==current.node) {
            if(count>=5 && ids[(count-5)%5]==4 && ids[(count-4)%5]==23 &&
               types[(count-3)%5]==1 && ids[(count-2)%5]==21 &&
               ids[(count-1)%5]==14)position->value=current.after;
            return;
        }
        if(phone.after==at)return;
        at=phone.after;
    }
}

/* A clock's first numeric token ends before its colon. Read the original
 * character projection beyond that token, without moving its scan or fence.
 * The returned edge lets the clock converter advance only past the fields
 * it actually converted. The existing number rules then analyze seconds. */
int32_t reloq61_english_time_seconds_begin(void *state,int32_t begin)
{
    delta_state *d=state;
    if(!d||!begin||!d->vars||deltaErrorThrown(d))return 0;
    const delta_loc *p=EVV_AT(const delta_loc *,begin);
    if(p->kind!=DK_SYNC||!p->value)return 0;
    int32_t at=EVV_REF(vmover(d,EVV_AT(void *,p->value),1));
    unsigned char text[32];int32_t points[32];size_t n=0;
    while(at&&n<sizeof text) {
        int32_t token=vgetsc(d,0,0,at,1);
        if(!token||(*EVV_AT(int32_t *,token)&2))break;
        unsigned id=*(unsigned char *)delta_record_field(&vstmtbl[1],0,TFLDS(EVV_AT(void *,token)));
        if(id>=sizeof alphabet)break;
        unsigned char c=alphabet[id];
        if((c<'0'||c>'9')&&c!=':')break;
        points[n]=at;text[n++]=c;
        int32_t next=EVV_AT(int32_t *,token)[1]&~3;
        if(!next||next==at)break;
        at=EVV_REF(vmover(d,EVV_AT(void *,next),1));
    }
    size_t i=0;
    while(i<n&&text[i]>='0'&&text[i]<='9')++i;
    if(!i||i+6>n||text[i++]!=':')return 0;
    for(unsigned field=0;field<2;++field) {
        if(i+1>=n||text[i]<'0'||text[i]>'5'||text[i+1]<'0'||text[i+1]>'9')return 0;
        i+=2;
        if(!field&&(i>=n||text[i++]!=':'))return 0;
    }
    return i==n?points[i-2]:0;
}

static int read_run(delta_state *d,int32_t argument,unsigned back,unsigned boundary,
    unsigned char spelling[5],size_t *length)
{
    *length=0;
    if(!d || !d->vars || deltaErrorThrown(d) || !argument)return 0;
    const delta_loc *p=EVV_AT(const delta_loc *,argument);
    if(p->kind!=DK_SYNC || !p->value)return 0;
    delta_vars *v=EVV_AT(delta_vars *,d->vars);
    int32_t at=p->value;
    if(!(*EVV_AT(int32_t *,at+(v->fence_base+1)*4)&1))return 0;
    /* The spelling category ends the run. Word classification has no
     * additional fence; syllabification respects its enclosing stem. */
    int held=1;
    for(size_t steps=0;steps<200000 && at && *length<5;++steps) {
        if(!held && boundary && (*EVV_AT(int32_t *,at+(v->fence_base+boundary)*4)&3))break;
        int32_t token=vgetsc(d,back,0,at,1);
        if(!token)break;
        held=0;
        if(*EVV_AT(int32_t *,token)&2){at=token;continue;}
        void *fields=TFLDS(EVV_AT(void *,token));
        if(*(unsigned char *)delta_record_field(&vstmtbl[1], 4, fields)!=2)break;
        unsigned name=*(unsigned char *)delta_record_field(&vstmtbl[1], 0, fields);
        if(name>=sizeof alphabet)return 0;
        spelling[(*length)++]=alphabet[name];
        at=*EVV_AT(int32_t *,token+(back?0:4))&~3;
    }
    if(back)for(size_t i=0;i<*length/2;++i) {
        unsigned char c=spelling[i];
        spelling[i]=spelling[*length-1-i];spelling[*length-1-i]=c;
    }
    return 1;
}

int32_t reloq61_english_onset(void *state,int32_t argument)
{
    unsigned char s[5];size_t n;
    return read_run(state,argument,0,0,s,&n) && reloq_english_onset(s,n)?0:94;
}
int32_t reloq61_english_coda(void *state,int32_t argument)
{
    unsigned char s[5];size_t n;
    return read_run(state,argument,1,0,s,&n) && reloq_english_coda(s,n)?0:94;
}
int32_t reloq61_english_syllable_onset(void *state,int32_t argument)
{
    unsigned char s[5];size_t n;
    return read_run(state,argument,0,3,s,&n) && reloq_english_syllable_onset(s,n)?0:94;
}
