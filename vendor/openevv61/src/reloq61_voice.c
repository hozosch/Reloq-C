/* Voice settings, resonance and gain shared by all full language adapters.
 * The active voice is the anchor for the same packed acoustic record in
 * every adapter. Only its location and the preset banks vary by language. */
#include "reloq61_voice.h"
#include "reloq61_scalar_state.h"
#include "reloq_voice_filter.h"

enum voice_offset {
    VOICE_FIELD=2, RATE=10, GENDER=12, HEAD=14, BREATH=16,
    STYLE=-542, SELECTED=-454, MALE=-450, FEMALE=-446, CHILD=-442,
    B1=-402, F4=-334, F5=-330, GAIN=-326, VOICING=-322,
    ASPIRATION=-126, NOISE=-122, F1_START=-106, F1_END=-102,
    F2_START=-98, F2_END=-94, UPPER=-82, SCALE=-22,
    FIXED_NOISE=-18, FIXED_ASPIRATION=-14
};
static int16_t read_short(const unsigned char *p)
{int16_t v;memcpy(&v,p,sizeof v);return v;}
static void write_short(unsigned char *p,int16_t v)
{memcpy(p,&v,sizeof v);}
static unsigned char *workspace(void *state)
{return (unsigned char *)state+DG_BASE;}
static int read_operand(delta_state *d,int32_t ref,delta_loc *value)
{return !ref||get_parm(d,value,EVV_AT(delta_loc *,ref),DK_SHORT2);}

/* Individual filter entry points are also callable independently of the
 * combined renderer. Read the current voice anew for every endpoint. */
int32_t reloq61_voice_filter(void *state,const struct reloq61_voice_layout *layout,
    enum reloq61_voice_stage stage,int32_t stream_arg,int32_t value_arg)
{
    if(!reloq_scalar_begin(state))return 94;
    delta_loc stream={0},input={0};
    if(read_operand(state,stream_arg,&stream)||read_operand(state,value_arg,&input))
        return reloq_scalar_finish(state,94);
    unsigned char *g=workspace(state),*v=g+layout->active;
    struct reloq_voice_filter model={
        .head_size=read_short(v+HEAD),.female=read_short(v+GENDER),
        .sample_rate=read_short(v+RATE),.scale_percent=read_short(v+SCALE),
        .explicit_poles=(read_short(v+UPPER)>0||read_short(v+UPPER+4)>0?8u:0u)|
                        (read_short(v+UPPER+8)>0||read_short(v+UPPER+12)>0?16u:0u)
    };
    unsigned parameter=0;
    for(unsigned i=0;i<10;++i)
        if(read_short(g+layout->first_formant+i*4)==stream.field){parameter=i+1;break;}
    int value=input.field;
    if(stage==RELOQ61_SIZE) {
        if(stream.field<=5)parameter=1;
        if(parameter==10)model.female=read_short(v+SELECTED)!=read_short(v+MALE);
        value=reloq_voice_filter_size(&model,parameter,value);
    } else if(stage==RELOQ61_RANGE) {
        value=reloq_voice_filter_range(&model,parameter,value);
    } else {
        if(parameter==8)model.female=read_short(v+SELECTED)==read_short(v+FEMALE);
        value=reloq_voice_filter_narrow(&model,parameter,value);
    }
    write_short(EVV_AT(unsigned char *,value_arg)+2,(int16_t)value);
    return reloq_scalar_finish(state,0);
}

/* Close first and second formants reinforce one another. Compensate for
 * that gain at either end of the segment, once per segment. */
int32_t reloq61_voice_level(void *state,const struct reloq61_voice_layout *layout)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *v=workspace(state)+layout->active;
    /* A record read consumes its field selection. */
    write_short(v+VOICE_FIELD,-1);
    if(read_short(v+GENDER)==1) {
        int start=read_short(v+F1_START),end=read_short(v+F1_END);
        int a=read_short(v+F2_START)-start,b=read_short(v+F2_END)-end;
        int close=(start>600&&a<300)||(start>650&&a<400)||(end>650&&b<400)||
                  (start>=750&&a<=500)||(end>=750&&b<=500);
        int reduction=close?2:start>=750;
        write_short(v+VOICING,(int16_t)(read_short(v+VOICING)-reduction));
    }
    return reloq_scalar_finish(state,0);
}

/* Per-word source controls and bandwidths. A fixed source level is retained
 * when a user supplied a value. Scaling at 8 kHz follows that selection. */
int32_t reloq61_voice_word(void *state,const struct reloq61_voice_layout *layout)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *v=workspace(state)+layout->active;
    int gender=read_short(v+GENDER),child=read_short(v+CHILD)==1;
    int breath=read_short(v+BREATH),head=read_short(v+HEAD);
    int noise=read_short(v+NOISE),air=read_short(v+ASPIRATION);
    if(gender==0) {
        write_short(v+GAIN,(int16_t)(56+43*breath/100));
        if(!read_short(v+FIXED_NOISE))noise=35*breath/100;
        if(!read_short(v+FIXED_ASPIRATION))air=34+20*breath/100;
    } else if(gender==1) {
        int style=read_short(v+STYLE);
        write_short(v+GAIN,style==3?70:style==4?85:100);
        if(!read_short(v+FIXED_NOISE))noise=36*breath/100;
        if(!read_short(v+FIXED_ASPIRATION))air=50*breath/100;
        if(read_short(v+RATE)==8000){noise=noise*8/10;air=air*8/10;}
        if(child)noise+=18;
    }
    write_short(v+NOISE,(int16_t)noise);
    write_short(v+ASPIRATION,(int16_t)air);
    if(head<0)head=0;
    if(head>100)head=100;
    write_short(v+HEAD,(int16_t)head);
    write_short(v+SCALE,(int16_t)(125-(head+1)/2));

    static const int16_t male[]={120,100,150,330,260};
    static const int16_t female[]={300,200,150,300,500};
    static const int16_t airy[]={350,100,350,1000,1000};
    static const int16_t young[]={200,100,350,500,500};
    const int16_t *bands=child?young:gender==1?(breath==100?airy:female):male;
    for(unsigned i=0;i<5;++i)write_short(v+B1+i*4,bands[i]);
    write_short(v+F4,bands==male?3600:4200);
    write_short(v+F5,bands==male?3900:4600);
    write_short(v+VOICE_FIELD,-1);
    return reloq_scalar_finish(state,0);
}

/* Public voice order differs from storage order. Snapshot all values before
 * writing any result, including when input and output operands are aliased. */
int32_t reloq61_voice_preset(void *state,const struct reloq61_voice_layout *layout,
    int32_t number,const int32_t outputs[8])
{
    if(!reloq_scalar_begin(state))return 94;
    delta_loc id={0};
    if(read_operand(state,number,&id)||id.field<1||id.field>9)
        return reloq_scalar_finish(state,94);
    delta_loc values[8]={{0}};
    for(unsigned i=0;i<8;++i)
        if(read_operand(state,outputs[i],values+i))return reloq_scalar_finish(state,94);
    unsigned char *g=workspace(state);
    if(id.field==1) {
        for(unsigned i=0;i<4&&layout->selection[i];i+=2)
            if(read_short(g+layout->selection[i])!=read_short(g+layout->selection[i+1]))
                return reloq_scalar_finish(state,0);
    }
    static const int16_t last[]={0,50,69,34,0,0,92,50};
    static const unsigned char rows[]={0,1,4,5,6,3,2};
    static const unsigned char columns[]={0,4,1,5,7,6,3,2};
    if(id.field!=9) {
        unsigned base=id.field==1?layout->primary:layout->other_presets+32*rows[id.field-2];
        for(unsigned i=0;i<8;++i)values[i].field=read_short(g+base+4*columns[i]);
    }
    for(unsigned i=0;i<8;++i)
        write_short(EVV_AT(unsigned char *,outputs[i])+2,id.field==9?last[i]:values[i].field);
    return reloq_scalar_finish(state,0);
}

/* The active speaker and the synthesis parameters live in separate
 * records. Recompute the pole budget at each change of speaker or rate.
 * The 8 kHz renderer drops one pole, including for an explicit request. */
enum {
    REQUESTED=-438, SYNTH_RATE=-546, LEVEL=-538, FIRST_FIXED=-532,
    FIXED_STRIDE=8, UNIT=10000
};
static int formant_count(unsigned char *v)
{
    int rate=read_short(v+RATE),gender=read_short(v+GENDER);
    int count=read_short(v+REQUESTED);
    if(!count) {
        int head=read_short(v+HEAD);
        if(gender==0&&rate==16000)count=7;
        else if(gender==0||gender==1) {
            int cutoff=gender==1&&rate!=16000?40:30;
            count=head<=cutoff?4:5;
        } else count=read_short(v+STYLE);
    }
    if(rate==8000)count=count>3?count-1:3;
    write_short(v+STYLE,(int16_t)count);
    write_short(v+VOICE_FIELD,-1);
    return count;
}

int32_t reloq61_voice_formants(void *state,const struct reloq61_voice_layout *layout)
{
    if(!reloq_scalar_begin(state))return 94;
    formant_count(workspace(state)+layout->active);
    return reloq_scalar_finish(state,0);
}

int32_t reloq61_voice_synthesis(void *state,const struct reloq61_voice_layout *layout)
{
    if(!reloq_scalar_begin(state))return 94;
    unsigned char *v=workspace(state)+layout->active;
    int gender=read_short(v+GENDER),female=gender==1;
    int child=female&&read_short(v+HEAD)<30;
    write_short(v+SYNTH_RATE,read_short(v+RATE));
    write_short(v+SELECTED,read_short(v+(female?FEMALE:MALE)));
    write_short(v+CHILD,(int16_t)child);
    int narrow=formant_count(v)==3&&!child;
    int compact=child||narrow;

    /* Field 1 sets the level relative to 100. Field 8 is converted by
     * the voice record accessor into a fixed-point value. */
    delta_loc *speaker=(delta_loc *)v;
    speaker->field=1;
    copyvar(state,(delta_loc *)(v+LEVEL-2),speaker);
    int boost=child?5:narrow?7:female?3:4;
    int tilt=gender==0||gender==2?0:female?-7:-10;
    int32_t params[]={
        (narrow?100:0)*UNIT,(narrow?15:90)*UNIT,
        (compact?1000:350)*UNIT,(compact?1000:500)*UNIT,500*UNIT,
        boost*UNIT+(read_short(v+LEVEL)-100)*(UNIT/4),
        tilt*UNIT,6*UNIT,(female?-3:-5)*UNIT
    };
    for(unsigned i=0;i<sizeof params/sizeof *params;i++) {
        /* A compact voice retains its unused fifth parameter. */
        if(i==4&&compact)continue;
        memcpy(v+FIRST_FIXED+i*FIXED_STRIDE,&params[i],sizeof params[i]);
    }
    speaker->field=8;
    copyvar(state,(delta_loc *)(v+FIRST_FIXED+9*FIXED_STRIDE-4),speaker);
    return reloq_scalar_finish(state,deltaErrorThrown((delta_state *)state)?94:0);
}
