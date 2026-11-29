/* Inspect the real German acoustic plans, rather than inferring a source
 * channel from broadband output energy. */
#include "reloq61.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

struct observed {int expected_a3,found,frames,quiet_closure;};
static int span(void *context,int32_t from,int32_t to,
    const struct reloq61_curve c[62],int32_t volume)
{
    struct observed *o=context;(void)volume;
    o->frames+=to-from;
    if(c[8].val_l==0 && c[8].val_r==0 && c[37].val_l==0 && c[37].val_r==0)
        o->quiet_closure=1;
    if(c[8].val_l>0 && c[37].val_l==o->expected_a3 &&
       c[37].val_r==o->expected_a3 &&
       c[15].val_l==3600 && c[15].val_r==3600)o->found=1;
    return 0;
}
static int frame(void *context,const int32_t p[62],int32_t volume)
{(void)context;(void)p;(void)volume;assert(!"expected span output");return 1;}
static void check(const char *text,int head,int target)
{
    struct observed o={.expected_a3=target};
    struct reloq61_request q={.language=0x40000,.annotations=1,
        .voice={0,head,65,30,0,0,50,100},.text=text,.frame=frame,
        .span=span,.sample_rate=8000,.output_rate=8000,.context=&o};
    struct reloq61_result r={0};
    assert(!reloq61_generate(&q,&r)&&!r.error&&!r.unsupported&&o.frames);
    if(!o.found)fprintf(stderr,"missing A3F=%d F3=3600: %s head=%d\n",target,text,head);
    assert(o.found);
    if(target>=52)assert(o.quiet_closure);
}
int main(void)
{
    const int heads[]={0,10,20,29,30};
    for(unsigned i=0;i<sizeof heads/sizeof *heads;++i) {
        check("`[.1sA]",heads[i],48);
        check("`[.1zA]",heads[i],50);
        check("Wasser.",heads[i],48);
        check("Susi.",heads[i],50);
        check("`[.1tA]",heads[i],52);
        check("`[.1dA]",heads[i],55);
        check("Tasse.",heads[i],52);
        check("Dame.",heads[i],55);
    }
    puts("German 8-kHz s/z/t/d: active third frication pole and bounded F3");
    return 0;
}
