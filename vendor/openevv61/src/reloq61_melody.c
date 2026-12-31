#include "reloq61_melody.h"
#include "reloq61.h"
#include "delta_rules_c.h"
#include <string.h>

/* The first part of the phrase record has a common layout. Each module
 * supplies the offsets beyond the language-specific working area. */
enum {
    WORD_START=160, FINAL_WORD=210, WORD_ROLE=214, PROMINENCE=218, WORD_LEVEL=222,
    SYLLABLE_START=248, NUCLEUS_START=264,
    NUCLEUS_END=272, ACOUSTIC_START=280, ACOUSTIC_END=288,
    FINAL_SYLLABLE=326, FINAL_BOUNDARY=334,
    IN_WORD=338, IN_PHRASE=342, STRESS=346, ACCENT=350, IN_WORD_ROLE=354,
    PRENUCLEAR=366, NUCLEAR=374, POSTNUCLEAR=378, BOUNDARY=414, PHRASE_REF=648, PHRASE_END=656
};
static int field(const unsigned char *cells,unsigned at)
{
    int16_t v;
    memcpy(&v,cells+at,sizeof v);
    return v;
}

static void set_field(unsigned char *cells,unsigned at,int16_t value)
{
    memcpy(cells+at,&value,sizeof value);
}

/* English has separate weak, ordinary and nuclear positive levels
 * (1, 3, 5). Other adapters use 1 and 2 for ordinary and nuclear.
 * Do not turn reduced words into accents or renumber a dialect pair. */
static int word_level(const struct reloq61_request *q,int level)
{
    int source=(q->guide->source_language>>16)==1;
    int target=(q->language>>16)==1;
    if(level<=0||source==target)return level;
    if(target)return level==1?3:5;
    return level>=5?2:level>=3?1:0;
}

/* Follow one native projection with a local cursor. An input
 * annotation can leave several timing nodes between two records. */
static void *next_record(delta_state *d,int32_t *at,uint8_t type)
{
    if(!*at)return NULL;
    int32_t pos=EVV_REF(vmover(d,EVV_AT(int32_t *,*at),type));
    int32_t token=pos?vgetsc(d,0,0,pos,type):0;
    if(!token||(*EVV_AT(int32_t *,token)&2))return NULL;
    int32_t next=EVV_AT(int32_t *,token)[1]&~3;
    *at=next==*at?0:next;
    return TFLDS(EVV_AT(void *,token));
}

/* Phrase labels are local to the language. For example, 7 means
 * a closing parenthesis in Spanish and an alternative question in
 * English. Send punctuation to the guide, never a local label number. */
static void phrase_ending(delta_state *d,const unsigned char *c,unsigned id,
                          struct reloq61_beat *b)
{
    const delta_fielddesc *type=vstmtbl[5].fields+1;
    if(!type->values||id>=(unsigned)type->nvalues)return;
    const char *label=((const char *const *)type->values)[id];
    if(!label||!*label)return;
    if(!strcmp(label,"alt?")||!strcmp(label,"wh?"))b->mark='?';
    else if(!strcmp(label,"??")||!strcmp(label,"!!")) {
        b->mark=*label;b->repetitions=2;
    } else if(!label[1]&&strchr(".,;?!)",*label))b->mark=*label;
    if(b->mark!=','&&b->mark!=')')return;

    /* Some readers group both parentheses and ellipses with commas.
     * Look only at the delimiter itself, using a local cursor. An
     * explicit question or exclamation after ')' still takes priority. */
    int32_t at;
    memcpy(&at,c+PHRASE_END,4);
    const delta_fielddesc *name=vstmtbl[1].fields;
    unsigned dots=0;
    for(unsigned steps=0;at&&steps<32;++steps) {
        void *body=next_record(d,&at,1);
        if(!body)break;
        unsigned n=*(unsigned char *)delta_record_field(&vstmtbl[1],0,body);
        if(n>=(unsigned)name->nvalues||!name->values)break;
        const char *text=((const char *const *)name->values)[n];
        if(!text||!text[0]||text[1])break;
        unsigned char ch=(unsigned char)text[0];
        if(ch==0x85||(ch=='.'&&++dots==3)) {
            b->mark='.';b->repetitions=3;break;
        }
        if(ch=='.')continue;
        if(dots)break;
        if(ch==' '||ch=='\t'||ch==0xa0)continue;
        if(ch==')'){b->mark=')';continue;}
        if(b->mark==')'&&(ch=='?'||ch=='!'))b->mark=ch;
        break;
    }
}

/* Use temporary cursors on the same duration track as the phone planner.
 * A long onset or a voiceless coda can put the middle of a syllable
 * entirely outside its vowel. */
static int node_offset(delta_state *d,const unsigned char *c,int32_t node)
{
    delta_tpos begin={.flags=1},end={.flags=1};
    memcpy(&begin.node,c+SYLLABLE_START,4);
    end.node=node;
    if(!begin.node||!end.node||!vtimept_tv(d,&begin,0)||!vtimept_tv(d,&end,1))return -1;
    return vdur(d,&begin,&end,8);
}

static int nucleus_offset(delta_state *d,const unsigned char *c,unsigned boundary)
{
    int32_t node;
    memcpy(&node,c+boundary,4);
    return node_offset(d,c,node);
}

static uint8_t phone_track(void)
{
    return vstmtbl[2].name&&!strcmp(vstmtbl[2].name,"phone")?2:4;
}

/* A nasal following the vowel carries the nuclear pitch movement.
 * Frication can still be voiced after the target has been reached. */
static int pitch_end(delta_state *d,const unsigned char *c,int duration,int vowel_end)
{
    int end=nucleus_offset(d,c,ACOUSTIC_END);
    if(vowel_end<0||vowel_end>=duration)return end;
    uint8_t type=phone_track();
    const delta_stmt *phones=&vstmtbl[type];
    if(!phones->name||strcmp(phones->name,"phone")||phones->nfields<5)return end;
    const delta_fielddesc *manner=phones->fields+4;
    if(!manner->name||strcmp(manner->name,"manner_of_artic")||!manner->values)return end;
    int32_t at;
    memcpy(&at,c+NUCLEUS_END,4);
    void *body=next_record(d,&at,type);
    if(!body||!at)return end;
    int id=*(unsigned char *)delta_record_field(phones,4,body);
    if(id>=manner->nvalues)return end;
    const char *name=((const char *const *)manner->values)[id];
    if(name&&!strcmp(name,"nas")) {
        int stop=node_offset(d,c,at);
        if(stop>end&&stop<=duration)end=stop;
    }
    return end;
}

/* A single stop can have a voiced release as long as a consonant in a
 * cluster. Look for an actual voiced phone after the first consonant.
 * Only the timing class of the cluster leaves the reading language. */
static enum reloq61_onset_tail onset_tail(delta_state *d,const unsigned char *c)
{
    uint8_t type=phone_track();
    const delta_stmt *phones=&vstmtbl[type];
    if(!phones->name||strcmp(phones->name,"phone")||phones->nfields<3||
       !phones->fields[2].name||strcmp(phones->fields[2].name,"voicing"))
        return RELOQ61_NO_TAIL;
    int32_t at,nucleus;
    memcpy(&at,c+SYLLABLE_START,4);
    memcpy(&nucleus,c+NUCLEUS_START,4);
    void *vowel=next_record(d,&nucleus,type);
    if(!vowel)return RELOQ61_NO_TAIL;
    void *last=NULL;
    unsigned count=0;
    for(;;) {
        void *phone=next_record(d,&at,type);
        if(!phone)return RELOQ61_NO_TAIL;
        if(phone==vowel)break;
        ++count;last=phone;
    }
    if(count<2||*(unsigned char *)delta_record_field(phones,2,last))return RELOQ61_NO_TAIL;
    const delta_fielddesc *names=phones->fields;
    int id=*(unsigned char *)delta_record_field(phones,0,last);
    if(names->values&&id<names->nvalues) {
        const char *name=((const char *const *)names->values)[id];
        if(name&&!strcmp(name,"r"))return RELOQ61_RHOTIC_TAIL;
    }
    return RELOQ61_VOICED_TAIL;
}

static void final_tones(delta_state *d,int32_t p,const struct reloq61_melody *m,
                        const unsigned char *c)
{
    if(field(c,m->yes)!=field(c,FINAL_WORD))return;
    m->phrase(d,p);
    m->preset(d,p);
    if(field(c,BOUNDARY)==field(c,FINAL_BOUNDARY))m->boundary(d,p);
}

/* Observe only on an explicit request. No text or audio leaves the
 * language adapter. Times include the original acoustic transitions. */
static void observe(delta_state *d,const struct reloq61_melody *m,const unsigned char *c,
                    const struct reloq61_request *q,int64_t ticks)
{
    struct reloq61_beat b={.ticks=ticks};
    int32_t from,to,phrase;
    memcpy(&from,c+m->start,4);
    memcpy(&to,c+m->start+8,4);
    memcpy(&phrase,c+PHRASE_REF,4);
    b.from=from/10000;b.to=to/10000;
    b.initial=field(c,IN_PHRASE)==1;
    b.word=field(c,IN_WORD)==1;
    b.nucleus_from=nucleus_offset(d,c,NUCLEUS_START);
    b.nucleus_to=nucleus_offset(d,c,NUCLEUS_END);
    b.pitch_from=nucleus_offset(d,c,ACOUSTIC_START);
    b.pitch_to=pitch_end(d,c,b.to-b.from,b.nucleus_to);
    if(!q->guide&&b.nucleus_from>0)b.onset_tail=onset_tail(d,c);
    b.accent=(struct reloq61_accent){field(c,STRESS),field(c,WORD_ROLE),
                                     field(c,ACCENT),field(c,IN_WORD_ROLE),
                                     field(c,WORD_LEVEL),field(c,PROMINENCE)};
    b.final=field(c,FINAL_WORD)==field(c,m->yes)&&field(c,FINAL_SYLLABLE)==field(c,m->yes);
    b.inflection=field(c,m->inflection);
    b.mark='.';b.repetitions=1;
    if(b.initial&&phrase&&!q->guide) {
        int32_t n=vgetsc(d,0,0,phrase,5);
        if(n&&!(*EVV_AT(unsigned char *,n)&2)) {
            void *fields=TFLDS(EVV_AT(void *,n));
            unsigned id=*(unsigned char *)delta_record_field(&vstmtbl[5],1,fields);
            phrase_ending(d,c,id,&b);
        }
    }
    q->syllable(q->syllable_context,&b);
}

/* The French planner tests the word tones separately from stress.
 * The phonetic carrier alone can mark the first article as prominent
 * and leave the rest without targets. Check the vocabulary of both
 * fields before assigning any values in a private French word track. */
static int french_tones(const delta_stmt *word,int index)
{
    if(index+2>=word->nfields)return 0;
    const delta_fielddesc *main=word->fields+index+1,*second=main+1;
    const char *const *a=main->values,*const *b=second->values;
    return main->kind==-1&&second->kind==-1&&main->name&&second->name&&
        !strcmp(main->name,"acc_valu")&&!strcmp(second->name,"second_acc")&&
        a&&b&&main->nvalues>=2&&second->nvalues>=2&&
        a[0]&&a[1]&&b[0]&&b[1]&&!strcmp(a[0],"undefined")&&!strcmp(a[1],"h")&&
        !strcmp(b[0],"no_acci")&&!strcmp(b[1],"hi");
}

/* The private carrier normally gives every word equal weight and
 * the last one nuclear stress. Its phrase planner scans the word
 * records before visiting individual syllables. Supply the actual
 * weights now, including those of the words after the main accent. */
static void phrase_weights(delta_state *d,const unsigned char *c,const struct reloq61_request *q)
{
    /* The Spanish and Portuguese word track is 2. Most other
     * adapters use 4. Check the record declaration before writing. */
    uint8_t type=vstmtbl[2].name&&!strcmp(vstmtbl[2].name,"word")?2:4;
    const delta_stmt *word=&vstmtbl[type];
    if(!word->name||strcmp(word->name,"word"))return;
    int index=0;
    while(index<word->nfields) {
        const delta_fielddesc *item=&word->fields[index];
        if(item->kind==DK_SHORT2&&item->name&&!strcmp(item->name,"stress_level"))break;
        ++index;
    }
    if(index==word->nfields)return;
    const uint8_t *targets=q->guide->french_targets;
    if(targets&&!french_tones(word,index))targets=NULL;
    int32_t at;
    memcpy(&at,c+WORD_START,4);
    for(unsigned i=0;i<q->guide->words;++i) {
        void *body=next_record(d,&at,type);
        if(!body)break;
        int16_t level=word_level(q,q->guide->levels[i]);
        memcpy(delta_record_field(word,index,body),&level,sizeof level);
        if(targets) {
            if(!(targets[i]&RELOQ61_FR_NUCLEAR))
                *(uint8_t *)delta_record_field(word,index+1,body)=(targets[i]&RELOQ61_FR_RISE)!=0;
            *(uint8_t *)delta_record_field(word,index+2,body)=(targets[i]&RELOQ61_FR_INITIAL)!=0;
        }
    }
}

static void realize(delta_state *d,int32_t p,const struct reloq61_melody *m,
                    unsigned char *c)
{
    int64_t ticks=0;
    const struct reloq61_request *q=reloq61_melody_observer(d,&ticks);
    const struct reloq61_accent *a=q&&q->guide?q->guide->accent(q->syllable_context):NULL;
    if(a) {
        if(field(c,IN_PHRASE)==1)phrase_weights(d,c,q);
        set_field(c,WORD_LEVEL,word_level(q,a->level));
        set_field(c,PROMINENCE,word_level(q,a->effective));
    }
    if(field(c,IN_WORD)==1)m->enter_voice(d,p);
    if(field(c,IN_PHRASE)==1)m->enter_phrase(d,p);
    if(field(c,IN_WORD)==1)m->enter_word(d,p);
    m->enter_syllable(d,p);
    if(a) {
        /* A carrier word cannot identify a clitic or the focus of a
         * question. Restore these roles only in the private guide.
         * Its native target test still decides which tones are legal. */
        set_field(c,STRESS,a->stress);
        set_field(c,WORD_ROLE,a->word);
        set_field(c,ACCENT,a->syllable);
        set_field(c,IN_WORD_ROLE,a->within_word);
    }
    if(field(c,IN_PHRASE)==1)m->initial(d,p);
    int target=!m->target(d,p);
    if(q)observe(d,m,c,q,ticks);
    if(target) {
        int stage=field(c,ACCENT);
        if(stage==field(c,NUCLEAR))m->peak(d,p);
        else if(stage==field(c,PRENUCLEAR)&&stage!=field(c,POSTNUCLEAR)&&
                field(c,m->no_accent)!=field(c,m->nucleus))m->before(d,p);
        else m->after(d,p);
    }
    m->tail(d,p);
    m->transition(d,p);
    m->finish(d,p);
    if(field(c,m->yes)==field(c,FINAL_SYLLABLE))m->leave_voice(d,p);
}

int32_t reloq61_melody_run(void *state,int32_t p,const struct reloq61_melody *m,int closing)
{
    delta_state *d=state;
    if(!d||!d->vars||deltaErrorThrown(d))return 94;
    delta_rule_block *scope=evv_frame_push(sizeof *scope);
    if(!scope)return 94;
    memset(scope,0,sizeof *scope);
    volatile int entered=0,status=94;
    if(EVV_LAND_SAVE((intptr_t)scope->landing))goto done;
    if(ventproc(d,&scope->rec,scope->fence[0],scope->fence[1],
        scope->fence[2],scope->landing))goto done;
    entered=1;
    fence(d,0,NULL);
    unsigned char *cells=(unsigned char *)d+DG_BASE;
    if(closing)final_tones(d,p,m,cells);
    else realize(d,p,m,cells);
    status=0;
done:
    if(entered&&vretproc(d,status?94:1))status=94;
    evv_land_forget((uintptr_t)scope,(uintptr_t)scope+sizeof *scope);
    evv_frame_pop(scope);
    return status;
}
