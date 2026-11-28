/* Observe the experimental dry s+k release through the native provider. */
#include "reloq61.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

struct sample { int16_t voice,aspiration,frication; };
struct capture { struct sample samples[4096]; int count; };

static int32_t value_at(const struct reloq61_curve *curve,int32_t t)
{
    if(curve->at_l==curve->at_r || curve->val_l==curve->val_r)return curve->val_l;
    float value=(float)(t-curve->at_l)*(float)(curve->val_r-curve->val_l);
    value/=(float)(curve->at_r-curve->at_l);
    return (int32_t)((float)curve->val_l+value);
}
static int span(void *context,int32_t from,int32_t to,const struct reloq61_curve c[62],int32_t volume)
{
    struct capture *out=context;(void)volume;
    for(int32_t t=from;t<to;++t) {
        assert(out->count<(int)(sizeof out->samples/sizeof out->samples[0]));
        out->samples[out->count++]=(struct sample){(int16_t)value_at(c+2,t),
            (int16_t)value_at(c+7,t),(int16_t)value_at(c+8,t)};
    }
    return 0;
}
static int frame(void *context,const int32_t c[62],int32_t volume)
{(void)context;(void)c;(void)volume;assert(!"Expected sparse spans");return 1;}
static void check(int language,const char *text)
{
    struct capture capture={0};
    struct reloq61_request request={.language=language,.annotations=1,
        .voice={0,50,65,30,0,0,50,100},.text=text,.frame=frame,.span=span,
        .context=&capture,.output_rate=11025};
    struct reloq61_result result={0};
    assert(!reloq61_generate(&request,&result) && !result.error && !result.unsupported);
    int s_end=-1,burst=-1,voice=-1;
    for(int i=1;i<capture.count;++i) {
        struct sample s=capture.samples[i];
        if(s_end<0 && s.frication==0)s_end=i;
        if(s_end>=0 && burst<0 && s.frication>=35)burst=i;
        if(s.voice>10){voice=i;break;}
    }
    assert(s_end>0 && burst>s_end && voice>burst+20);
    /* No artificial breath is inserted in the closure or the dry release. */
    for(int i=s_end;i<voice;++i)assert(capture.samples[i].aspiration==0);
    assert(capture.samples[voice].frication<=5);
}
int main(void)
{
    for(int lang=0x10000;lang<=0x10001;++lang) {
        check(lang,"`[.1skWt]");
        check(lang,"`[.1skrYb]");
    }
    puts("English dry s+k: voiceless release and no added aspiration checks passed");
    return 0;
}
