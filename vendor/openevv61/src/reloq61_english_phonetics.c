#include "reloq61_english_phonetics.h"
#include "reloq61_acoustic_output.h"
#include "reloq61_scalar_state.h"
#include "reloq61_spr_output.h"

/* The US and UK acoustic rule records have the same layout. These are
 * phone positions and the A2F/A3F/A4F targets, respectively. */
enum { PHONE_START=712, NOISE_A2=2934, NOISE_A3=2938, NOISE_A4=2942,
       SCHWA_F2_LEFT=3098, SCHWA_F2_RIGHT=3102,
       SCHWA_F3_LEFT=3106, SCHWA_F3_RIGHT=3110 };
enum { PHONE_SH=16, PHONE_R=23, PHONE_W=26, PHONE_SCHWA=35 };
enum { PHONE_P=2, PHONE_T=4, PHONE_K=7, PHONE_Z=13, PHONE_S=14,
       PHONE_Y=25, PHONE_FRONT_I=27, PHONE_FRONT_A=31,
       PHONE_REDUCED_I=32, PHONE_REDUCED_BACK=37,
       PHONE_TRANSITION=8, TRANSITION_TO_VOICE=2,
       VOICE_STREAM=1034, ASPIRATION_STREAM=1038, FRICATION_STREAM=1042,
       STOP_START=1144, RELEASE_START=1152, RELEASE_END=1160, RELEASE_AH=2978,
       TRACT_FIRST=1, TRACT_FORMANT_LAST=5, TRACT_LAST=10 };

static int16_t short_at(const unsigned char *p,unsigned off)
{int16_t v;memcpy(&v,p+off,sizeof v);return v;}
static void put_short(unsigned char *p,unsigned off,int16_t v)
{memcpy(p+off,&v,sizeof v);}
static int32_t long_at(const unsigned char *p,unsigned off)
{int32_t v;memcpy(&v,p+off,sizeof v);return v;}

void reloq61_english_shr_noise(void *state)
{
    delta_state *d=state;
    if(!d || !d->vars || deltaErrorThrown(d))return;
    unsigned char *p=(unsigned char *)state+DG_BASE;
    if(short_at(p,NOISE_A2)!=60 || short_at(p,NOISE_A3)!=62 ||
       short_at(p,NOISE_A4)!=0)return;
    int32_t at;memcpy(&at,p+PHONE_START,sizeof at);
    struct reloq61_spr_phone first,next;
    if(!reloq61_spr_phone_at(d,at,&first) ||
       reloq61_spr_feature(d,&first,0)!=PHONE_SH ||
       !reloq61_spr_phone_at(d,first.after,&next) ||
       reloq61_spr_feature(d,&next,0)!=PHONE_R)return;
    /* The ordinary /S/ uses its third and fourth frication resonators.
     * Do not change timing, level, formants or the following /r/. */
    put_short(p,NOISE_A2,0);
    put_short(p,NOISE_A4,59);
}

static int32_t previous_phone(delta_state *d,int32_t at)
{
    for(unsigned i=0;at && i<128;++i) {
        int32_t node=vgetsc(d,1,0,at,2);
        if(!node)return 0;
        if(!(*EVV_AT(int32_t *,node)&2))return node;
        if(node==at)return 0;
        at=node;
    }
    return 0;
}

static _Thread_local struct reloq61_english_sr_scope soft_sr;

struct reloq61_english_sr_scope reloq61_english_sr_scope(
    struct reloq61_english_sr_scope next)
{
    struct reloq61_english_sr_scope previous=soft_sr;
    soft_sr=next;
    return previous;
}

void reloq61_english_s_z_r(void *state)
{
    delta_state *d=state;
    if(!d || !d->vars || deltaErrorThrown(d))return;
    unsigned char *p=(unsigned char *)state+DG_BASE;
    struct reloq61_spr_phone current,next;
    if(!reloq61_spr_phone_at(d,long_at(p,PHONE_START),&current) ||
       !reloq61_spr_phone_at(d,current.after,&next))return;
    unsigned phone=reloq61_spr_feature(d,&current,0);
    if((phone!=PHONE_S && phone!=PHONE_Z) ||
       reloq61_spr_feature(d,&next,0)!=PHONE_R)return;
    /* Keep the ordinary upper s/z resonances over the whole fricative.
     * The first r endpoints join them to the native r in the interval filter. */
    const unsigned left[]={3114,3122},right[]={3118,3126};
    const int16_t target[]={4000,4300};
    uint16_t changed=0;
    for(unsigned i=0;i<2;++i) {
        int16_t l=short_at(p,left[i]),r=short_at(p,right[i]);
        if(l>0 && (r==-1 || r>0)) {
            int16_t high=l<target[i]?target[i]:l;
            int16_t original_end=r==-1?l:r;
            if(l!=high || original_end!=high) {
                put_short(p,left[i],high);put_short(p,right[i],high);
                changed|=(uint16_t)(1u<<i);
            }
        }
    }
    if(changed)
        soft_sr=(struct reloq61_english_sr_scope){state,next.node,changed};
    else if(soft_sr.state==state)soft_sr=(struct reloq61_english_sr_scope){0};
}

void reloq61_english_sr_interval(void *state,int16_t stream,int16_t value,
    int32_t *begin,int32_t *end)
{
    (void)value;
    if(soft_sr.state!=state || stream<4 || stream>5)return;
    unsigned bit=(unsigned)(stream-4);
    if(!(soft_sr.streams & (1u<<bit)))return;
    delta_state *d=state;
    unsigned char *p=(unsigned char *)state+DG_BASE;
    struct reloq61_spr_phone current;
    if(!reloq61_spr_phone_at(d,long_at(p,PHONE_START),&current) ||
       current.node!=soft_sr.following_r)return;
    int32_t start=long_at(p,STOP_START)/10000;
    int32_t finish=long_at(p,RELEASE_START)/10000;
    if(start>=0 && finish>start && *begin==start && *end==start) {
        int32_t span=finish-start;
        if(span>10)span=10;
        *begin=*end=start+span;
        soft_sr.streams&=(uint16_t)~(1u<<bit);
    }
}

static _Thread_local struct reloq61_english_sk_scope dry_sk;

struct reloq61_english_sk_scope reloq61_english_sk_scope(
    struct reloq61_english_sk_scope next)
{
    struct reloq61_english_sk_scope previous=dry_sk;
    dry_sk=next;
    return previous;
}

/* Watch the real s at acoustic planning, so a later s in the same word
 * cannot displace this stop. Already aspirated k and other stops keep the
 * original rule path. */
void reloq61_english_sk_watch(void *state)
{
    delta_state *d=state;
    if(dry_sk.state==state)dry_sk=(struct reloq61_english_sk_scope){0};
    if(!d || !d->vars || deltaErrorThrown(d))return;
    unsigned char *p=(unsigned char *)state+DG_BASE;
    struct reloq61_spr_phone s,k,following;
    if(!reloq61_spr_phone_at(d,long_at(p,PHONE_START),&s) ||
       reloq61_spr_feature(d,&s,0)!=PHONE_S ||
       !reloq61_spr_phone_at(d,s.after,&k) ||
       reloq61_spr_feature(d,&k,0)!=PHONE_K ||
       reloq61_spr_feature(d,&k,PHONE_TRANSITION)!=TRANSITION_TO_VOICE ||
       !reloq61_spr_phone_at(d,k.after,&following))return;
    dry_sk=(struct reloq61_english_sk_scope){.state=state,.stop=k.node,
        .following=following.node};
}

void reloq61_english_interval(void *state,int16_t stream,int16_t value,
    int32_t *begin,int32_t *end)
{
    reloq61_english_sr_interval(state,stream,value,begin,end);
    if(!state || dry_sk.state!=state || !begin || !end)return;
    delta_state *d=state;unsigned char *p=(unsigned char *)state+DG_BASE;
    struct reloq61_spr_phone current;
    if(!reloq61_spr_phone_at(d,long_at(p,PHONE_START),&current))return;
    const int16_t fric=short_at(p,FRICATION_STREAM);
    if(current.node==dry_sk.stop) {
        if(dry_sk.closure_valid==2)return;
        int32_t start=long_at(p,STOP_START)/10000;
        int32_t anchor=long_at(p,RELEASE_START)/10000;
        if(start<0 || anchor<=start)return;
        int32_t cut=(anchor-start)/4;
        if(cut>15)cut=15;
        if(cut<1)return;
        dry_sk.start=start;dry_sk.anchor=anchor;dry_sk.cut=cut;
        if(stream>=1 && stream<=5 && *begin==anchor && *end==anchor) {
            *begin=*end=anchor-cut;
        } else if(stream>=6 && stream<=10 && *begin==start && *end==anchor) {
            *end=anchor-cut;
        } else if(stream>=fric && stream<=fric+6) {
            if(!dry_sk.closure_valid && value==0 && *begin==start &&
               *begin<*end && *end<anchor) {
                if(*end-*begin<=cut) {
                    dry_sk.closure_valid=2;dry_sk.cut=0;
                    return;
                }
                dry_sk.closure_begin=*begin;dry_sk.closure_end=*end;
                dry_sk.closure_valid=1;
            }
            if(dry_sk.closure_valid && *begin==dry_sk.closure_begin &&
               *end==dry_sk.closure_end) {
                *end-=cut;
                if(*end<=*begin)*end=*begin+1;
            } else if(dry_sk.closure_valid && *begin==dry_sk.closure_end &&
                      *end==anchor) {
                *begin-=cut;*end-=cut;
            }
        }
    } else if(current.node==dry_sk.following && dry_sk.cut>0) {
        int32_t anchor=dry_sk.anchor;
        if(stream>=1 && stream<=10) {
            unsigned bit=(unsigned)(stream-1);
            if(!(dry_sk.tract_seen&(1u<<bit))) {
                dry_sk.tract_seen|=(uint16_t)(1u<<bit);
                if(*begin>=anchor) {
                    *begin=anchor;
                    if(*end<anchor)*end=anchor;
                }
            }
        } else if(stream>=fric && stream<=fric+6) {
            unsigned bit=(unsigned)(stream-fric);
            if(!(dry_sk.noise_seen&(1u<<bit))) {
                dry_sk.noise_seen|=(uint16_t)(1u<<bit);
                if(value==0 && *begin>anchor)*begin=anchor;
            }
        }
    }
}

void reloq61_english_schwa_timbre(void *state)
{
    delta_state *d=state;
    if(!d || !d->vars || deltaErrorThrown(d))return;
    unsigned char *p=(unsigned char *)state+DG_BASE;
    const int left_missing=short_at(p,SCHWA_F2_LEFT)==-2 &&
        short_at(p,SCHWA_F3_LEFT)==-2;
    const int right_missing=short_at(p,SCHWA_F2_RIGHT)==-2 &&
        short_at(p,SCHWA_F3_RIGHT)==-2;
    if(!left_missing && !right_missing)return;
    int32_t at;memcpy(&at,p+PHONE_START,sizeof at);
    struct reloq61_spr_phone first,next={0,0},previous={0,0};
    if(!reloq61_spr_phone_at(d,at,&first) ||
       reloq61_spr_feature(d,&first,0)!=PHONE_SCHWA)return;
    previous.node=previous_phone(d,at);
    unsigned left=previous.node?reloq61_spr_feature(d,&previous,0):0;
    unsigned right=reloq61_spr_phone_at(d,first.after,&next)?
        reloq61_spr_feature(d,&next,0):0;
    /* The native rule omits both oral targets when two schwas meet. After
     * /w/ this can hold the /w/ resonance through both vowels. Restore the
     * ordinary schwa endpoints at their join, while retaining the native
     * voicing, creak, duration and surrounding consonant transitions. */
    if(left==PHONE_SCHWA && left_missing) {
        int32_t before=*EVV_AT(int32_t *,previous.node)&~3;
        struct reloq61_spr_phone earlier={previous_phone(d,before),0};
        unsigned flank=earlier.node?reloq61_spr_feature(d,&earlier,0):0;
        if(right==PHONE_W || flank==PHONE_W) {
            put_short(p,SCHWA_F2_LEFT,1300);
            put_short(p,SCHWA_F3_LEFT,2450);
        }
    }
    if(right==PHONE_SCHWA && right_missing) {
        struct reloq61_spr_phone later;
        unsigned flank=reloq61_spr_phone_at(d,next.after,&later)?
            reloq61_spr_feature(d,&later,0):0;
        if(left==PHONE_W || flank==PHONE_W) {
            put_short(p,SCHWA_F2_RIGHT,1300);
            put_short(p,SCHWA_F3_RIGHT,2550);
        }
    }
}
