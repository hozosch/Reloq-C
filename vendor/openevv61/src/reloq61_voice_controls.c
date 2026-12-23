/* One voice model for the native language adapters. The compact record and
 * the units of the stream queue remain compatibility interfaces. */
#include "reloq61_voice_controls.h"
#include "reloq61_scalar_state.h"
#include "reloq61_acoustic_output.h"

extern int32_t annoCallback(delta_state *,const void *,const void *);
extern int reloq61_volume_factor(void *,int,int);

static int32_t fixed_at(const unsigned char *fields,unsigned offset)
{
    int32_t value;
    memcpy(&value,fields+offset,sizeof value);
    return value;
}

/* The four pitch cells have a common location in the language layouts.
 * Convert the control to an octave displacement, preserving the model's
 * fixed-point rounding at the exponential and the final frequency. */
static int32_t pitch(delta_state *d,const unsigned char *fields,int value)
{
    int32_t octaves=delta_muldiv(value,fixed_at(fields,448),1,0);
    int32_t span=delta_muldiv(fixed_exp2(d,octaves),fixed_at(fields,456),10000,1);
    return (int32_t)((uint32_t)fixed_at(fields,440)+(uint32_t)span);
}

static int32_t duration(delta_state *d,int value)
{
    /* The historical 0..100 scale uses every other step around 50. */
    int step=(value+50)/2;
    int32_t ratio=delta_muldiv(fixed_exp(d,-400*step),10000,1353,1);
    return (int32_t)((uint32_t)ratio*100u+5000u);
}

static void set_field(delta_state *d,delta_loc *voice,int field,delta_loc *value)
{
    voice->field=(int16_t)field;
    copyvar(d,voice,value);
}

int32_t reloq61_set_control(void *state,const struct reloq61_voice_layout *layout,
    enum reloq61_control control,int32_t ref)
{
    if(!reloq_scalar_begin(state))return 94;
    delta_state *d=state;
    delta_loc input={0},event={DK_SHORT2,(int16_t)control,0};
    if(!ref||get_parm(d,&input,EVV_AT(delta_loc *,ref),DK_SHORT2))
        return reloq_scalar_finish(d,94);
    unsigned char *fields=(unsigned char *)d+DG_BASE;
    delta_loc *voice=(delta_loc *)(fields+layout->voice);
    delta_loc fixed={DK_FIXED,0,0};
    int value=input.field;
    /* Report the requested ECI value, before transforming it for the model. */
    annoCallback(d,&event,&input);
    switch(control) {
    case RELOQ61_TRACT:      set_field(d,voice,4,&input);break;
    case RELOQ61_HEAD:       set_field(d,voice,5,&input);break;
    case RELOQ61_BREATH:     set_field(d,voice,6,&input);break;
    case RELOQ61_INFLECTION: set_field(d,voice,layout->inflection_field,&input);break;
    case RELOQ61_ROUGHNESS: {
        int16_t amount=(int16_t)(value*2/5);
        memcpy(fields+layout->voice+18,&amount,sizeof amount);
        break;
    }
    case RELOQ61_PITCH:
        fixed.value=pitch(d,fields,value);
        memcpy(fields+432,&fixed.value,sizeof fixed.value);
        set_field(d,voice,layout->pitch_field,&fixed);
        break;
    case RELOQ61_SPEED:
        fixed.value=duration(d,value);
        memcpy(fields+layout->duration,&fixed.value,sizeof fixed.value);
        set_field(d,voice,2,&fixed);
        break;
    case RELOQ61_VOLUME: {
        /* Below 80, change level at unity gain. Above it, hold level at
         * full scale and interpolate towards the voice's maximum gain. */
        delta_loc level={DK_SHORT2,(int16_t)(value<=80?value*5/4:100),0};
        fixed.value=10000;
        if(value>80)
            fixed.value+=delta_muldiv(value-80,fixed_at(fields,layout->maximum_gain)-10000,20,1);
        if(layout->word_volume)
            fixed.value=reloq61_volume_factor(d,value,fixed.value);
        memcpy(fields+layout->level,&level.field,sizeof level.field);
        set_field(d,voice,1,&level);
        set_field(d,voice,8,&fixed);
        break;
    }
    default:return reloq_scalar_finish(d,94);
    }
    return reloq_scalar_finish(d,0);
}

int32_t reloq61_silence(void *state,const struct reloq61_voice_layout *layout,
    int32_t from,int32_t to)
{
    if(!reloq_scalar_begin(state))return 94;
    delta_state *d=state;
    delta_loc begin={0},end={0};
    if(!from||!to||get_parm(d,&begin,EVV_AT(delta_loc *,from),DK_FIXED)||
        get_parm(d,&end,EVV_AT(delta_loc *,to),DK_FIXED))
        return reloq_scalar_finish(d,94);
    unsigned char *fields=(unsigned char *)d+DG_BASE;
    delta_loc *source=(delta_loc *)(fields+layout->voice);
    source->field=3;
    set_field(d,(delta_loc *)(fields+layout->active_voice),3,source);

    /* A silent interval holds neutral resonances with no excitation. Stream
     * numbers are language data. Preserve their order even at zero duration. */
    static const int16_t neutral[28]={
        1000,500,1000,1500,4000,4500, 100,100,100,100,100,
        270,270,500,500,0,50 /* remaining levels are zero */
    };
    for(unsigned i=0;i<sizeof neutral/sizeof *neutral;++i) {
        int16_t stream;
        memcpy(&stream,fields+layout->streams+4*i,sizeof stream);
        reloq61_submit_interval(d,stream,neutral[i],begin.value,end.value);
    }
    return reloq_scalar_finish(d,0);
}
