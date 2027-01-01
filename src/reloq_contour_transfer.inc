/* A metrical phrase contains timing, prominence, word boundaries and a
 * punctuation class. The melody planner receives no spelling, dictionary,
 * host callbacks, language commands or output buffer from the reader. */
/* Bound both the retained phrase and the duration of a guide. An
 * oversize or unalignable phrase keeps the original F0 track. */
enum { METER_LIMIT=256, GUIDE_MAX_MS=180000 };
struct beat {
    int64_t from,to,center,vowel_start,vowel_end,voiced_start,voiced_end;
    int64_t pitch_start,pitch_end;
    unsigned char word,inflection,frication,onset_tail,onset_noise;
    struct reloq61_accent accent;
};
/* Only the contour calculation uses these windows. The phoneme,
 * index and PCM clocks all belong to the uninterrupted reader. */
enum { OPENING_BEATS=12, SCORE_BUDGET=880, JOIN_MS=160 };
struct meter {
    struct beat *beat;
    unsigned count,capacity;
    int mark,repetitions,complete,overflow,aligned;
    int64_t play_from;
    unsigned score_bytes;
    int continuation,more;
    struct meter *next;
};
struct pitch_anchor { int64_t tick,at; };
struct guide_sample { int16_t f0; unsigned char voiced; };
struct pitch_point { float f0,at,native; };
struct pitch_guide {
    struct pitch_point *track;
    size_t length,cursor,track_capacity;
    struct meter meter;
    struct reloq61_accent accent[METER_LIMIT];
    unsigned syllables;
    uint8_t french_targets[METER_LIMIT];
    struct guide_sample *samples;
    size_t count,capacity;
    int language,failed;
    unsigned segment,anchors;
    struct pitch_anchor anchor[METER_LIMIT*6+1];
};
struct contour_transfer {
    struct meter *first,*last;
    struct pitch_guide guide;
    int64_t offset;
    int previous,failed,initial_contour;
    int overlap_language;
    unsigned overlap_size;
    float overlap[JOIN_MS];
};

/* Allow a consonant before and after the vowel, a possible liquid,
 * and the word delimiters. The reader can fit many more monosyllables
 * than the phonetic carrier can. Keep space for the next whole word. */
static unsigned score_bytes(const struct beat *b,const struct beat *prev)
{
    int cluster=b->onset_tail&&b->vowel_start>b->from;
    int initial=b->vowel_start>b->from||b->vowel_start==b->vowel_end;
    int inflection=b->word&&prev&&b->inflection!=prev->inflection;
    return 3+initial+cluster+(b->vowel_end<b->to)+4*b->word+7*inflection;
}

static int beat_append(struct meter *m,int64_t from,int64_t to,const struct reloq61_beat *b)
{
    if(m->count>=METER_LIMIT){m->overflow=1;return 0;}
    if(m->count==m->capacity) {
        unsigned n=m->capacity?m->capacity*2:16;
        struct beat *next=realloc(m->beat,n*sizeof *next);
        if(!next)return -1;
        m->beat=next;m->capacity=n;
    }
    int64_t center=from+(to-from)/2;
    int64_t vowel_start=center,vowel_end=center;
    if(b->nucleus_from>=0&&b->nucleus_to>b->nucleus_from&&b->nucleus_to<=to-from) {
        vowel_start=from+b->nucleus_from;
        vowel_end=from+b->nucleus_to;
        center=vowel_start+(vowel_end-vowel_start)/2;
    }
    if(m->count&&from<m->beat[m->count-1].to)m->overflow=1;
    m->beat[m->count++]=(struct beat){.from=from,.to=to,.center=center,
        .vowel_start=vowel_start,.vowel_end=vowel_end,
        .pitch_start=from+b->pitch_from,.pitch_end=from+b->pitch_to,
        .voiced_start=from,.voiced_end=to>from?to-1:from,
        .word=b->word!=0,.onset_tail=b->onset_tail,.inflection=b->inflection,.accent=b->accent};
    return 0;
}

static void drop_meter(struct contour_transfer *s)
{
    struct meter *m=s->first;
    s->first=m->next;
    if(!s->first)s->last=NULL;
    free(m->beat);free(m);
    s->guide.language=0;
}

static void free_transfer(struct contour_transfer *s)
{
    if(!s)return;
    while(s->first)drop_meter(s);
    free(s->guide.meter.beat);free(s->guide.samples);free(s->guide.track);free(s);
}

/* The guide can split a long phonetic score into a different number
 * of phrases from the reader. Limit the score at a word boundary. Keep
 * complete words on both sides of the handover, so that neither a
 * synthetic final fall nor an initial reset is played at the join.
 * For the first window only, start the next calculation at the original
 * phrase origin. This keeps the normal pitch decline and final accent
 * of the entire phrase once the first few hundred ms have been sent. */
static struct meter *continue_meter(struct contour_transfer *s,struct meter *m)
{
    /* Mandarin assigns tones from the length of the complete English
     * run. Keep that analysis intact for every score that fits. */
    int mandarin=(s->initial_contour>>16)==6;
    int opening=!m->continuation&&m->play_from<250&&!mandarin;
    if(m->overflow||m->count<OPENING_BEATS)return m;
    if(m->score_bytes<SCORE_BUDGET&&(!mandarin||m->count<100)) {
        if(!opening||m->beat[m->count-1].accent.word>=2)return m;
    } else opening=0;
    unsigned join=m->count,words=0;
    do {
        --join;
        if(!m->beat[join].word)continue;
        ++words;
        if(words>=2&&m->count-join>=6&&
           m->beat[m->count-1].to-m->beat[join].from>=JOIN_MS+100)break;
    } while(join);
    if(!join||m->beat[join].from-m->play_from<250)return m;
    if(opening) {
        /* Send enough speech to cover a second calculation, then
         * resume the full phrase at the earliest word boundary. */
        for(unsigned i=1;i<join;++i)
            if(m->beat[i].word&&m->beat[i].from-m->play_from>=300){join=i;break;}
    }
    unsigned left=0;
    if(!opening) {
        if(join<10)return m;
        left=join-10;
        while(left&&!m->beat[left].word)--left;
        if(!left)return m;
    }
    struct meter *next=calloc(1,sizeof *next);
    if(!next)return m;
    unsigned n=m->count-left;
    next->beat=malloc(n*sizeof *next->beat);
    if(!next->beat){free(next);return m;}
    memcpy(next->beat,m->beat+left,n*sizeof *next->beat);
    next->capacity=next->count=n;
    for(unsigned i=0;i<n;++i)
        next->score_bytes+=score_bytes(next->beat+i,i?next->beat+i-1:NULL);
    next->play_from=m->beat[join].from;
    next->mark=m->mark;next->repetitions=m->repetitions;
    next->continuation=1;
    m->complete=m->more=1;
    s->last=m->next=next;
    return next;
}

static void observe_meter(void *context,const struct reloq61_beat *b)
{
    int from=b->from,to=b->to;
    struct contour_transfer *s=context;
    if(s->failed)return;
    struct meter *m=s->last;
    if(b->initial||!m||m->complete) {
        /* A new sentence can restart the local acoustic clock. A comma
         * keeps the clock running across two separate melodic phrases. */
        if(from<s->previous)s->offset=b->ticks;
        if(m)m->complete=1;
        m=calloc(1,sizeof *m);
        if(!m){s->failed=1;return;}
        if(s->last)s->last->next=m;
        else s->first=m;
        s->last=m;m->mark=b->mark;m->repetitions=b->repetitions;
        m->play_from=s->offset+from;
    } else if(b->word&&!b->final) {
        m=continue_meter(s,m);
    }
    s->previous=to;
    unsigned before=m->count;
    if(from<0||to<from||beat_append(m,s->offset+from,s->offset+to,b))s->failed=1;
    if(m->count>before)m->score_bytes+=score_bytes(m->beat+before,before?m->beat+before-1:NULL);
    m->complete=b->final;
}

static int64_t contour_ready(const struct contour_transfer *s,int64_t limit)
{
    if(s->failed)return limit;
    /* A following phrase can be announced before the last consonant of
     * the previous one has been scheduled. Wait for its voicing track. */
    for(const struct meter *m=s->first;m;m=m->next) {
        if(!m->count||m->overflow)continue;
        if(m->play_from>=limit)break;
        if(!m->complete||m->beat[m->count-1].to>limit)return m->play_from;
    }
    return limit;
}

/* The initial accent of French words with three or more syllables
 * belongs at the start, even if the reader stresses the penultimate
 * or final syllable. Keep the primary target at the end of the word.
 * Only change the guide. The reader keeps its own duration and vowels. */
static void french_word(struct pitch_guide *g,const struct meter *m,unsigned start,unsigned last)
{
    if(start==last||m->beat[last].voiced_end<=m->beat[last].voiced_start)return;
    unsigned at=start;
    while(at<=last&&g->accent[at].stress!=1)++at;
    if(at>last)return;
    const struct reloq61_accent *a=g->accent+at;
    if(a->within_word!=2||a->word!=g->accent[last].word||
       (a->syllable!=0&&a->syllable!=2))return;
    int role=a->syllable;
    int early=last-start>=2&&m->beat[start].voiced_end>m->beat[start].voiced_start;
    for(unsigned j=start;j<last;++j) {
        g->accent[j].stress=j==start&&early?2:0;
        g->accent[j].syllable=0;
        g->accent[j].within_word=j+1==last?1:0;
    }
    g->accent[last].stress=1;
    g->accent[last].syllable=role;
    g->accent[last].within_word=2;
}

/* Only join words that the reader has already placed after its
 * nucleus (role 4). A particle such as German "aus" can retain its
 * own vowel stress at level zero. Its phrase prominence is still
 * weak. Keep positive levels and inline inflection changes separate. */
static unsigned weak_tail(const struct pitch_guide *g,const struct meter *m,int source)
{
    unsigned first=m->count;
    while(first&&g->accent[first-1].word==4)--first;
    if(!first||first==m->count||!m->beat[first].word||
       g->accent[first-1].word!=2)return m->count;
    int nuclear=(source>>16)==1?5:2;
    if(g->accent[first-1].level>nuclear)return m->count;
    for(unsigned i=first;i<m->count;++i) {
        const struct reloq61_accent *a=g->accent+i;
        if(a->level>0||a->effective>0||
           m->beat[i].inflection!=m->beat[first-1].inflection)return m->count;
    }
    return first;
}

/* French gives the phrase ending to the last pronounced syllable
 * of the entire group. Retain the reader's accent as an earlier
 * rise in statements. Leave room for the final rise in questions. */
static void french_tail(struct pitch_guide *g,const struct meter *m,int source,unsigned tail)
{
    unsigned first=tail-1,last=m->count-1;
    while(first&&!m->beat[first].word)--first;
    while(last&&!m->beat[last].word)--last;
    int english=(source>>16)==1;
    int earlier=m->mark=='?'?0:english?3:1;
    for(unsigned i=first;i<m->count;++i) {
        struct reloq61_accent *a=g->accent+i;
        a->word=i<last?0:2;
        a->syllable=i+1==m->count?2:0;
        if(i<tail)a->level=a->effective=earlier;
        else if(i<last)a->stress=a->within_word=0;
        else {
            a->stress=i+1==m->count;
            a->within_word=a->stress?2:i+2==m->count?1:0;
            a->level=a->effective=english?5:2;
        }
    }
}

static unsigned guide_accents(struct pitch_guide *g,const struct meter *m,int source)
{
    g->syllables=m->count;
    for(unsigned i=0;i<m->count;++i)g->accent[i]=m->beat[i].accent;
    unsigned family=g->language>>16;
    if(family!=3&&family!=7)return m->count;
    /* A French planner lowers the entire opening if its score has no
     * nuclear word. Place that role in the unused lookahead, leaving
     * real word accents and the final phrase unchanged. */
    if(m->more&&family==3) {
        unsigned i=m->count;
        do {
            struct reloq61_accent *a=g->accent+--i;
            a->word=2;
            a->level=a->effective=(source>>16)==1?5:2;
            a->syllable=i+1==m->count?2:0;
        } while(i&&!m->beat[i].word);
    }
    unsigned tail=weak_tail(g,m,source);
    if(family==7) {
        /* Portuguese places the turn on the stressed syllable of
         * its last accent group. Plan the attached words as unstressed
         * syllables of that word, keeping their own timing and roles. */
        for(unsigned i=tail;i<m->count;++i)g->accent[i].stress=0;
        return tail;
    }
    if(tail<m->count&&(source>>16)!=3)french_tail(g,m,source,tail);

    /* English level 1 is weak. In the other families it is ordinary.
     * Two adjacent prenuclear peaks leave no syllable for a return
     * to baseline. Keep the one nearer the end of the group. */
    unsigned words=1;
    for(unsigned i=1;i<m->count;++i)if(m->beat[i].word)++words;
    unsigned next=m->count+1,nucleus=m->count;
    int has_rise=0;
    int ordinary=(source>>16)==1?3:1;
    int cross=(source>>16)!=3;
    for(unsigned end=m->count;end;) {
        unsigned start=end-1;
        while(start&&!m->beat[start].word)--start;
        const struct reloq61_accent *a=g->accent+start;
        unsigned flags=a->word==2?RELOQ61_FR_NUCLEAR:0;
        if(a->level>=ordinary&&a->effective>=ordinary) {
            if(a->word==2&&end==m->count&&end-start>=3)nucleus=words-1;
            if(cross)french_word(g,m,start,end-1);
            for(unsigned i=start;i<end;++i) {
                if(g->accent[i].stress==2)flags|=RELOQ61_FR_INITIAL;
                if(g->accent[i].stress==1&&a->word==0&&
                   (i+1<next||!cross)) {
                    flags|=RELOQ61_FR_RISE;
                    has_rise=1;
                    next=i;
                }
            }
        } else if(cross&&a->word==0) {
            /* The reader can mark stress within a weak word such as
             * "una". Keep its syllables out of the pitch targets. */
            for(unsigned i=start;i<end;++i) {
                g->accent[i].stress=0;
                g->accent[i].within_word=0;
            }
        }
        g->french_targets[--words]=(uint8_t)flags;
        end=start;
    }
    /* A long final word after a rise in a French statement has a
     * falling tail. With the carrier's isolated-word tone the pitch
     * would peak again just before the last syllable. Select the high
     * word tone explicitly while keeping the nuclear syllable role.
     * Canadian French uses that tone for a different ending. */
    if(cross&&g->language==0x30000&&has_rise&&nucleus<m->count&&
       m->mark=='.'&&m->repetitions==1) {
        g->french_targets[nucleus] &= ~RELOQ61_FR_NUCLEAR;
        g->french_targets[nucleus] |= RELOQ61_FR_RISE;
    }
    return m->count;
}

static const struct reloq61_accent *guide_accent(void *context)
{
    struct pitch_guide *g=context;
    if(g->failed||g->meter.complete||g->meter.count>=g->syllables)return NULL;
    return g->accent+g->meter.count;
}

static void guide_syllable(void *context,const struct reloq61_beat *b)
{
    struct pitch_guide *g=context;
    if(g->meter.complete||g->failed)return;
    if(b->from<0||b->to<b->from||beat_append(&g->meter,b->from,b->to,b))g->failed=1;
    g->meter.complete=b->final;
}

static int guide_span(void *context,int32_t from,int32_t to,
                      const struct reloq61_curve curves[62],int32_t volume)
{
    (void)volume;
    struct pitch_guide *g=context;
    if(g->failed||to<=from||from<0||to>GUIDE_MAX_MS)return 1;
    size_t n=g->count+(size_t)(to-from);
    if(n>GUIDE_MAX_MS)return 1;
    if(n>g->capacity) {
        size_t size=n+n/2+128;
        struct guide_sample *next=realloc(g->samples,size*sizeof *next);
        if(!next)return 1;
        g->samples=next;g->capacity=size;
    }
    for(int32_t i=from;i<to;++i)
        g->samples[g->count++]=(struct guide_sample){
            (int16_t)curve_value(curves+1,i),curve_value(curves+2,i)>0};
    return 0;
}

static int guide_frame(void *context,const int32_t frame[62],int32_t volume)
{
    struct reloq61_curve curves[62]={{0}};
    curves[1].val_l=curves[1].val_r=frame[1];
    curves[2].val_l=curves[2].val_r=frame[2];
    return guide_span(context,0,frame[0],curves,volume);
}

/* Keep the syllable structure without giving the planner any source
 * phones. A silent onset, a voiced onset and a vowel alone do not place
 * the pitch peak at the same point. A voiced coda can carry a tail.
 * One marked CCVC word takes at most ten bytes including its space
 * and at most seven more for a change in expressive range. */
static void plan_guide(struct rule_plan *s,const struct meter *m,int language,int shaped)
{
    struct pitch_guide *g=&s->transfer->guide;
    g->meter.count=g->meter.overflow=g->meter.complete=0;
    g->language=language;g->segment=0;g->count=0;g->failed=0;
    unsigned separate=guide_accents(g,m,s->language);
    int16_t levels[METER_LIMIT];
    struct reloq61_guide guide={.accent=guide_accent,.levels=levels,.source_language=s->language};
    char score[METER_LIMIT*17+32];size_t n=0;
    int family=language>>16;
    int french=family==3,italian=family==5,mandarin=family==6;
    if(french)guide.french_targets=g->french_targets;
    int inflection=m->beat[0].inflection;
    for(unsigned i=0;i<m->count;++i) {
        const struct beat *b=m->beat+i;
        if(!i||(b->word&&i<separate)) {
            levels[guide.words++]=g->accent[i].level;
            if(i) {
                if(!italian)score[n++]=']';
                score[n++]=' ';
            }
            if(!mandarin&&b->inflection!=inflection&&b->inflection<=100) {
                inflection=b->inflection;
                int written=snprintf(score+n,sizeof score-n,"`vf%d ",inflection);
                if(written<0||(size_t)written>=sizeof score-n){g->failed=1;return;}
                n+=(size_t)written;
            }
            if(!italian){score[n++]='`';score[n++]='[';}
        }
        char initial='m',liquid=0,final=0;
        if(shaped&&b->vowel_start<b->vowel_end) {
            if(b->vowel_start==b->from)initial=0;
            else if(b->voiced_start>b->from) {
                /* A closure followed by a voiced consonant needs a
                 * place for the tone to move before the vowel. */
                if(b->onset_tail&&b->voiced_start<b->vowel_start) {
                    initial='p';
                    liquid=b->onset_tail==RELOQ61_RHOTIC_TAIL?'r':'l';
                } else initial=mandarin&&b->onset_noise?'f':'t';
            }
            /* Mandarin uses the English consonants to place the
             * transition between successive foreign word tones. */
            if(b->vowel_end<b->to) {
                int sustained=b->voiced_end+1==b->to&&!(mandarin&&b->frication);
                final=sustained?'n':b->frication?'s':'t';
            }
        }
        /* Italian uses a Latin-1 grave and separates adjacent vowels.
         * French marks the vowel. Spanish has no secondary digit. */
        int strength=g->accent[i].stress;
        /* French needs a stress marker to parse a polysyllable.
         * Supply it only in the temporary score. The meter retains
         * the reader's weak word, with no phrase accent. */
        if(french&&(s->language>>16)!=3&&!strength&&i&&!b->word&&
           (i+1==m->count||m->beat[i+1].word)) {
            unsigned j=i;
            while(j&&!m->beat[j].word&&!g->accent[j].stress)--j;
            if(!g->accent[j].stress)strength=1;
        }
        char stress=strength==1?'1':(strength==2&&family!=2?'2':'0');
        if(italian) {
            if(!initial&&!b->word)initial='m';
        } else {
            score[n++]='.';
            if(!french)score[n++]=stress;
        }
        if(initial)score[n++]=initial;
        if(liquid)score[n++]=liquid;
        if(french)score[n++]=stress;
        score[n++]=italian&&strength==1?(char)0xe0:'a';
        if(final)score[n++]=final;
    }
    if(!italian)score[n++]=']';
    const char *text=score;
    if(mandarin) {
        /* Ask Mandarin to plan an English run. The single Latin word
         * opens the bank, whose two English passes use the private
         * carrier. Only Mandarin sees the phrase punctuation. */
        guide.english_score=score;
        score[n++]=0;
        text=score+n;
        static const char carrier[]="hello";
        memcpy(score+n,carrier,sizeof carrier-1);n+=sizeof carrier-1;
    }
    if(m->mark==')') {
        /* At the end of the input a bare ')' is discarded. A separate
         * stop lets each planner give the preceding word its own closing
         * tone without adding another syllable to the private score. */
        memcpy(score+n,") .",3);n+=3;
    } else {
        for(int i=0;i<m->repetitions;++i)score[n++]=(char)m->mark;
    }
    score[n]=0;
    struct reloq61_request q={.text=text,.language=language,.annotations=1,
        .context=g,.frame=guide_frame,.span=guide_span,
        .syllable=guide_syllable,.syllable_context=g,.guide=&guide};
    memcpy(q.voice,s->base_voice,sizeof q.voice);
    if(m->beat[0].inflection<=100)q.voice[3]=m->beat[0].inflection;
    q.voice[7]=100;
    struct reloq61_text_options options=reloq61_text_options_current();
    options.dictionary_disabled=1;
    struct reloq61_result result={0};
    void *owner=reloq61_worker_contour_scope(language);
    struct reloq61_text_options previous=reloq61_text_options_scope(options);
    /* Mandarin uses the fall within a tone even for English syllables.
     * Give its guide the same unrestricted contour as a Mandarin reader,
     * without changing the saved limit or the surrounding language run. */
    int saved_limit=mandarin?reloq61_pitch_declination_scope(100):0;
    int status=reloq61_generate_with_pauses(&q,&result,0,NULL,NULL);
    if(mandarin)reloq61_pitch_declination_scope(saved_limit);
    reloq61_text_options_scope(previous);
    reloq61_worker_scope(owner);
    if(status||result.error||result.unsupported||!g->count||g->meter.overflow||
       g->meter.count!=m->count)g->failed=1;
    if(g->failed)return;
    for(unsigned i=0;i<m->count;++i) {
        struct beat *b=g->meter.beat+i;
        if((uint64_t)b->voiced_end>=g->count)continue;
        for(int64_t j=b->center;j>b->from;)
            if(!g->samples[--j].voiced){b->voiced_start=j+1;break;}
        for(int64_t j=b->voiced_end;j>=b->center;--j)
            if(g->samples[j].voiced){b->voiced_end=j;break;}
    }
}

/* Scan the original voicing track within a half-open interval.
 * A stop may occupy most of the onset or coda of the syllable. */
static int64_t last_voicing_tick(const struct rule_span *spans,size_t count,
                                 int64_t left,int64_t right,int voiced,unsigned char *frication)
{
    while(count) {
        const struct rule_span *span=spans+--count;
        int64_t end=span->tick+span->to-span->from;
        if(end<=left)break;
        int64_t from=span->tick>left?span->tick:left;
        if(end>right)end=right;
        while(end>from) {
            --end;
            int32_t at=span->from+(int32_t)(end-span->tick);
            if((curve_value(span->curve+2,at)>0)==voiced) {
                if(frication)*frication=curve_value(span->curve+8,at)>0;
                return end;
            }
        }
    }
    return -1;
}

/* A stream can retain earlier phrases until the last pending span
 * has played. Find the first span intersecting or following this one.
 * Span times are assigned in order as the reader appends them. */
static size_t first_contour_span(const struct rule_plan *s,int64_t tick)
{
    size_t lo=0,hi=s->count;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        const struct rule_span *v=s->spans+mid;
        if(v->tick+v->to-v->from<=tick)lo=mid+1;
        else hi=mid;
    }
    return lo;
}

static void align_voicing(const struct rule_plan *s,struct meter *m)
{
    size_t i=m->count?first_contour_span(s,m->beat[0].from):0;
    for(unsigned n=0;n<m->count;++n) {
        struct beat *b=m->beat+n;
        while(i<s->count&&s->spans[i].tick<b->to)++i;
        /* Ignore a voiced release before a silent closure. */
        int64_t stop=last_voicing_tick(s->spans,i,b->from,b->center,0,&b->onset_noise);
        if(stop>=0)b->voiced_start=stop+1;
        int64_t last=last_voicing_tick(s->spans,i,b->center,b->to,1,&b->frication);
        if(last>=0)b->voiced_end=last;
    }
    m->aligned=1;
}

/* Some reduced vowels have only a few steady frames. If a matching
 * half vowel would be compressed more than fourfold, let its pitch
 * movement extend into the transition instead of pinning that edge.
 * The ratio works at different speaking rates. */
static int vowel_edge_fits(int64_t voice,int64_t guide)
{
    return 4*voice>=guide;
}

/* Match onsets and open vowel edges as well as vowel centers. Otherwise
 * a long transition can take part of the preceding vowel's pitch curve.
 * Keep the stressed attacks and the last voiced frame before a closure. */
static void align_anchors(struct pitch_guide *g,const struct meter *m)
{
    g->anchors=0;
    g->anchor[g->anchors++]=(struct pitch_anchor){m->beat[0].from,g->meter.beat[0].from};
    for(unsigned i=0;i<m->count;++i) {
        const struct beat *b=m->beat+i,*d=g->meter.beat+i;
        /* The pitch movement starts in the acoustic transition into
         * a vowel. Its end may be in the gap before the next syllable.
         * Use both edges together, leaving shortened or overlapping
         * movements to the vowel alignment below. */
        int more=i+1<m->count;
        int64_t stop=more?b[1].from:b->to,guide_stop=more?d[1].from:d->to;
        if(b->pitch_start>=b->from&&b->pitch_start<b->pitch_end&&b->pitch_end<=stop&&
           d->pitch_start>=d->from&&d->pitch_start<d->pitch_end&&d->pitch_end<=guide_stop&&
           (b->pitch_start==b->from)==(d->pitch_start==d->from)&&
           (!more||(b->pitch_end==stop)==(d->pitch_end==guide_stop))&&
           vowel_edge_fits(b->pitch_end-b->pitch_start,d->pitch_end-d->pitch_start)) {
            if(b->from>g->anchor[g->anchors-1].tick)
                g->anchor[g->anchors++]=(struct pitch_anchor){b->from,d->from};
            if(b->pitch_start>b->from)
                g->anchor[g->anchors++]=(struct pitch_anchor){b->pitch_start,d->pitch_start};
            g->anchor[g->anchors++]=(struct pitch_anchor){b->pitch_end,d->pitch_end};
            if(b->voiced_end+1<b->to&&b->voiced_end>b->pitch_end&&d->voiced_end>=d->pitch_end)
                g->anchor[g->anchors++]=(struct pitch_anchor){b->voiced_end,d->voiced_end};
            continue;
        }
        int gap=b->voiced_start>b->from||(i&&b->from>m->beat[i-1].voiced_end+1);
        int onset=b->vowel_start>b->from&&d->vowel_start>d->from;
        int open_start=b->vowel_start==b->from&&d->vowel_start==d->from&&
            vowel_edge_fits(b->center-b->from,d->center-d->from);
        if((onset||open_start||(gap&&b->accent.stress==1))&&b->from>g->anchor[g->anchors-1].tick)
            g->anchor[g->anchors++]=(struct pitch_anchor){b->from,d->from};
        if(b->voiced_start>b->from&&b->voiced_start<b->vowel_start&&
           d->voiced_start>d->from&&d->voiced_start<d->vowel_start)
            g->anchor[g->anchors++]=(struct pitch_anchor){b->voiced_start,d->voiced_start};
        if(onset&&b->vowel_start<b->center&&d->vowel_start<d->center)
            g->anchor[g->anchors++]=(struct pitch_anchor){b->vowel_start,d->vowel_start};
        /* With a voiced coda the tone spans the whole syllable rhyme.
         * Pinning the vowel center and end separately delays the fall
         * when the reading voice spends more of that time on the vowel.
         * Keep the center as a fallback if the left edges did not match. */
        const struct pitch_anchor *left=g->anchor+g->anchors-1;
        int whole_rhyme=b->vowel_end<b->voiced_end&&d->vowel_end<d->voiced_end&&
            left->tick==b->vowel_start&&left->at==d->vowel_start;
        if(!whole_rhyme) {
            if(b->center>g->anchor[g->anchors-1].tick&&b->center<b->voiced_end)
                g->anchor[g->anchors++]=(struct pitch_anchor){b->center,d->center};
            if(b->vowel_end>b->center&&b->vowel_end<b->voiced_end&&
               d->vowel_end>d->center&&d->vowel_end<d->voiced_end)
                g->anchor[g->anchors++]=(struct pitch_anchor){b->vowel_end,d->vowel_end};
        }
        int open_end=b->vowel_end==b->to&&d->vowel_end==d->to&&
            vowel_edge_fits(b->voiced_end-b->center,d->voiced_end-d->center);
        if(i+1==m->count||b->voiced_end+1<b->to||d->vowel_end<d->voiced_end||
           (open_end&&b->voiced_end>g->anchor[g->anchors-1].tick))
            g->anchor[g->anchors++]=(struct pitch_anchor){b->voiced_end,d->voiced_end};
    }
}

static float aligned_pitch(struct pitch_guide *g,int64_t tick,float original)
{
    unsigned last=g->anchors-1;
    if(tick>g->anchor[last].tick)tick=g->anchor[last].tick;
    while(g->segment+1<last&&tick>=g->anchor[g->segment+1].tick)++g->segment;
    const struct pitch_anchor *a=g->anchor+g->segment,*b=a+1;
    int64_t duration=b->tick-a->tick;
    int64_t offset=(tick-a->tick)*(b->at-a->at);
    int64_t at=duration>0?a->at+offset/duration:b->at;
    if(at<0||(uint64_t)at>=g->count||g->samples[at].f0<=0)return original;
    float pitch=g->samples[at].f0;
    if(duration>0&&(uint64_t)(at+1)<g->count&&g->samples[at+1].f0>0)
        pitch+=(g->samples[at+1].f0-pitch)*(float)(offset%duration)/(float)duration;
    return pitch;
}

static double semitone_distance(double a,double b)
{
    /* Approximate the absolute value of 12 log2(b/a) locally. */
    return 34.625*fabs(b-a)/(a+b);
}

static double pitch_step(const struct pitch_point *p)
{
    return semitone_distance(p[0].f0,p[1].f0);
}

/* The reading voice and the donor can put a peak on the same
 * transition but use different pitch ranges. Compare where each
 * sample lies within its own movement, then measure the reading
 * rhythm at the donor's range. This affects the clock alone. */
static double reference_rate(const struct pitch_point *p,size_t n)
{
    double low=p->f0,high=low,base=p->native,top=base;
    for(size_t i=1;i<n;++i) {
        if(p[i].f0<low)low=p[i].f0;
        if(p[i].f0>high)high=p[i].f0;
        if(p[i].native<base)base=p[i].native;
        if(p[i].native>top)top=p[i].native;
    }
    if(base<=0||top==base||high==low)return 0;
    double span=high-low,factor=span/(top-base);
    /* Avoid turning tiny variations on a nearly level syllable into
     * an arbitrarily fast reference movement. */
    if(factor>2)factor=2;
    double squares=0,previous=0,fastest=0;
    for(size_t i=0;i<n;++i) {
        double f=low+(p[i].native-base)*factor;
        double diff=f-p[i].f0;
        squares+=diff*diff;
        if(i) {
            double step=semitone_distance(previous,f);
            if(step>fastest)fastest=step;
        }
        previous=f;
    }
    /* Average over the run so a small lead-in from the previous
     * syllable cannot move a matching peak. Taper the allowance
     * between 1/16 and 1/8 of the borrowed pitch excursion. */
    double error=sqrt(squares/n)/span;
    if(error>=0.125)return 0;
    if(error>0.0625)fastest*=2-16*error;
    return fastest;
}

/* For short vowels the time to the center can be much smaller than the
 * time after it. Use both sides of the vowel for a rapid pitch movement,
 * keeping the pitch targets in order and both voiced edges in place. */
static void retime_voicing(struct pitch_point *p,size_t n,double rate)
{
    if(n<3)return;
    double total=0,peak=0;
    for(size_t i=1;i<n;++i) {
        double step=pitch_step(p+i-1);
        total+=step;
        if(step>peak)peak=step;
    }
    /* At normal speed leave slopes below one semitone per 10 ms
     * alone. Reserve one fifth of the time for the original rhythm
     * even if the full movement has to fit a very short vowel. */
    const double base=0.2,end=n-1;
    double scale=8*rate;
    if(base+scale*peak<=1)return;
    double native=reference_rate(p,n);
    if(peak<=native)return;
    if(scale*native>1-base)scale=(1-base)/native;
    if(scale*total>(1-base)*end)scale=(1-base)*end/total;
    /* Find how late a target would have to move if it could only take
     * time from its right, then how early if only from its left. Split
     * the displacement unless a voiced edge leaves room on one side. */
    double start=p[0].at,late=0;
    for(size_t i=1;i<n-1;++i) {
        late+=base+scale*pitch_step(p+i-1);
        if(late<i)late=i;
        p[i].at=(float)late;
    }
    double early=end,right=end,left=base*end+scale*total;
    for(size_t i=n-2;i>0;--i) {
        double step=base+scale*pitch_step(p+i);
        left-=step;right-=step;early-=step;
        if(early>i)early=i;
        double at=0.5*(p[i].at+early);
        if(at<left)at=left;
        if(at>right)at=right;
        p[i].at=(float)(start+at);
    }
}

/* Only adjust simple rises with matching turns. A voiced consonant
 * inside a cluster already has its own anchors. */
static void align_word_rise(struct pitch_point *p,size_t n,int64_t start,const struct beat *b)
{
    if(!b->word||b->accent.stress!=1||b->onset_tail||b->vowel_start<=b->from||
       b->from<start||b->voiced_start<b->from||b->voiced_end<=b->voiced_start||
       (uint64_t)(b->voiced_end-start)>=n)return;
    size_t from=(size_t)(b->from-start),on=(size_t)(b->voiced_start-start);
    size_t end=(size_t)(b->voiced_end-start),host=on,peak=on;
    for(size_t i=from;i<=end;++i) {
        if(p[i].f0<=0||p[i].native<=0)return;
        if(i<on)continue;
        if(p[i].native>p[host].native)host=i;
        if(p[i].f0>p[peak].f0)peak=i;
    }
    /* Both turns must fall inside the voiced run and agree to within
     * a quarter of its duration. Ignore less than 0.4 Hz of fall.
     * Allow a factor of two in accent size, as in reference_rate. */
    size_t gap=host>peak?host-peak:peak-host;
    if(host==on||peak==on||4*gap>end-on||
       p[peak].f0-p[end].f0<4||p[host].native-p[end].native<4)return;
    size_t low=from,base=from;
    for(size_t i=from;i<host;++i)if(p[i].native<=p[low].native)low=i;
    for(size_t i=from;i<peak;++i)if(p[i].f0<=p[base].f0)base=i;
    double height=p[peak].f0-p[base].f0,rise=p[host].native-p[low].native;
    if(height<=0||rise<=0||height>2*rise||rise>2*height||
       semitone_distance(p[peak].f0,p[base].f0)<0.6)return;
    /* One unit is the planner's 0.1 Hz quantization step. */
    for(size_t i=base+1;i<=peak;++i)if(p[i].f0<p[i-1].f0-1)return;
    for(size_t i=low+1;i<=host;++i)if(p[i].native<p[i-1].native-1)return;

    /* The next voiced consonant can start during a stop release.
     * Keep the donor's lead-in and rise intact. Only a late turn
     * needs a time adjustment, starting at its own low point. */
    size_t begin=base;
    if(on==from) {
        if(p[peak].at<=host+1)return;
    } else {
        /* After a voiceless onset some of the rise is inaudible. */
        if(low>=on||base>=on||b->voiced_start>=b->vowel_start)return;
        begin=on;
    }
    /* Use the already smoothed time coordinates. Keep the two edges
     * fixed and never compress the sounding rise more than twofold. */
    double left=p[begin].at,right=p[end].at,old=p[peak].at;
    double at=old>host+1?host:old;
    double origin=on>from?p[low].at:left;
    if(left>=at||origin>left||old>=right||old-at>(old-left)/2)return;
    double bottom=p[base].f0;
    double slope=(p[peak].f0-bottom)/(at-origin);
    for(size_t i=begin;i<peak;++i) {
        double t=left+(p[i].at-left)*(at-left)/(old-left);
        p[i].at=(float)t;
        if(on>from)p[i].f0=(float)(bottom+slope*(t-origin));
    }
    /* A peak that landed past the vowel can move back to the reader's
     * accent. Keep the full fall and the last voiced sample in place. */
    if(old!=at) {
        for(size_t i=peak;i<end;++i)
            p[i].at=(float)(at+(p[i].at-old)*(right-at)/(right-old));
    }
}

/* In a longer French phrase the first rise usually stands out.
 * Keep later rises lower, using the higher of their two neighbouring
 * low points as the floor. Never reach across a valley or move the
 * last, punctuation-dependent accent. Closely spaced pairs have a
 * separate rule below. */
static void french_following_rises(struct pitch_guide *g,const struct meter *m,int64_t start,size_t n)
{
    unsigned previous=m->count,first=m->count,word=0;
    for(unsigned i=0;i<m->count;++i) {
        const struct beat *b=m->beat+i;
        if(i&&b->word)++word;
        if(g->accent[i].stress!=1||!(g->french_targets[word]&RELOQ61_FR_RISE))continue;
        unsigned prev=previous;
        previous=i;
        if(prev==m->count) {first=i;continue;}
        if(i-prev<3||i+1>=m->count)continue;
        int64_t lo=m->beat[prev+1].center-start,mid=b->center-start;
        unsigned end=i+1;
        while(end+1<m->count&&g->accent[end].stress!=1&&g->accent[end+1].word!=4)++end;
        int64_t hi=m->beat[end].center-start;
        if(lo<0||mid<=lo||hi<=mid||hi>=(int64_t)n)continue;
        struct pitch_point *p=g->track;
        float base=p[mid].f0;
        for(int64_t j=lo;j<mid;++j)if(p[j].f0>0&&p[j].f0<base)base=p[j].f0;
        float other=p[mid].f0;
        for(int64_t j=mid+1;j<=hi;++j)if(p[j].f0>0&&p[j].f0<other)other=p[j].f0;
        if(base<other)base=other;
        if(base<=0||p[mid].f0<=base)continue;
        /* A later carrier peak can exceed the first one, particularly
         * in Canadian French. Limit the rise to half the opening peak's
         * height above this floor. Always refer to the first accent so
         * successive rises do not compound the reduction. */
        float height=p[mid].f0-base;
        float gain=0.5f;
        int64_t before=m->beat[first].center-start;
        if(before>=0&&before<lo&&p[before].f0>base&&p[before].f0<p[mid].f0)
            gain*=(p[before].f0-base)/height;
        int64_t left=mid,right=mid;
        while(left>lo&&p[left-1].f0>base)--left;
        while(right<hi&&p[right+1].f0>base)++right;
        for(int64_t j=left;j<=right;++j)
            p[j].f0=base+(p[j].f0-base)*gain;
    }
}

/* When a rise moved to a weak ending and the next rise is only
 * two syllables away, reduce the first rise above its two neighbours.
 * Preserve both turning times, the low point and the later rise. */
static void french_close_rises(struct pitch_guide *g,const struct meter *m,int64_t start,size_t n)
{
    unsigned word=0;
    for(unsigned i=1;i+2<m->count;++i) {
        const struct beat *b=m->beat+i;
        if(b->word)++word;
        if(b->word||!b[1].word||b[2].word||g->accent[i].stress!=1||
           b->accent.within_word<3||g->accent[i+2].stress!=1||
           !(g->french_targets[word]&RELOQ61_FR_RISE)||
           !(g->french_targets[word+1]&RELOQ61_FR_RISE))continue;
        if(b[-1].center<start||b[2].center-start>=(int64_t)n||
           b[-1].center>=b->center||b->center>=b[1].center||b[1].center>=b[2].center)continue;
        struct pitch_point *p=g->track;
        size_t left=(size_t)(b[-1].center-start),mid=(size_t)(b->center-start);
        size_t low=(size_t)(b[1].center-start),last=(size_t)(b[2].center-start);
        float base=p[left].f0>p[low].f0?p[left].f0:p[low].f0;
        if(p[left].f0<=0||p[low].f0<=0||p[mid].f0<=base||p[last].f0<=base)continue;
        for(size_t j=left+1;j<low;++j)
            if(p[j].f0>base)p[j].f0=base+(p[j].f0-base)*0.5f;
    }
}

static void time_guide(const struct rule_plan *s,struct pitch_guide *g,const struct meter *m)
{
    int64_t start=g->anchor[0].tick,end=g->anchor[g->anchors-1].tick;
    g->length=g->cursor=0;
    if(end<start||end-start>=GUIDE_MAX_MS)return;
    size_t n=(size_t)(end-start)+1;
    if(n>g->track_capacity) {
        struct pitch_point *next=realloc(g->track,n*sizeof *next);
        if(!next)return;
        g->track=next;g->track_capacity=n;
    }
    double rate=reloq_voice_speed_time_scale(s->base_voice[6]);
    /* A reader with a capped baseline can also change the reference
     * slope used by retime_voicing. Time the Mandarin tones from their
     * own curve, still using the reader's voicing and syllable edges. */
    int mandarin=(g->language>>16)==6;
    size_t span=first_contour_span(s,start),run=0;
    unsigned beat=1;
    for(size_t i=0;i<n;++i) {
        int64_t tick=start+(int64_t)i;
        float pitch=aligned_pitch(g,tick,0);
        while(span<s->count&&s->spans[span].tick+s->spans[span].to-s->spans[span].from<=tick)
            ++span;
        int voiced=0;
        int native=0;
        if(pitch>0&&span<s->count&&s->spans[span].tick<=tick) {
            const struct rule_span *v=s->spans+span;
            int32_t at=v->from+(int32_t)(tick-v->tick);
            voiced=curve_value(v->curve+2,at)>0;
            /* The low point before a stressed vowel can be unvoiced. */
            if(!mandarin)native=curve_value(v->curve+1,at);
        }
        g->track[i]=(struct pitch_point){pitch,(float)i,(float)native};
        /* Divide a continuous transition halfway between syllables.
         * A closure already separates the runs. In that case keep the
         * release with the previous vowel and the new attack with the
         * next one, even if it starts before the nominal syllable. */
        int boundary=0;
        while(beat<m->count) {
            const struct beat *prev=m->beat+beat-1,*next=prev+1;
            if(tick<prev->to+(next->from-prev->to)/2)break;
            if(start+(int64_t)run<=prev->voiced_end&&next->voiced_start==next->from)
                boundary=1;
            ++beat;
        }
        if(!voiced||boundary) {
            retime_voicing(g->track+run,i-run+voiced,rate);
            run=voiced?i:i+1;
        }
    }
    retime_voicing(g->track+run,n-run,rate);
    if(!mandarin) {
        for(unsigned j=1;j<m->count;++j)
            if(g->accent[j].stress==1)align_word_rise(g->track,n,start,m->beat+j);
    }
    if((g->language>>16)==3&&(s->language>>16)!=3) {
        french_following_rises(g,m,start,n);
        french_close_rises(g,m,start,n);
    }
    g->length=n;
}

static float guide_pitch(struct pitch_guide *g,int64_t tick,float original)
{
    if(!g->length)return aligned_pitch(g,tick,original);
    int64_t ms=tick-g->anchor[0].tick;
    while(g->cursor+1<g->length&&g->track[g->cursor+1].at<=ms)++g->cursor;
    const struct pitch_point *p=g->track+g->cursor;
    if(p->f0<=0)return original;
    if(g->cursor+1==g->length||p->at==ms||p[1].f0<=0)return p->f0;
    return p->f0+(p[1].f0-p->f0)*(ms-p->at)/(p[1].at-p->at);
}

/* Project the overlap on the common reader clock before releasing
 * the old guide. This cannot duplicate samples or move an index.
 * Discard the overlap on a different contour, including inline tags. */
static void handover(struct contour_transfer *t,int language)
{
    struct meter *m=t->first;
    int64_t at=m->next->play_from;
    struct pitch_guide *g=&t->guide;
    t->overlap_size=0;
    if(language&&g->language==language&&!g->failed&&g->anchors) {
        int64_t available=g->anchor[g->anchors-1].tick-at;
        if(available>JOIN_MS)available=JOIN_MS;
        if(available>0) {
            t->overlap_language=language;
            t->overlap_size=(unsigned)available;
            for(unsigned i=0;i<t->overlap_size;++i)
                t->overlap[i]=guide_pitch(g,at+i,0);
        }
    }
}

static float borrowed_pitch(struct rule_plan *s,int language,int64_t tick,float original,float voiced)
{
    struct contour_transfer *t=s->transfer;
    if(t->failed)return original;
    /* A final stop can resume voicing after a silent closure, even
     * past the nominal end of the last syllable. Keep the final pitch
     * available for the release until the next phrase takes over. */
    struct meter *m=t->first;
    while(m&&m->complete&&m->count) {
        if(m->more) {
            if(tick<m->next->play_from)break;
            handover(t,language);
        } else {
            if(tick<m->beat[m->count-1].to)break;
            if(!m->next||!m->next->count||tick<m->next->play_from) {
                if(voiced<=0)return original;
                break;
            }
            t->overlap_size=0;
        }
        drop_meter(t);
        m=t->first;
    }
    if(t->overlap_size&&t->overlap_language!=language)t->overlap_size=0;
    if(!language||language==s->language||!m||!m->count||m->overflow||original<=0||
       tick<m->play_from)return original;
    struct pitch_guide *g=&t->guide;
    if(!m->aligned)align_voicing(s,m);
    if(g->language!=language) {
        plan_guide(s,m,language,1);
        /* A planner may merge adjacent carriers. Retry with the open
         * syllables it already accepts instead of losing the phrase. */
        if(g->failed&&g->meter.count!=m->count)plan_guide(s,m,language,0);
        if(!g->failed)align_anchors(g,m);
        if(!g->failed)time_guide(s,g,m);
    }
    if(g->failed)return original;
    float pitch=guide_pitch(g,tick,original);
    if(t->overlap_size) {
        int64_t offset=tick-m->play_from;
        if(offset<0||offset>=t->overlap_size)
            t->overlap_size=0;
        else if(pitch>0&&t->overlap[offset]>0) {
            float x=(float)offset/(float)t->overlap_size;
            float weight=x*x*(3-2*x);
            pitch=t->overlap[offset]+(pitch-t->overlap[offset])*weight;
        }
    }
    return pitch;
}
