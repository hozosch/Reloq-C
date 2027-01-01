/* Compile the actual allocator, constructor and reset with a bounded
 * test arena. Run this from test_reloq_state_layout.py on Linux. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "delta_lang.c"
#include "eci_deltaglob.c"
#include "eci_deltalife.c"
#include "../vendor/openevv61/lang/elgr61/acoustic_rules_elgr61.c"
#undef malloc
#undef free

unsigned char *evv_arena_base;
size_t evv_arena_size;

void delta_lang_bind_all(void) {}
const delta_language *const delta_languages[]={NULL};

void *evv_arena_alloc(size_t bytes)
{
    assert(!evv_arena_base);
    evv_arena_size=bytes+16;
    evv_arena_base=malloc(evv_arena_size);
    assert(evv_arena_base);
    memset(evv_arena_base,0xa5,evv_arena_size);
    return evv_arena_base+16;
}

void evv_arena_free(void *p)
{
    assert(p==evv_arena_base+16);
    free(evv_arena_base);
    evv_arena_base=NULL;
}

int32_t evv_ref_checked(const void *p)
{
    if(!p)return 0;
    const unsigned char *ptr=p;
    assert(ptr>=evv_arena_base+16 && ptr<evv_arena_base+evv_arena_size);
    return (int32_t)(ptr-evv_arena_base);
}

/* The independent Greek adapter borrows the Castilian variable layout.
 * Assert all addresses consumed by its labial rule using the old control
 * positions as test data only. */
static void check_greek(delta_state *d)
{
    unsigned char *cells=(unsigned char *)d+DG_BASE;
    struct labial_controls c=labial_targets(d);
    const unsigned levels[]={3178,3182,3002,3038,2978,2982,2994};
#define POSITION(ptr, historical) assert((unsigned char *)(ptr)==cells+((historical)-0xb0))
    POSITION(context_token(d,0),884);
    POSITION(context_token(d,1),892);
    POSITION(labial_duration(d),2252);
    POSITION(c.begin,1224);
    POSITION(c.end,1232);
    POSITION(c.transition,1272);
    for(unsigned i=0;i<7;++i)POSITION(c.level[i],levels[i]);
#undef POSITION
}

static void probe(const char *tag,const struct reloq61_layout *shape)
{
    delta_language lang={.layout=shape};
    delta_state *d=delta_lang_alloc(&lang);
    assert(d&&delta_lang_of(d)==&lang);
    assert(bind_variables(d,shape));
    unsigned char *start=(unsigned char *)d+DG_BASE;
    printf("%s %u\n",tag,shape->bytes);
    assert(d->nword==2*shape->words&&d->nshort==2*shape->shorts);
    assert(d->nlong==2*shape->longs&&d->nfixed==2*shape->fixed);
    assert(d->ncompound==2*shape->compounds);
    int32_t **words=EVV_AT(int32_t **,d->word);
    assert(EVV_AT(unsigned char *,d->direct_a)==(unsigned char *)words[1]-4);
    assert(EVV_AT(unsigned char *,d->direct_b)==(unsigned char *)words[2]-4);
    delta_compound *compounds=EVV_AT(delta_compound *,d->compound);
    assert((unsigned char *)(compounds+d->ncompound)==evv_arena_base+evv_arena_size);
    for(int pass=0;pass<2;++pass) {
        initGlobalVars(d);
        if(!strcmp(tag,"eses61"))check_greek(d);
#define CHECK(index, count, type, kind) do { \
    type **items=EVV_AT(type **,d->index); \
    for(int i=0;i<d->count/2;++i) { \
        assert(items[i]==items[i+d->count/2]); \
        unsigned char *cell=(unsigned char *)items[i]-sizeof(type); \
        assert(*(int16_t *)cell==(kind)&&*items[i]==0); \
        if(!pass)printf("%s %td\n",#index,cell-start); \
        *items[i]=123; \
    } \
} while(0)
        CHECK(word,nword,int32_t,DG_WORD);
        CHECK(shrt,nshort,int16_t,DG_SHORT);
        CHECK(lng,nlong,int32_t,DG_LONG);
        CHECK(fixed,nfixed,int32_t,DG_FIXED);
#undef CHECK
        for(int i=0;i<d->ncompound/2;++i) {
            delta_compound *a=compounds+i,*b=a+d->ncompound/2;
            assert(a->at==b->at && a->init==b->init && a->bytes==b->bytes);
            assert(*(int16_t *)a->at==a->init&&*(int16_t *)(a->at+2)==-1);
            for(int j=0;j<a->bytes;++j)assert(!a->at[4+j]);
            if(!pass)printf("compound %td %d %d\n",a->at-start,a->init,a->bytes);
            memset(a->at,0x55,(size_t)a->bytes+4);
        }
    }
    delta_lang_free(d);
    assert(!evv_arena_base);
}

int main(void)
{
#include "check_adapters.inc"
    return 0;
}
