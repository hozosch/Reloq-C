/* German compound recognition and constituent analysis. The input spelling
 * stays on its own stream throughout the word. */
#include "delta.h"
#include "delta_rules_dede61.h"
#include "reloq61_rule_calls_dede61.h"
#include "reloq61_german_compound_bounds.h"
#include "reloq61_german_compounds.h"
#include "reloq_lexicon.h"
#include <string.h>

static unsigned char german_compound_lower(unsigned char c)
{
    return ((c>='A'&&c<='Z')||(c>=0xc0&&c<=0xde&&c!=0xd7))?
        (unsigned char)(c+32):c;
}

/* A complete computer term and a complete noun are evidence for a boundary.
 * Do not substitute substrings or infer one from capitalization alone. The
 * words stay in the native compound planner for stress and final devoicing.
 * Keys in this pass have already been converted to the German byte alphabet. */
static int german_compound_member(const char *key,const char *const *list,size_t n)
{
    size_t lo=0;
    while(lo<n) {
        size_t mid=lo+(n-lo)/2;
        int order=strcmp(key,list[mid]);
        if(!order)return 1;
        if(order<0)n=mid;else lo=mid+1;
    }
    return 0;
}

enum { COMPUTER_TERM_LIMIT=13 };
const struct reloq_lexicon_override *reloq61_german_computer_noun(
    const unsigned char *word,size_t length)
{
    if(length>COMPUTER_TERM_LIMIT)return NULL;
    const struct reloq_lexicon_override *term=reloq61_german_computer_part(word,length);
    if(term&&length==5&&(!memcmp(term->key,"chatt",5)||!memcmp(term->key,"spamm",5)))return NULL;
    return term;
}

int reloq61_german_computer_head(const unsigned char *word,size_t length)
{
    static const char *const heads[]={
#include "reloq_german_computer_heads.inc"
    };
    char key[RELOQ61_COMPOUND_CAPACITY];
    if(!length||length>=sizeof key)return 0;
    for(size_t i=0;i<length;++i)key[i]=(char)german_compound_lower(word[i]);
    key[length]=0;
    return german_compound_member(key,heads,sizeof heads/sizeof *heads);
}

size_t reloq61_german_computer_boundary(const unsigned char *word,size_t length)
{
    static const char *const modifiers[]={
#include "reloq_german_computer_modifiers.inc"
    };
    char key[RELOQ61_COMPOUND_CAPACITY];
    if(length<6||length>=sizeof key)return 0;
    for(size_t i=0;i<length;++i) {
        unsigned char c=word[i];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||
             (c>=192&&c!=215&&c!=247)))return 0;
        key[i]=(char)german_compound_lower(word[i]);
    }
    key[length]=0;
    /* Prefer a noun boundary over an inflection, e.g. Update + Suche.
     * Stems such as chatt and spamm only belong to the inflection path. */
    for(size_t i=3;i+3<=length&&i<=COMPUTER_TERM_LIMIT;++i) {
        if(!reloq61_german_computer_noun(word,i))continue;
        if(reloq61_german_computer_head(word+i,length-i)||
           reloq61_german_computer_noun(word+i,length-i))return i;
    }
    for(size_t i=length-3;i>=3&&length-i<=COMPUTER_TERM_LIMIT;--i) {
        if(!reloq61_german_computer_noun(word+i,length-i))continue;
        key[i]=0;
        if(german_compound_member(key,modifiers,sizeof modifiers/sizeof *modifiers))return i;
    }
    return 0;
}

/* Each part keeps the same word and syllable context. The three sync
 * locations are registered with the grammar because dictionary lookups
 * can replace a stem while its neighbour is still waiting for analysis. */
enum {
    DE_SOURCE=0, DE_INPUT=1, DE_MORPHEME=3, DE_WORD=4, DE_SYLLABLE=7,
    PART_START=584, PART_END=592, DICTIONARY_USED=2458,
    PART_COUNT=4018, NO_PREFIX=4022, NO_ENDING=4026, SIMPLE_ROOT=4030
};
enum order { DE_INITIAL, DE_FINAL, DE_COMPLETE };
struct split_frame {
    delta_rule_block scope;
    delta_loc start, middle, end;
    int status;
};

static void set_flag(unsigned char *fields,unsigned key,int16_t value)
{memcpy(fields+key,&value,sizeof value);}

static void analyze_part(delta_state *d,int32_t machine,int32_t left,int32_t right)
{
    unsigned char *fields=(unsigned char *)d+DG_BASE;
    memcpy(fields+PART_START,&left,sizeof left);
    memcpy(fields+PART_END,&right,sizeof right);
    reloq_call_dede61_break_into_ger_morphs(d,machine);
}

static void analyze_pair(delta_state *d,int32_t machine,struct split_frame *f,enum order order)
{
    unsigned char *fields=(unsigned char *)d+DG_BASE;
    uint16_t count;
    memcpy(&count,fields+PART_COUNT,sizeof count);
    ++count;
    memcpy(fields+PART_COUNT,&count,sizeof count);
    static const uint8_t levels[]={DE_MORPHEME,DE_SYLLABLE};
    delta_token boundary={.value=f->middle.value};
    proj_def_mult(d,2,levels,&boundary);

    /* Analyze a complete head before a dictionary replacement can
     * consume the original spelling of its modifier. Both constituents
     * still own their inflections. In the two ordinary grammar paths a
     * prefix or an ending has already been processed by the caller. */
    int reverse=order!=DE_INITIAL;
    if(order==DE_COMPLETE) {
        set_flag(fields,NO_PREFIX,0);
        set_flag(fields,SIMPLE_ROOT,0);
    } else {
        set_flag(fields,reverse?NO_ENDING:NO_PREFIX,1);
        set_flag(fields,SIMPLE_ROOT,1);
    }
    if(reverse)analyze_part(d,machine,f->middle.value,f->end.value);
    else analyze_part(d,machine,f->start.value,f->middle.value);
    set_flag(fields,SIMPLE_ROOT,0);
    set_flag(fields,reverse?NO_ENDING:NO_PREFIX,0);
    if(order==DE_COMPLETE)set_flag(fields,DICTIONARY_USED,0);
    else set_flag(fields,reverse?NO_PREFIX:NO_ENDING,1);
    if(reverse)analyze_part(d,machine,f->start.value,f->middle.value);
    else analyze_part(d,machine,f->middle.value,f->end.value);
    if(order==DE_COMPLETE)set_flag(fields,SIMPLE_ROOT,0);
    set_flag(fields,reverse?NO_PREFIX:NO_ENDING,0);
}

static int split_pair(delta_state *d,int32_t machine,delta_loc *left,
                      delta_loc *middle,delta_loc *right,enum order order)
{
    if(!d||!d->vars||!left||!middle||!right||deltaErrorThrown(d))return 94;
    struct split_frame *f=evv_frame_push(sizeof *f);
    if(!f)return 94;
    memset(f,0,sizeof *f);
    f->status=94;
    volatile int entered=0;
    if(EVV_LAND_SAVE((intptr_t)f->scope.landing))goto done;
    if(ventproc(d,&f->scope.rec,f->scope.fence[0],f->scope.fence[1],
                f->scope.fence[2],f->scope.landing))goto done;
    entered=1;
    if(get_parm(d,&f->start,left,DK_SYNC)||get_parm(d,&f->middle,middle,DK_SYNC)||
       get_parm(d,&f->end,right,DK_SYNC))goto done;
    if(order==DE_INITIAL&&reloq61_german_split_past_end(d,f->start.value,f->middle.value,
                                                   f->end.value))goto done;
    fence(d,0,NULL);
    analyze_pair(d,machine,f,order);
    f->status=0;
done:
    if(entered&&vretproc(d,f->status?94:1))f->status=94;
    int status=f->status;
    evv_land_forget((uintptr_t)f,(uintptr_t)f+sizeof *f);
    evv_frame_pop(f);
    return status;
}

int32_t reloq_dede61_split_initial_compound(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    return split_pair(state,p0,EVV_AT(delta_loc *,p1),EVV_AT(delta_loc *,p2),
                      EVV_AT(delta_loc *,p3),DE_INITIAL);
}

int32_t reloq_dede61_split_final_compound(void *state,int32_t p0,int32_t p1,int32_t p2,int32_t p3)
{
    return split_pair(state,p0,EVV_AT(delta_loc *,p1),EVV_AT(delta_loc *,p2),
                      EVV_AT(delta_loc *,p3),DE_FINAL);
}

/* Read the intact word only after both whole-word and root lookup missed.
 * Morphology uses projection marks, not text offsets or generated tags. */
int reloq_dede61_computer_compound(delta_state *d,int32_t machine)
{
    static const unsigned char alphabet[]={
#include "reloq61_german_alphabet.inc"
    };
    if(!d||!d->vars||deltaErrorThrown(d))return 94;
    const unsigned char *fields=(const unsigned char *)d+DG_BASE;
    int16_t count;
    memcpy(&count,fields+PART_COUNT,sizeof count);
    if(count!=1)return 94;
    delta_loc left={.kind=DK_SYNC},right={.kind=DK_SYNC};
    memcpy(&left.value,fields+PART_START,sizeof left.value);
    memcpy(&right.value,fields+PART_END,sizeof right.value);
    unsigned char word[RELOQ61_COMPOUND_CAPACITY];
    int32_t positions[RELOQ61_COMPOUND_CAPACITY],at=left.value;
    size_t n=0;
    for(unsigned steps=0;at!=right.value&&steps<2*RELOQ61_COMPOUND_CAPACITY;++steps) {
        if(!at||n==sizeof word)return 94;
        int32_t item=vgetsc(d,0,0,at,DE_INPUT);
        if(!item)return 94;
        if(*EVV_AT(const int32_t *,item)&2){at=item;continue;}
        void *record=TFLDS(EVV_AT(void *,item));
        unsigned id=*(const unsigned char *)delta_record_field(&vstmtbl[DE_INPUT],0,record);
        if(id>=sizeof alphabet)return 94;
        positions[n]=at;
        word[n++]=alphabet[id];
        at=EVV_AT(const int32_t *,item)[1]&~3;
    }
    if(!at||at!=right.value)return 94;
    size_t split=reloq61_german_computer_boundary(word,n);
    if(!split)return 94;
    /* A written separator has already left a morpheme boundary. Do
     * not analyze that spelling a second time. Likewise a word inside
     * an identifier must cover its complete original input token. */
    if(vgetsc(d,0,0,positions[split],DE_MORPHEME))return 94;
    int32_t source=vgetsc(d,0,0,left.value,DE_SOURCE);
    if(!source||(*EVV_AT(const int32_t *,source)&2))return 94;
    int32_t before=vgetsc(d,1,0,left.value,DE_SOURCE);
    if(before&&(*EVV_AT(const int32_t *,before)&2)) {
        int32_t space=vgetsc(d,1,0,left.value,DE_INPUT);
        for(unsigned n=0;space&&(*EVV_AT(const int32_t *,space)&2);++n) {
            if(n>=RELOQ61_COMPOUND_CAPACITY)return 94;
            space=vgetsc(d,1,0,space,DE_INPUT);
        }
        if(space) {
            int32_t at=*EVV_AT(const int32_t *,space)&~3;
            int32_t previous=at?vgetsc(d,1,0,at,DE_WORD):0;
            if(previous&&!(*EVV_AT(const int32_t *,previous)&2))return 94;
        }
    }
    delta_loc middle={.kind=DK_SYNC,.value=positions[split]};
    return split_pair(d,machine,&left,&middle,&right,DE_COMPLETE);
}
