/* Only the synthetic carrier is shared. Different words can request
 * exactly the same private syllables, voices and accent roles. Alignment,
 * timing and playback always use the current reader's original spans.
 * Keep short patterns per serialized reader, across contour switches. */
enum { CARRIER_BEATS=16, CARRIER_BYTES=192*1024 };

struct carrier_key {
    int language,source,voice[8],prediction,questions,declination,smoothing;
    int opening,backness,softness;
    unsigned syllables,words,length;
    struct reloq61_accent accent[CARRIER_BEATS];
    int16_t levels[CARRIER_BEATS];
    uint8_t french[CARRIER_BEATS];
    char score[CARRIER_BEATS*17+32];
};

struct carrier_pattern {
    struct carrier_key key;
    size_t count,bytes;
    /* Synthetic syllable edges followed by guide_sample[count] containing
     * only the donor's pitch in tenths of Hz and its voiced/unvoiced bit. */
    struct beat beat[];
};

struct carrier_store {
    struct carrier_pattern *slot[64];
    size_t bytes;
};

static void destroy_carriers(void *data)
{
    struct carrier_store *store=data;
    for(size_t i=0;i<sizeof store->slot/sizeof store->slot[0];++i)
        free(store->slot[i]);
    free(store);
}

static struct carrier_store *carrier_key(struct carrier_key *k,
    const struct reloq61_request *q,const struct pitch_guide *g,
    struct reloq61_text_options options,const char *score,size_t n)
{
    const struct reloq61_guide *guide=q->guide;
    if(g->syllables>CARRIER_BEATS||guide->words>CARRIER_BEATS||n>sizeof k->score)return NULL;
    struct reloq61_carriers *owner=reloq61_worker_carriers();
    if(!owner)return NULL;
    if(!owner->data) {
        struct carrier_store *store=calloc(1,sizeof *store);
        if(!store)return NULL;
        owner->destroy=destroy_carriers;
        owner->data=store;
    }
    memset(k,0,sizeof *k);
    k->language=q->language;k->source=guide->source_language;
    memcpy(k->voice,q->voice,sizeof k->voice);
    k->prediction=options.phrase_prediction;k->questions=options.original_questions;
    k->declination=(q->language>>16)==6?100:reloq61_pitch_declination_percent();
    k->smoothing=reloq61_pitch_smoothing_enabled();
    struct reloq61_glide_options glide=reloq61_glide_options_current();
    k->opening=glide.opening;k->backness=glide.backness;k->softness=glide.softness;
    k->syllables=g->syllables;k->words=guide->words;k->length=(unsigned)n;
    memcpy(k->accent,g->accent,g->syllables*sizeof *g->accent);
    memcpy(k->levels,guide->levels,guide->words*sizeof *guide->levels);
    if(guide->french_targets)memcpy(k->french,guide->french_targets,guide->words);
    /* Mandarin carries an embedded zero between its two private scores. */
    memcpy(k->score,score,n);
    return owner->data;
}

static int reuse_carrier(struct carrier_store *store,const struct carrier_key *key,
                         struct pitch_guide *g)
{
    for(size_t i=0;i<sizeof store->slot/sizeof store->slot[0]&&store->slot[i];++i) {
        struct carrier_pattern *p=store->slot[i];
        if(memcmp(&p->key,key,sizeof *key))continue;
        if(g->meter.capacity<key->syllables) {
            struct beat *v=realloc(g->meter.beat,key->syllables*sizeof *v);
            if(!v)return 0;
            g->meter.beat=v;g->meter.capacity=key->syllables;
        }
        if(g->capacity<p->count) {
            struct guide_sample *v=realloc(g->samples,p->count*sizeof *v);
            if(!v)return 0;
            g->samples=v;g->capacity=p->count;
        }
        g->meter.count=key->syllables;g->meter.complete=1;g->count=p->count;
        memcpy(g->meter.beat,p->beat,g->meter.count*sizeof *p->beat);
        memcpy(g->samples,p->beat+g->meter.count,p->count*sizeof *g->samples);
        memmove(store->slot+1,store->slot,i*sizeof store->slot[0]);
        store->slot[0]=p;
        return 1;
    }
    return 0;
}

static void remember_carrier(struct carrier_store *store,const struct carrier_key *key,
                             const struct pitch_guide *g)
{
    /* Both lengths are bounded by the planner. A very slow or unusually
     * long score should not displace many short navigation patterns. */
    size_t beats=g->meter.count*sizeof *g->meter.beat,samples=g->count*sizeof *g->samples;
    size_t bytes=sizeof(struct carrier_pattern)+beats+samples;
    if(bytes>CARRIER_BYTES/8)return;
    struct carrier_pattern *p=malloc(bytes);
    if(!p)return;
    memcpy(&p->key,key,sizeof *key);p->count=g->count;p->bytes=bytes;
    memcpy(p->beat,g->meter.beat,beats);
    memcpy(p->beat+g->meter.count,g->samples,samples);
    const size_t capacity=sizeof store->slot/sizeof store->slot[0];
    size_t used=0;
    while(used<capacity&&store->slot[used])++used;
    while(used&&(used==capacity||store->bytes+bytes>CARRIER_BYTES)) {
        struct carrier_pattern *last=store->slot[--used];
        store->slot[used]=NULL;store->bytes-=last->bytes;
        free(last);
    }
    memmove(store->slot+1,store->slot,used*sizeof store->slot[0]);
    store->slot[0]=p;store->bytes+=bytes;
}
