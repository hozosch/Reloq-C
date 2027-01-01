/* Each reader owns its variable cells and lookup indices for the same
 * lifetime. The shared constructor uses one allocation. There is no
 * per-language scan of variable tags at startup. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "delta.h"
#include "delta_rules_c.h"

extern int32_t runtime_new(delta_state *d);
extern void    runtime_delete(delta_state *d);

struct reloq61_cursor {
    unsigned char *cells;
    const struct reloq61_layout *shape;
    size_t used;
    unsigned words, shorts, longs, fixed, compounds;
    int32_t **word, **lng, **numeric;
    int16_t **shrt;
    delta_compound *compound;
    int failed;
};

static unsigned char *reserve_cells(struct reloq61_cursor *s,size_t size,size_t align)
{
    size_t offset=(s->used+align-1)&~(align-1);
    if(offset+size>s->shape->bytes) {
        s->failed=1;
        return NULL;
    }
    s->used=offset+size;
    return s->cells+offset;
}

static void place_wide(struct reloq61_cursor *s,unsigned n,int16_t tag,
                       int32_t **index,unsigned *pos,unsigned limit)
{
    unsigned char *cell=reserve_cells(s,n*8,4);
    if(!cell||*pos+n>limit){s->failed=1;return;}
    for(unsigned i=0;i<n;++i,cell+=8) {
        *(int16_t *)cell=tag;
        index[(*pos)++]=(int32_t *)(cell+4);
    }
}

static void place_word(struct reloq61_cursor *s,unsigned n)
{
    place_wide(s,n,DG_WORD,s->word,&s->words,s->shape->words);
}

static void place_long(struct reloq61_cursor *s,unsigned n)
{
    place_wide(s,n,DG_LONG,s->lng,&s->longs,s->shape->longs);
}

static void place_fixed(struct reloq61_cursor *s,unsigned n)
{
    place_wide(s,n,DG_FIXED,s->numeric,&s->fixed,s->shape->fixed);
}

static void place_short(struct reloq61_cursor *s,unsigned n)
{
    unsigned char *cell=reserve_cells(s,n*4,2);
    if(!cell||s->shorts+n>s->shape->shorts){s->failed=1;return;}
    for(unsigned i=0;i<n;++i,cell+=4) {
        *(int16_t *)cell=DG_SHORT;
        s->shrt[s->shorts++]=(int16_t *)(cell+2);
    }
}

static void place_compound(struct reloq61_cursor *s,int kind,unsigned bytes)
{
    /* The type-6 record contains 32-bit items. Other payloads are
     * halfword aligned, with a final pad byte for odd lengths. */
    unsigned char *cell=reserve_cells(s,4+bytes+(bytes&1),kind==6?4:2);
    if(!cell||s->compounds>=s->shape->compounds){s->failed=1;return;}
    s->compound[s->compounds++]=(delta_compound){cell,kind,(int32_t)bytes};
}

#include "reloq61_state_layout.h"

static int bind_variables(delta_state *d,const struct reloq61_layout *shape)
{
    unsigned char *base=(unsigned char *)d;
    unsigned char *table=base+delta_index_offset(shape);
    struct reloq61_cursor s={.shape=shape,.cells=base+DG_BASE};
    memset(s.cells,0,shape->bytes);
    /* The local indices hold native pointers, including on 64-bit hosts.
     * Only the published references into this allocation use EVV_REF. */
    s.word=(int32_t **)table;
    s.lng=s.word+2*shape->words;
    s.numeric=s.lng+2*shape->longs;
    s.shrt=(int16_t **)(s.numeric+2*shape->fixed);
    s.compound=(delta_compound *)(s.shrt+2*shape->shorts);
    shape->place(&s);
    if(s.failed||s.used!=shape->bytes||s.words!=shape->words||s.words<3||
       s.shorts!=shape->shorts||s.longs!=shape->longs||s.fixed!=shape->fixed||
       s.compounds!=shape->compounds)return 0;

    /* Both halves of each compatibility index name the very same cells.
     * Publish only complete indices, including the two tag addresses. */
    memcpy(s.word+s.words,s.word,s.words*sizeof *s.word);
    memcpy(s.shrt+s.shorts,s.shrt,s.shorts*sizeof *s.shrt);
    memcpy(s.lng+s.longs,s.lng,s.longs*sizeof *s.lng);
    memcpy(s.numeric+s.fixed,s.numeric,s.fixed*sizeof *s.numeric);
    memcpy(s.compound+s.compounds,s.compound,s.compounds*sizeof *s.compound);
    d->nword=2*s.words;d->word=EVV_REF(s.word);
    d->nshort=2*s.shorts;d->shrt=EVV_REF(s.shrt);
    d->nlong=2*s.longs;d->lng=EVV_REF(s.lng);
    d->nfixed=2*s.fixed;d->fixed=EVV_REF(s.numeric);
    d->ncompound=2*s.compounds;d->compound=EVV_REF(s.compound);
    d->direct_a=EVV_REF((unsigned char *)s.word[1]-4);
    d->direct_b=EVV_REF((unsigned char *)s.word[2]-4);
    return 1;
}

delta_state *delta_new(void)
{
    const delta_language *lang=delta_lang_now();
    delta_syms_bind();
    delta_state *d=delta_lang_alloc(lang);
    if(!d)return NULL;
    if(!bind_variables(d,lang->layout)) {
        delta_lang_free(d);
        return NULL;
    }
    lang->link_new(d);
    lang->set_dict_new(d);
    lang->act_dict_new(d);
    if(runtime_new(d)) {
        delta_lang_free(d);
        return NULL;
    }
    return d;
}

void delta_delete(delta_state *d)
{
    if(!d)return;
    const delta_language *lang=delta_lang_of(d);
    const delta_language *previous=delta_lang_set(lang);
    lang->link_delete(d);
    lang->set_dict_delete(d);
    lang->act_dict_delete(d);
    runtime_delete(d);
    delta_lang_free(d);
    delta_lang_set(previous);
}
