/* Schedule a phone in its syllable and emit the common acoustic targets.
 * The language adapter supplies the allophones and retains ownership of
 * the final level, frequency and bandwidth adjustments. */
#include "reloq61_phone.h"
#include "reloq61_acoustic_cursor.h"

enum {
    SYLLABLE_START=248, SYLLABLE_END=256, NUCLEUS_START=264, NUCLEUS_END=272,
    PHASE=362, ONSET=386, NUCLEUS=390, CODA=394,
    BURST_SYNC=600, BURST_LEVEL=-178, BURST_BAND=-150,
    LEFT=712, RIGHT=720, LOOKAHEAD=736, DURATION_TRACK=8, TICKS=10000,
    /* Offsets from the active voice. */
    LAST_SYNC=-40, BREATH=16, SILENCE_AFTER_POINT=-314, BANDWIDTH=-310,
    AV=-290, AF=-282, NOISE_BAND=-266, RELEASE_A=-214, RELEASE_B=-218,
    NASAL_SET=-170, NOISE_SET=-162, FREQUENCY=-106,
    /* The fixed time record is anchored at the current phone end. */
    PREVIOUS=-16, BEGIN=-8, NEXT=8, SYLLABLE_FROM=16, SYLLABLE_TO=24, RELEASE_TIME=32
};

struct pass {
    delta_state *state;
    const struct reloq61_phone_layout *rules;
    const struct reloq61_segment_layout *segments;
    unsigned char *g;
    int32_t ref;
};
static struct pass open_pass(delta_state *d,const struct reloq61_phone_layout *rules,int32_t ref)
{
    return (struct pass){d,rules,rules->timing->segments,(unsigned char *)d+DG_BASE,ref};
}
static int16_t level(const struct pass *p,int offset)
{int16_t x;memcpy(&x,p->g+offset,sizeof x);return x;}
static void set_level(const struct pass *p,int offset,int16_t x)
{memcpy(p->g+offset,&x,sizeof x);}
static int32_t value(const struct pass *p,int offset)
{int32_t x;memcpy(&x,p->g+offset,sizeof x);return x;}
static void store(const struct pass *p,int offset,int32_t x)
{memcpy(p->g+offset,&x,sizeof x);}
static int32_t short_ref(const struct pass *p,int offset)
{return EVV_REF(p->g+offset-2);}
static int32_t long_ref(const struct pass *p,int offset)
{return EVV_REF(p->g+offset-4);}
static delta_token token(const struct pass *p,int offset)
{return (delta_token){.value=value(p,offset)};}
static int32_t plus(int32_t time,int32_t span)
{return (int32_t)((uint32_t)time+(uint32_t)span);}

/* Accumulate gaps separately. A gap before a syllable can have a
 * fractional duration. Individual phones use the whole-ms projection. */
static int32_t span(const struct pass *p,int from,int to,int fractional)
{
    delta_token a=token(p,from),b=token(p,to);
    delta_loc duration={.kind=fractional?DK_FIXED:DK_SHORT2};
    lpta_rpta_loadp(p->state,&a,&b);
    dur_expr(p->state,DURATION_TRACK,&duration);
    return fractional?duration.value:duration.field*TICKS;
}
static void syllable_times(const struct pass *p)
{
    int end=p->segments->phone_end,last=p->segments->voice+LAST_SYNC;
    int32_t begin=plus(value(p,end),span(p,last,SYLLABLE_START,1));
    store(p,end+SYLLABLE_FROM,begin);
    store(p,end+SYLLABLE_TO,plus(begin,span(p,SYLLABLE_START,SYLLABLE_END,0)));
}
static void phone_times(const struct pass *p)
{
    int end=p->segments->phone_end,last=p->segments->voice+LAST_SYNC;
    int32_t previous=value(p,end);
    store(p,end+PREVIOUS,previous);
    int32_t begin=plus(previous,span(p,last,LEFT,0));
    store(p,end+BEGIN,begin);
    int32_t stop=plus(begin,span(p,LEFT,RIGHT,0));
    store(p,end,stop);
    delta_token right=token(p,RIGHT);
    lpta_loadpn(p->state,&right);
    lpta_mover(p->state,p->segments->phone_stream);
    lpta_storep(p->state,(delta_loc *)(p->g+LOOKAHEAD-4));
    store(p,end+NEXT,plus(stop,span(p,RIGHT,LOOKAHEAD,0)));
}

int32_t reloq61_voiced_release(void *state,const struct reloq61_phone_layout *rules,
    int32_t first,int32_t second)
{
    if(!reloq_scalar_begin(state))return 94;
    struct pass p=open_pass(state,rules,0);
    delta_loc a={0},b={0};
    if(!first||!second||get_parm(state,&a,EVV_AT(delta_loc *,first),DK_SHORT2)||
       get_parm(state,&b,EVV_AT(delta_loc *,second),DK_SHORT2))
        return reloq_scalar_finish(state,94);
    int end=p.segments->phone_end,voice=p.segments->voice;
    int32_t stop=value(&p,end);
    int32_t gap=(int32_t)((uint32_t)value(&p,end+NEXT)-(uint32_t)stop);
    int16_t ms=(int16_t)(((int64_t)gap+(gap>=0?1:-1))/TICKS);
    /* Short gaps share half the time with the following phone. */
    int32_t tail=ms>30?30*TICKS:ms*(TICKS/2);
    store(&p,end+RELEASE_TIME,plus(stop,tail));
    set_level(&p,voice+RELEASE_A,a.field);
    set_level(&p,voice+RELEASE_B,b.field);
    return reloq_scalar_finish(state,0);
}

/* Only a few calls need transient operands. Give those a single bounded
 * frame in the engine's address space so the callbacks work on 64-bit
 * hosts as well as native 32-bit builds. */
struct operands {
    delta_loc level,at,empty;
};
static void syllable_level(const struct pass *p,struct operands *tmp)
{
    int end=p->segments->phone_end,base=p->rules->first_formant;
    int32_t from=long_ref(p,end+SYLLABLE_FROM),to=long_ref(p,end+SYLLABLE_TO);
    int32_t constant=EVV_REF(&tmp->level);
    int voice=p->segments->voice;
    set_level(p,voice+2,-1);
    if(level(p,voice+BREATH)==100)
        p->rules->interval(p->state,p->ref,short_ref(p,base+72),constant,from,to);
    p->rules->interval(p->state,p->ref,short_ref(p,base+64),
        short_ref(p,p->segments->phone_duration+6),from,to);
    tmp->level.field=250;
    for(int i=0;i<2;i++)
        p->rules->interval(p->state,p->ref,short_ref(p,base+48+4*i),constant,from,to);
}
static int32_t inside_phone(const struct pass *p,int fraction)
{
    int32_t distance=delta_muldiv(value(p,p->segments->phone_duration),fraction,TICKS,1);
    return plus(value(p,p->segments->phone_begin),distance);
}
static void voicing(const struct pass *p,struct operands *tmp,int nasal)
{
    int voice=p->segments->voice,point=p->segments->point_voicing;
    if(nasal&&level(p,voice+NASAL_SET))return;
    tmp->at.value=nasal?inside_phone(p,8000):value(p,point);
    int32_t at=EVV_REF(&tmp->at),empty=EVV_REF(&tmp->empty);
    p->rules->voicing(p->state,p->ref,short_ref(p,voice+AV),at,at,empty,empty);
    if(nasal)set_level(p,voice+NASAL_SET,1);
    else {
        store(p,point,0);
        if(level(p,voice+SILENCE_AFTER_POINT)==1)
            p->rules->voicing(p->state,p->ref,EVV_REF(&tmp->level),at,
                long_ref(p,p->segments->phone_end),empty,long_ref(p,RIGHT));
    }
}
static void noise(const struct pass *p,struct operands *tmp)
{
    int voice=p->segments->voice;
    int32_t begin=long_ref(p,p->segments->phone_begin),end=long_ref(p,p->segments->phone_end);
    tmp->at.value=inside_phone(p,5000);
    const int32_t times[]={begin,EVV_REF(&tmp->at),end};
    const int32_t syncs[]={long_ref(p,LEFT),EVV_REF(&tmp->empty),long_ref(p,RIGHT)};
    for(int i=0;i<3;i++) {
        tmp->level.field=(int16_t)(level(p,voice+AF)+(i==1?5:-5));
        p->rules->frication(p->state,p->ref,EVV_REF(&tmp->level),times[i],times[i],syncs[i],syncs[i]);
    }
    /* The bypass precedes the five resonator levels in the output queue. */
    const int order[]={5,0,1,2,3,4};
    for(int i=0;i<6;i++) {
        int band=4*order[i];
        p->rules->interval(p->state,p->ref,short_ref(p,p->rules->first_formant+84+band),
            short_ref(p,voice+NOISE_BAND+band),begin,end);
    }
    set_level(p,voice+NOISE_SET,1);
}

static int same_position(const struct pass *p,int first,int second)
{
    delta_token a=token(p,first),b=token(p,second);
    lpta_loadpn(p->state,&a);
    rpta_loadpn(p->state,&b);
    return !compare_ptas(p->state)&&!testeq(p->state);
}
static void select_targets(const struct pass *p,enum reloq61_phone_step step)
{
    const struct reloq61_phone_layout *r=p->rules;
    if(!reloq61_timing_selected(p->state,r->timing))return;
    if(step==RELOQ61_CONSONANT)r->consonant(p->state,p->ref);
    else if(!r->dialect||level(p,r->dialect)==level(p,r->selected_dialect)) {
        reloq61_phone_rule fn=step==RELOQ61_VOWEL?r->vowel:r->vowel_level;
        fn(p->state,p->ref);
    }
}
static void assign_phone(const struct pass *p)
{
    /* A nucleus may span several phones. Enter on its left edge and
     * only advance to the coda after assigning the last vowel target. */
    if(level(p,PHASE)==level(p,ONSET)&&same_position(p,LEFT,NUCLEUS_START))
        set_level(p,PHASE,level(p,NUCLEUS));
    p->rules->defaults(p->state,p->ref);
    select_targets(p,level(p,PHASE)==level(p,NUCLEUS)?RELOQ61_VOWEL:RELOQ61_CONSONANT);
    if(level(p,PHASE)==level(p,NUCLEUS)&&same_position(p,RIGHT,NUCLEUS_END))
        set_level(p,PHASE,level(p,CODA));
    store(p,p->segments->voice+LAST_SYNC,value(p,RIGHT));
}
static void render_phone(const struct pass *p)
{
    const struct reloq61_phone_layout *r=p->rules;
    int voice=p->segments->voice,base=r->first_formant;
    /* Frequencies have two endpoints per resonator. Bandwidths are
     * held for the interval. Route both through the adapter's filters. */
    for(int i=0;i<5;i++) {
        int f=voice+FREQUENCY+8*i;
        r->resonance(p->state,p->ref,short_ref(p,base+4*i),short_ref(p,f),short_ref(p,f+4));
    }
    int32_t begin=long_ref(p,p->segments->phone_begin),end=long_ref(p,p->segments->phone_end);
    int32_t left=long_ref(p,LEFT),right=long_ref(p,RIGHT);
    for(int i=0;i<5;i++)
        r->bandwidth(p->state,p->ref,short_ref(p,base+20+4*i),
            short_ref(p,voice+BANDWIDTH+4*i),begin,end,left,right);
    r->nasal(p->state,p->ref);
    delta_token start=token(p,LEFT);
    uint8_t track=p->segments->phone_stream;
    lpta_loadp(p->state,&start);
    /* Field 3 is zero on a sonorant. An absent phone has no
     * obstruent to release. */
    int obstruent=!setscan_r(p->state,track)&&testFldeq(p->state,track,3,0)&&
        !advance_tok(p->state);
    reloq61_phone_rule amplitude=obstruent?r->obstruent:r->sonorant;
    amplitude(p->state,p->ref);
    r->release(p->state,p->ref);
}

int32_t reloq61_phone_step(void *state,const struct reloq61_phone_layout *rules,
    int32_t ref,enum reloq61_phone_step step)
{
    if(!reloq_scalar_begin(state))return 94;
    struct pass p=open_pass(state,rules,ref);
    struct cursor saved=save_cursor(state);
    switch(step) {
    case RELOQ61_SYLLABLE_TIME:syllable_times(&p);break;
    case RELOQ61_PHONE_TIME:phone_times(&p);break;
    case RELOQ61_CONSONANT:
    case RELOQ61_VOWEL:
    case RELOQ61_VOWEL_LEVEL:select_targets(&p,step);break;
    case RELOQ61_ASSIGN_PHONE:assign_phone(&p);break;
    case RELOQ61_RENDER_PHONE:render_phone(&p);break;
    case RELOQ61_SYLLABLE_LEVEL:
    case RELOQ61_NOISE:
    case RELOQ61_NASAL_LEVEL:
    case RELOQ61_POINT_VOICE: {
        struct operands *tmp=evv_frame_push(sizeof *tmp);
        if(!tmp)return finish(state,&saved,94);
        *tmp=(struct operands){.level={.kind=DK_SHORT2},.at={.kind=DK_FIXED},.empty={.kind=DK_SYNC}};
        if(step==RELOQ61_SYLLABLE_LEVEL)syllable_level(&p,tmp);
        else if(step==RELOQ61_NOISE)noise(&p,tmp);
        else voicing(&p,tmp,step==RELOQ61_NASAL_LEVEL);
        evv_frame_pop(tmp);
        break;
    }
    }
    return finish(state,&saved,deltaErrorThrown(state)?94:0);
}

/* In these adapters there is no aspiration lookahead during reset.
 * Start with the speaker's upper resonances and bandwidths. A missing
 * target (-1) and an explicit level of zero are distinct in the renderer. */
int32_t reloq61_phone_defaults(void *state,const struct reloq61_phone_layout *rules)
{
    if(!reloq_scalar_begin(state))return 94;
    struct pass p=open_pass(state,rules,0);
    int v=p.segments->voice,end=p.segments->phone_end,duration=p.segments->phone_duration;
    store(&p,BURST_SYNC,value(&p,duration-28));
    store(&p,LEFT-8,value(&p,LEFT));
    store(&p,LEFT-16,value(&p,RIGHT));
    store(&p,end+RELEASE_TIME,0);
    store(&p,duration,(int32_t)((uint32_t)value(&p,end)-(uint32_t)value(&p,end+BEGIN)));

    for(int i=0;i<5;i++) {
        int f=v+FREQUENCY+8*i;
        set_level(&p,f,i<3?-1:level(&p,v-334+4*(i-3)));
        set_level(&p,f+4,-1);
        set_level(&p,v+BANDWIDTH+4*i,level(&p,v-402+4*i));
    }
    for(int i=0;i<6;i++) {
        set_level(&p,v+NOISE_BAND+4*i,0);
        set_level(&p,v+BURST_BAND+4*i,0);
    }
    const int silent[]={SILENCE_AFTER_POINT,AV,AV+4,AF,AF+4,
        NASAL_SET,NASAL_SET+4,NOISE_SET,NOISE_SET+8,RELEASE_A,RELEASE_B,BURST_LEVEL,BURST_LEVEL-4};
    for(unsigned i=0;i<sizeof silent/sizeof *silent;i++)set_level(&p,v+silent[i],0);
    for(int i=0;i<5;i++)set_level(&p,v-202+4*i,0);
    const int unspecified[]={-322,-210,-206,-222,-234};
    for(unsigned i=0;i<sizeof unspecified/sizeof *unspecified;i++)set_level(&p,v+unspecified[i],-1);
    set_level(&p,v+AF+8,200);
    set_level(&p,v+AF+12,200);
    return reloq_scalar_finish(state,0);
}

/* Release a stop with a 5 ms attack, then a point 1 ms later and a
 * reduced final level. The release owns its bands until the phone ends. */
int32_t reloq61_phone_burst(void *state,const struct reloq61_phone_layout *rules,
    int32_t ref,int32_t start)
{
    if(!reloq_scalar_begin(state))return 94;
    struct pass p=open_pass(state,rules,ref);
    delta_loc from={0};
    if(!start||get_parm(state,&from,EVV_AT(delta_loc *,start),DK_FIXED))
        return reloq_scalar_finish(state,94);
    struct burst_points {delta_loc from,attack,decay,empty,level;};
    struct burst_points *b=evv_frame_push(sizeof *b);
    if(!b)return reloq_scalar_finish(state,94);
    struct cursor saved=save_cursor(state);
    int voice=p.segments->voice,base=rules->first_formant;
    int16_t amplitude=level(&p,voice+BURST_LEVEL);
    *b=(struct burst_points){
        .from=from,.attack={.kind=DK_FIXED,.value=plus(from.value,5*TICKS)},
        .decay={.kind=DK_FIXED,.value=plus(from.value,6*TICKS)},
        .empty={.kind=DK_SYNC},.level={.kind=DK_SHORT2,.field=(int16_t)(amplitude+5)}
    };
    int32_t begin=EVV_REF(&b->from),decay=EVV_REF(&b->decay),gain=EVV_REF(&b->level);
    int32_t left=long_ref(&p,BURST_SYNC),right=long_ref(&p,RIGHT);
    int32_t empty=EVV_REF(&b->empty),end=long_ref(&p,p.segments->phone_end);
    rules->frication(state,ref,gain,begin,EVV_REF(&b->attack),left,empty);
    rules->frication(state,ref,short_ref(&p,voice+BURST_LEVEL),decay,decay,empty,empty);
    b->level.field=(int16_t)(amplitude-10);
    rules->frication(state,ref,gain,end,end,right,right);
    for(int i=0;i<6;i++)
        rules->interval(state,ref,short_ref(&p,base+84+4*i),
            short_ref(&p,voice+BURST_BAND+4*i),begin,end);
    b->level.field=0;
    rules->voicing(state,ref,gain,begin,end,left,right);
    rules->interval(state,ref,short_ref(&p,base+76),gain,begin,end);
    rules->interval(state,ref,short_ref(&p,base+56),gain,begin,end);
    evv_frame_pop(b);
    return finish(state,&saved,deltaErrorThrown(state)?94:0);
}
