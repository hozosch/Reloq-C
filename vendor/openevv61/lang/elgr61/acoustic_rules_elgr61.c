/* Greek's front chi uses the same Mexican J rule as our earlier Greek
   module. The back variant keeps Castilian J. Inspect the following
   phoneme after Greek spelling analysis, so αι/ει/οι have their actual
   vowel values rather than the first letter of their spelling. */
#include <string.h>
#include "delta.h"

static int32_t neighbor(void *state,int32_t token,int reverse)
{
    delta_state *d=state;
    if(!token||!d->vars)return 0;
    delta_vars *v=EVV_AT(delta_vars *,d->vars);
    delta_tpos left_saved=d->lpta,right_saved=d->rpta;
    unsigned char scan[8];memcpy(scan,&v->scan_ptr,sizeof scan);
    int8_t compared=v->compared_equal,fences=v->fence_count,testing=v->testing;
    v->fence_count=0;v->testing=0;
    lpta_loadp(d,EVV_AT(const delta_token *,token));
    int32_t found=0;
    if(!(reverse?setscan_l(d,4):setscan_r(d,4))) {
        /* Sync markers can precede the next real phoneme, including at
           a syllable boundary. They are not phoneme records. */
        int32_t node=v->scan_ptr;
        do {
            const int32_t *link=EVV_AT(const int32_t *,node);
            node=link[v->scan_rev?v->fence_base+v->scan_field:3+v->scan_field]&~3;
        } while(node&&(*EVV_AT(const int32_t *,node)&2));
        found=node;
    }
    d->lpta=left_saved;d->rpta=right_saved;
    memcpy(&v->scan_ptr,scan,sizeof scan);v->compared_equal=compared;
    v->fence_count=fences;v->testing=testing;
    return found;
}

static int phone_field(int32_t node,unsigned field)
{
    return node?*(const uint8_t *)delta_record_field(&vstmtbl[4],field,
        TFLDS(EVV_AT(void *,node))):-1;
}
int reloq_elgr61_front_chi(void *state,int32_t right)
{
    int32_t node=neighbor(state,right,0);
    int phone=phone_field(node,0);
    const delta_fielddesc *f=vstmtbl[4].fields;
    if(phone<0||phone>=f->nvalues)return 0;
    const char *name=((const char *const *)f->values)[phone];
    return name&&((name[0]=='e'||name[0]=='i'||name[0]=='y')&&!name[1]);
}
/* Greek uses the Castilian scheduler. Bind its two phone tokens and
 * labial controls by type and ordinal, independent of the state header,
 * alignment padding and the locations of the other variable groups. */
static unsigned char *context_token(delta_state *d,int right)
{
    int32_t **words=EVV_AT(int32_t **,d->word);
    return (unsigned char *)words[right?61:60]-offsetof(delta_token,value);
}

static int32_t context_phone(delta_state *d,int right)
{
    return neighbor(d,EVV_REF(context_token(d,right)),!right);
}

static int32_t *labial_duration(delta_state *d)
{
    return EVV_AT(int32_t **,d->fixed)[20];
}

struct labial_controls {
    int32_t *begin,*end,*transition;
    int16_t *level[7];
};

static struct labial_controls labial_targets(delta_state *d)
{
    int32_t **times=EVV_AT(int32_t **,d->fixed);
    int16_t **levels=EVV_AT(int16_t **,d->shrt);
    return (struct labial_controls){
        times[10],times[11],times[16],
        {levels[448],levels[449],levels[404],levels[413],
         levels[398],levels[399],levels[402]}
    };
}

int reloq_elgr61_v_duration(void *state)
{
    int consonant=phone_field(context_phone(state,0),1)==2 ||
        phone_field(context_phone(state,1),1)==2;
    *labial_duration(state)=consonant?500000:600000;
    return 0;
}
extern int32_t reloq_eses61_span_labial_Fv(void *,int32_t);
int reloq_elgr61_v_targets(void *state,int32_t machine)
{
    int32_t left=context_phone(state,0),right=context_phone(state,1);
    struct labial_controls c=labial_targets(state);
    *c.level[0]=300;
    *c.level[1]=300;
    *c.level[2]=40;
    *c.level[3]=60;
    *c.level[4]=95;
    *c.level[5]=125;
    *c.level[6]=phone_field(right,6)==0?50:45;
    int32_t duration=*labial_duration(state);
    int32_t begin=*c.begin;
    if(duration<=800000)
        *c.transition=begin+(int32_t)((int64_t)duration*4/10);
    else {
        if(phone_field(left,3)==0)*c.transition=begin+400000;
        if(phone_field(right,3)==0)*c.transition=*c.end-400000;
    }
    return reloq_eses61_span_labial_Fv(state,machine);
}
