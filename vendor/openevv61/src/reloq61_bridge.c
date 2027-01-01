/* Private C rule provider. Public ECI exports belong to the ReLoq host. */
#include <stdatomic.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "reloq61.h"
#include "reloq61_melody.h"
#include "reloq61_english_plan.h"
#include "reloq61_english_phonetics.h"
#include "reloq61_acoustic_output.h"
#include "reloq61_english_bank.h"
#include "reloq61_parameter_names.h"
#include "reloq_inline_tags.h"
#include "reloq_voice_controls.h"
#include "evv_abi.h"
#include "evv_port.h"
#include "delta.h"
#include "klatt_lang.h"
#include "eci_old.h"
#include "eci_instance.h"
#include "eci_eloqc.h"
#include "reloq_greek.h"
#include "reloq61_catalan.h"
#include "reloq61_english_clock.h"
#include "reloq61_german_clock.h"
#include "reloq61_german_final.h"
extern void evvRunStaticInitialisers(void);
extern OldInst *STDCALL eo_newEx(int32_t);
extern int STDCALL es_delete(OldInst *);
extern int STDCALL eo_clearInput(OldInst *);
extern int32_t STDCALL api_reset(void *,int32_t);
extern void STDCALL eo_registerCallback(OldInst *,void *,void *);
extern int32_t STDCALL ev_setParam(OldInst *,int32_t,int32_t);
extern int STDCALL vc_setVoiceParam(OldInst *,int32_t,int32_t,int32_t);
extern int STDCALL ev_setOutputBuffer(OldInst *,int32_t,void *);
extern int STDCALL et_addText(OldInst *,const void *);
extern int STDCALL et_insertIndex(OldInst *,int32_t);
extern int STDCALL et_synthesize(OldInst *);
extern int STDCALL es_synchronize(OldInst *);
extern int ev_sendParameters(OldInst *);
extern int STDCALL ev_generatePhonemes(OldInst *,int32_t,void *);
extern delta_state *ew_machine(void *);
extern int32_t getEngsynError(delta_state *);
extern THIS int32_t stl_stop(struct SynthThread *);
extern THIS int32_t stl_stop_after_cancel(struct SynthThread *);
extern void stb_staticWordCallback(int32_t,void *);
extern void reloq61_array_reset(delta_state *);
/* IndexManager is an original C++-style object: on 32-bit builds its first
 * argument is passed in ECX, just as in eci_synthidx.c. */
extern THIS Index *sti_getIndex(void *,uint32_t);
extern void *reloq61_inline_scope(void *);
static atomic_int initialized;
struct reloq_lexicon;
struct provider_worker {
    OldInst *handle;int language,prepared,recoverable_cancel,last_voice[8],last_phonemes,last_annotations,last_sample_rate;struct reloq61_text_options last_text_options;int16_t pcm[4096];
    struct provider_worker *english,*contour;
    int guide_ready;
    char *dictionary_path,*dictionary_files[4];void *dictionary;
    const struct reloq_lexicon *overlay;uint64_t overlay_version;
    const unsigned char *dictionary_data[4];size_t dictionary_sizes[4];
    char **dictionary_keys;size_t dictionary_key_count;uint64_t dictionary_lengths[4];unsigned char dictionary_starts[256];int dictionary_checked;
    int32_t env[OI_ENV_WORDS],env_saved[OI_ENV_WORDS];
    char voice[VOICE_BYTES],voice_saved[VOICE_BYTES];
    int32_t ready,ready2,wideband,wideband_sent,pauses,pauses_sent;
};
static _Thread_local struct provider_worker *owner_worker;
void *reloq61_worker_dictionary_handle(void *context)
{struct provider_worker *w=context;return w?w->dictionary:NULL;}
static _Thread_local struct reloq61_text_options text_options;
static _Thread_local int pitch_smoothing;
static _Thread_local int pitch_declination=100;
int reloq61_pitch_declination_percent(void) {return pitch_declination;}
int reloq61_pitch_declination_scope(int next)
{int previous=pitch_declination;pitch_declination=next;return previous;}
int reloq61_pitch_smoothing_enabled(void) {return pitch_smoothing;}
int reloq61_pitch_smoothing_scope(int next)
{int previous=pitch_smoothing;pitch_smoothing=next;return previous;}
struct reloq61_text_options reloq61_text_options_current(void) {return text_options;}
struct reloq61_text_options reloq61_text_options_scope(struct reloq61_text_options next)
{struct reloq61_text_options previous=text_options;text_options=next;return previous;}
static _Thread_local struct reloq61_glide_options glide_options={85,45,45};
struct reloq61_glide_options reloq61_glide_options_current(void) {return glide_options;}
struct reloq61_glide_options reloq61_glide_options_scope(struct reloq61_glide_options next)
{struct reloq61_glide_options previous=glide_options;glide_options=next;return previous;}
typedef void (*pause_sink)(void *,int64_t,int64_t,int64_t,size_t,int32_t);
static _Thread_local struct {int policy;pause_sink sink;void *context;} pause_request;
/* The host selects a policy on its serialized provider worker. Explicit
   pause annotations already have their own token and bypass this default
   phrase-pause insertion rule. No text or abbreviation is rewritten. */
void *reloq61_worker_new(int language)
{
    if(!reloq61_language_supported(language))return NULL;
    struct provider_worker *p=calloc(1,sizeof *p);
    if(p){p->language=language;if(language==0x120000||language==0xa0000||language==0x60000||language==0x60001){p->english=reloq61_worker_new(0x10000);if(!p->english){free(p);return NULL;}}}
    return p;
}
static void dictionary_clear(struct provider_worker *);
static void dictionary_detach(struct provider_worker *,OldInst *);
static void release_handle(struct provider_worker *worker,OldInst *h)
{
    /* An interrupted utterance invalidates its machine, not its immutable
     * dictionary data. Rebind that data when a new machine is needed. */
    if(worker){dictionary_detach(worker,h);worker->handle=NULL;worker->prepared=0;worker->guide_ready=0;worker->recoverable_cancel=0;}
    if(h)es_delete(h);
}
void reloq61_worker_free(void *context)
{
    struct provider_worker *p=context;
    if(p){
        dictionary_clear(p);
        release_handle(p,p->handle);
        free(p->dictionary_path);
        for(unsigned i=0;i<4;++i)free(p->dictionary_files[i]);
        reloq61_worker_free(p->english);
        reloq61_worker_free(p->contour);
        free(p);
    }
}
void *reloq61_worker_scope(void *context)
{
    void *previous=owner_worker;owner_worker=context;return previous;
}
/* A contour is planned inside the reader's span callback. It must
 * never reset the active reader or inherit its dictionaries. Keep only
 * the current donor, even when an utterance switches dialects often.
 * An unowned request or allocation failure uses the one-shot path. */
void *reloq61_worker_contour_scope(int language)
{
    struct provider_worker *reader=owner_worker;
    if(reader) {
        if(reader->contour&&reader->contour->language!=language) {
            reloq61_worker_free(reader->contour);
            reader->contour=NULL;
        }
        if(!reader->contour)reader->contour=reloq61_worker_new(language);
        owner_worker=reader->contour;
    }
    return reader;
}

static void initialize(void)
{
    int expect=0;
    if(atomic_compare_exchange_strong(&initialized,&expect,1)) {
        evv_port_start();evvRunStaticInitialisers();
        atomic_store(&initialized,2);
    } else while(atomic_load(&initialized)!=2)evv_sleep_ms(1);
}
#include "reloq61_dictionary.inc"
static void restore_controller(struct provider_worker *worker)
{
    OldInst *h=worker->handle;
    memcpy(h->env,worker->env,sizeof h->env);
    memcpy(h->env_saved,worker->env_saved,sizeof h->env_saved);
    memcpy(h->voice,worker->voice,sizeof h->voice);
    memcpy(h->voice_saved,worker->voice_saved,sizeof h->voice_saved);
    h->ready=worker->ready;h->ready2=worker->ready2;
    h->wideband=worker->wideband;h->wideband_sent=worker->wideband_sent;
    h->pauses=worker->pauses;h->pauses_sent=worker->pauses_sent;
}
static int configure(OldInst *h,const struct reloq61_request *q,int16_t *pcm)
{
    int ok=ev_setOutputBuffer(h,4096,pcm);
    ok=ok && ev_setParam(h,0,1)>=0;
    ok=ok && ev_setParam(h,1,q->annotations)!=-1;
    ok=ok && ev_setParam(h,2,0)>=0;
    ok=ok && ev_setParam(h,3,text_options.dictionary_disabled)>=0;
    /* The older public setter excludes slot 11, but the native environment
       sends it as parameter 13, exactly as its existing pp annotation does. */
    h->env[11]=text_options.phrase_prediction;
    ok=ok && ev_setParam(h,5,q->sample_rate==8000?0:1)>=0;
    ok=ok && ev_setParam(h,33,0)>=0;
    ok=ok && ev_setParam(h,7,q->phonemes_only?1:0)>=0;
    for(int k=0;k<8;++k)ok=(vc_setVoiceParam(h,0,k,q->voice[k])>=0)&&ok;
    return ok;
}
static int32_t STDCALL idle_message(void *h,int32_t kind,int32_t value,void *context)
{
    (void)h;(void)kind;(void)value;(void)context;return 1;
}
static void remember_controls(struct provider_worker *worker,const struct reloq61_request *q)
{
    worker->last_phonemes=q->phonemes_only;
    worker->last_annotations=q->annotations;
    worker->last_sample_rate=q->sample_rate;worker->last_text_options=text_options;
    memcpy(worker->last_voice,q->voice,sizeof worker->last_voice);
}
static int prepare_next(struct provider_worker *worker,const struct reloq61_request *q)
{
    OldInst *h=worker->handle;
    if(api_reset(h->fresh,q->language))return 0;
    if(dictionary_bind(worker,ew_machine(((ECIinstance *)h->fresh)->thread->engine))) {
        dictionary_clear(worker);return 0;
    }
    restore_controller(worker);
    /* Finish the complete reset and setup after this request's controls have
       been delivered. The next utterance can start from a fresh prepared
       state without redoing setup ahead of its first audio callback. */
    eo_registerCallback(h,(void *)idle_message,NULL);
    int ok=configure(h,q,worker->pcm)&&ev_sendParameters(h)&&
       et_synthesize(h)&&es_synchronize(h);
    eo_registerCallback(h,NULL,NULL);
    if(!ok)return 0;
    worker->prepared=1;remember_controls(worker,q);
    return 1;
}
struct capture {
    struct reloq61_english_bank **banks;size_t bank_count,bank_capacity;
    const struct reloq61_request *q;
    struct reloq61_result *r;
    char phon[4096];
    void *index_original, *index_data;
    struct SynthThread *thread;
    int64_t clock_base;
    size_t next_mark,consumed,setup_pending,source_length;
    size_t pause_mark,pause_control,pause_indices;
    int acoustic_marks,source_has_spr;
    int metadata,source_started,pause_policy;
    pause_sink pause;void *pause_context;
    reloq61_phoneme_sink phoneme_sink;void *phoneme_context;
    int english_sentence_pending,greek_explicit_prominence;
    /* Native input records for apostrophized Aragonese function words.
     * The low bit marks a record already seen by prosody; aligned input
     * nodes leave that bit free until the liaison rule consumes it. */
    int32_t *aragonese_elisions;
    size_t aragonese_elision_count,aragonese_elision_capacity;
};

int reloq61_an_note_elision(void *state,int32_t input_node)
{
    delta_state *d=state;if(!d||!input_node)return 0;
    DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    struct capture *c=dl?dl->reloq_context:NULL;
    if(!c||!c->q||c->q->language!=0x130000)return 0;
    for(size_t i=0;i<c->aragonese_elision_count;++i)
        if((c->aragonese_elisions[i]&~3)==input_node) {
            c->aragonese_elisions[i]=input_node;return 1;
        }
    if(c->aragonese_elision_count==c->aragonese_elision_capacity) {
        size_t n=c->aragonese_elision_capacity?2*c->aragonese_elision_capacity:8;
        if(n<c->aragonese_elision_capacity||n>SIZE_MAX/sizeof *c->aragonese_elisions)return 0;
        int32_t *p=realloc(c->aragonese_elisions,n*sizeof *p);if(!p)return 0;
        c->aragonese_elisions=p;c->aragonese_elision_capacity=n;
    }
    c->aragonese_elisions[c->aragonese_elision_count++]=input_node;
    return 1;
}

int reloq61_an_take_elision(void *state,int32_t input_node)
{
    delta_state *d=state;if(!d||!input_node)return 0;
    DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    struct capture *c=dl?dl->reloq_context:NULL;
    if(!c||!c->q||c->q->language!=0x130000)return 0;
    for(size_t i=0;i<c->aragonese_elision_count;++i) {
        if(c->aragonese_elisions[i]==input_node) {
            c->aragonese_elisions[i]=input_node|1;
            return 1;
        }
    }
    return 0;
}

int reloq61_an_take_liaison_elision(void *state,int32_t input_node)
{
    delta_state *d=state;if(!d||!input_node)return 0;
    DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    struct capture *c=dl?dl->reloq_context:NULL;
    if(!c||!c->q||c->q->language!=0x130000)return 0;
    for(size_t i=0;i<c->aragonese_elision_count;++i) {
        if(c->aragonese_elisions[i]==(input_node|1)) {
            c->aragonese_elisions[i]=c->aragonese_elisions[--c->aragonese_elision_count];
            return 1;
        }
    }
    return 0;
}

static int32_t greek_record_right(delta_state *d,int32_t at,unsigned type)
{
    return at?EVV_REF(vmover(d,EVV_AT(void *,at),(uint8_t)type)):0;
}
static int32_t greek_record_at(delta_state *d,int32_t at,unsigned type)
{
    int32_t right=greek_record_right(d,at,type);
    int32_t node=right?vgetsc(d,0,0,right,(uint8_t)type):0;
    return node&&!(*EVV_AT(int32_t *,node)&2)?node:0;
}
static int greek_word_has_accent(delta_state *d,int32_t from,int32_t to,
    unsigned *vowels,int *connector,char phones[64],int inspect)
{
    *vowels=0;*connector=0;phones[0]=0;
    if(!from||!to)return 0;
    int accented=0;size_t used=0;
    int32_t at=from,end=greek_record_right(d,to,4);
    for(unsigned guard=0;at&&greek_record_right(d,at,4)!=end&&guard<1024;++guard) {
        int32_t phone=greek_record_at(d,at,4);int16_t stress;
        if(!phone){phones[0]=0;return 0;}
        void *body=TFLDS(EVV_AT(void *,phone));
        memcpy(&stress,delta_record_field(&vstmtbl[4],8,body),2);
        if(stress>0){accented=1;if(!inspect)return 1;}
        if(*(const unsigned char *)delta_record_field(&vstmtbl[4],1,body)==1)++*vowels;
        unsigned name=*(const unsigned char *)delta_record_field(&vstmtbl[4],0,body);
        const delta_fielddesc *field=&vstmtbl[4].fields[0];
        if(name<(unsigned)field->nvalues) {
            const char *phone_name=((const char *const *)field->values)[name];
            size_t n=phone_name?strlen(phone_name):0;
            if(n&&n<64-used){memcpy(phones+used,phone_name,n);used+=n;}
        }
        int32_t next=EVV_AT(int32_t *,phone)[1]&~3;
        if(!next||next==at)break;
        at=next;
    }
    phones[used]=0;
    /* Common subordinate and connective words can retain lexical stress,
       yet their neighbor is often the better candidate for phrase accent.
       Use the native phone stream so case and Unicode normalization agree. */
    static const char *const connectors[]={"otan","epiDi","afu","eno","molis",
        "kaTos","ean","mejri","opos","oste","oso"};
    for(size_t i=0;inspect&&i<sizeof connectors/sizeof *connectors;++i)
        if(!strcmp(phones,connectors[i])){*connector=1;break;}
    return accented;
}
struct greek_unstressed_word {
    unsigned char *level;unsigned vowels;unsigned char connector,after_preposition;
};
static void greek_promote_reduced_span(struct greek_unstressed_word *words,size_t count,int next_stress)
{
    /* Greek content words normally retain prenuclear accents, but a run of
       full accents sounded too strong in the shared Castilian core. Restore
       one ordinary accent in a reduced pair or longer run. A lone reduced
       multisyllabic word also receives an accent when another prenuclear
       word follows: the nucleus is still further away. Leave single-letter
       initialisms, weak words, the final approach and explicit controls alone. */
    int16_t normal=1;
    if(count==1&&words[0].vowels>=2&&next_stress==1)memcpy(words[0].level,&normal,2);
    else if(count==2) {
        size_t which=words[0].connector&&!words[1].connector?1:0;
        memcpy(words[which].level,&normal,2);
    }
    else if(count>=3)for(size_t i=1;i+1<count;i+=3)memcpy(words[i].level,&normal,2);
}
static void greek_finish_unstressed_run(struct greek_unstressed_word *words,size_t count,int next_stress)
{
    /* Keep the existing choice, then prevent a separate prepositional
       group from remaining entirely unaccented. This changes no pauses. */
    greek_promote_reduced_span(words,count,next_stress);
    if(next_stress!=1)return;
    size_t begin=0;
    for(size_t end=1;end<=count;++end) {
        if(end<count&&!words[end].after_preposition)continue;
        if(begin) {
            int accented=0;
            for(size_t i=begin;i<end;++i) {
                int16_t level;memcpy(&level,words[i].level,2);
                if(level>0){accented=1;break;}
            }
            if(!accented)greek_promote_reduced_span(words+begin,end-begin,next_stress);
        }
        begin=end;
    }
}
static int greek_unstressed_preposition(const char *phone,unsigned *prefix)
{
    /* The Greek frontend keeps weak από and κατά valid for the Spanish
       parser by emitting each syllable as a separate unstressed word. */
    static const char *const articles[]={"o","i","to","ta","tin","ti","ton","tu","tis","tus"};
    static const char *const fused[]={"sto","sta","sti","stin","ston","stus","stis","stu"};
    int boundary=(*prefix==1&&!strcmp(phone,"ta"))||(*prefix==2&&!strcmp(phone,"po"));
    if(*prefix==3)for(size_t i=0;i<sizeof articles/sizeof *articles;++i)
        if(!strcmp(phone,articles[i])){boundary=1;break;}
    for(size_t i=0;i<sizeof fused/sizeof *fused;++i)
        if(!strcmp(phone,fused[i])){boundary=1;break;}
    *prefix=0;
    if(!boundary) {
        if(!strcmp(phone,"ka"))*prefix=1;
        else if(!strcmp(phone,"a"))*prefix=2;
        else if(!strcmp(phone,"me")||!strcmp(phone,"se")||!strcmp(phone,"Ya"))*prefix=3;
    }
    return boundary;
}
int reloq61_greek_keep_lexical_duration(void *state)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    return dl->reloq_frame&&c&&c->q->language==0x120000&&!c->greek_explicit_prominence;
}
void reloq61_greek_adjust_word_stress(void *state,int32_t from,int32_t to)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    /* An explicit ECI prominence command belongs to the caller. */
    if(!dl->reloq_frame||!c||c->q->language!=0x120000||
       c->greek_explicit_prominence||!from||!to)return;
    delta_loc *left=EVV_AT(delta_loc *,from),*right=EVV_AT(delta_loc *,to);
    if(!left->value||!right->value)return;
    int32_t at=left->value,end=greek_record_right(d,right->value,2);
    struct greek_unstressed_word run[256];size_t count=0;
    unsigned weak_prefix=0;int after_preposition=0;
    for(unsigned guard=0;at&&greek_record_right(d,at,2)!=end&&guard<256;++guard) {
        int32_t word=greek_record_at(d,at,2);
        if(!word)break;
        unsigned char *body=TFLDS(EVV_AT(void *,word));
        unsigned char *level=delta_record_field(&vstmtbl[2],6,body);
        int16_t stress;memcpy(&stress,level,2);
        unsigned annotation=*(unsigned char *)delta_record_field(&vstmtbl[2],9,body);
        int32_t begin=*EVV_AT(int32_t *,word)&~3;
        int32_t next=EVV_AT(int32_t *,word)[1]&~3;
        if(annotation) {
            greek_finish_unstressed_run(run,count,0);count=0;
            weak_prefix=0;after_preposition=0;
        } else {
            unsigned vowels;int connector;char phones[64];
            if(greek_word_has_accent(d,begin,next,&vowels,&connector,phones,stress==0)) {
                if(stress==0)run[count++]=(struct greek_unstressed_word){level,vowels,connector,after_preposition};
                else {greek_finish_unstressed_run(run,count,stress);count=0;}
                weak_prefix=0;after_preposition=0;
            } else if(greek_unstressed_preposition(phones,&weak_prefix))after_preposition=1;
        }
        if(!next||next==at)break;
        at=next;
    }
    greek_finish_unstressed_run(run,count,0);
}
static int acoustic_mark(const struct capture *c,size_t mark)
{
    const struct reloq61_mark *m=c->q->marks+mark;
    const char *text=c->q->text;size_t n=c->source_length,at=m->offset;
    if(!c->acoustic_marks||at>n||m->pitch>=0||m->pitch==RELOQ61_SOURCE_INDEX_ONLY||m->index<0)return 0;
    /* A mark moved to the end of a word can sit immediately before the
       punctuation that follows it. Queue that mark acoustically as well;
       otherwise a following pitch change can be reported only at EOF. */
    const char *boundary=c->q->language==0x40000?" \t\r\n.,!?;:()":" \t\r\n";
    if(at&&at!=n&&!strchr(boundary,text[at])&&
       !strchr(" \t\r\n",text[at-1]))return 0;
    if(!c->source_has_spr)return 1;
    /* Greek admission supplies SPR words. Mark the space between those
     * groups, but never place a queue token inside a phonetic group. */
    for(size_t i=at;i>0;) {
        char ch=text[--i];
        if(ch==']')break;
        if(ch=='['&&i&&text[i-1]=='`')return 0;
    }
    return 1;
}
int reloq61_labiodental_gain(void *state)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    return dl->reloq_frame&&c?reloq_voice_labiodental_gain((float)c->q->output_rate):0;
}
int reloq61_german_affricate_markers(void *state)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    return dl->reloq_frame&&c&&c->q->german_affricate_markers;
}
int reloq61_german_affricate_frames(void *context)
{
    const struct capture *c=context;
    return c->q->german_affricate_markers;
}
/* CJK rules attach their volume factor to the acoustic word itself, rather
 * than reporting consumed source characters. Preserve that scheduling and
 * carry the original ECI value through the private factor slot. Its reserved
 * range is decoded by the host; ordinary/phoneme providers are unchanged. */
int reloq61_volume_factor(void *state,int raw,int factor)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    return dl->reloq_frame&&c&&c->q->control&&raw>=0&&raw<=100?
        1000000+raw*10000:factor;
}
static int cjk_slow_request(const struct capture *c)
{
    int family=c->q->language>>16;
    return c->q->cjk_slow_wpm&&(family==6||family==8||family==10);
}
/* The CJK rules retain the unmodified factor in their word record. Only the
 * duration calculation is capped; the renderer receives the true setting. */
int32_t reloq61_cjk_duration_factor(void *state,int32_t factor)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    return dl->reloq_frame&&c&&cjk_slow_request(c)&&factor>35600000?
        35600000:factor;
}
int32_t reloq61_cjk_wpm_factor(void *state,int32_t factor,int32_t wpm)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    /* Small offsets survive the word-record quantization and identify which
     * streaming expansion belongs to this native acoustic word. */
    return dl->reloq_frame&&c&&cjk_slow_request(c)&&wpm>=1&&wpm<=4?
        35600000+10000*wpm:factor;
}
static int32_t cjk_pack_slow_wpm(struct capture *c,int32_t volume)
{
    if(!cjk_slow_request(c)||!c->thread)return volume;
    /* English donor spans may already carry their own 20-WPM expansion. */
    if(volume>=10000&&volume<=20199&&(volume-10000)%100>=21)return volume;
    delta_state *d=ew_machine(c->thread->engine);
    if(!d)return volume;
    /* All three CJK modules have the current word's f4 at this offset. */
    int32_t factor;memcpy(&factor,(char *)d+DG_BASE+464,sizeof factor);
    if(factor<35610000||factor>35640000||(factor-35600000)%10000)return volume;
    int32_t wpm=(factor-35600000)/10000;
    /* Embedded English uses an unencoded donor volume; carry the parent's
     * normal volume into the private packed form for this slow span. */
    if(volume<10000||volume>20000)volume=10000+c->q->voice[7]*100;
    return volume+wpm;
}
static void report_index(struct capture *c,int32_t index,int64_t tick)
{
    if(c->q->index)c->q->index(c->q->context,index,tick);
}
void reloq61_shorten_phrase_pause(void *state,void *token,int duration_field)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    struct capture *c=dl->reloq_context;
    if(!dl->reloq_frame||!c||c->pause_policy!=2)return;
    delta_loc *loc=token;delta_operand value;
    /* The punctuation rule supplies its own duration field. French,
       Canadian French and Finnish use different native record layouts. */
    loc->field=(int16_t)duration_field;vinitloc_new(state,&value,loc);
    if((value.kind==DK_SHORT||value.kind==DK_SHORT2) && *(int16_t *)value.ptr>1)
        *(int16_t *)value.ptr=1;
    loc->field=-1;
}
void reloq61_shorten_default_pause(void *state,void *token)
{
    reloq61_shorten_phrase_pause(state,token,11);
}
/* Each et_insertIndex occupies a character in the provider's input
 * counter. Native word callbacks include those private characters, while
 * the punctuation source is the original text. Undo only the insertions
 * that precede this pause. Keep public index delivery on its own clock. */
static size_t pause_source(struct capture *c)
{
    if(!c->metadata || c->pause_policy!=3)return c->consumed;
    const struct reloq61_request *q=c->q;
    size_t source=c->consumed-c->pause_indices;
    while(source) {
        while(c->pause_mark<q->mark_count&&!acoustic_mark(c,c->pause_mark))++c->pause_mark;
        size_t mark=c->pause_mark<q->mark_count?q->marks[c->pause_mark].offset:SIZE_MAX;
        size_t control=c->pause_control<q->control_count?q->controls[c->pause_control].offset:SIZE_MAX;
        if(mark>=source && control>=source)break;
        if(mark<=control)++c->pause_mark;else ++c->pause_control;
        ++c->pause_indices;
        --source;
    }
    return source;
}
/* f4 in the current acoustic word is the same duration percentage used
 * by the native pause rule. All modules place it at DG_BASE + 464. Read
 * it here, before the next word (or speed tag) changes the clock. */
static int32_t pause_factor(delta_state *d)
{
    int32_t factor;
    memcpy(&factor,(char *)d+DG_BASE+464,sizeof factor);
    return reloq61_cjk_duration_factor(d,factor);
}
void reloq61_note_pause(void *state,int32_t begin,int32_t end,int32_t after)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    struct capture *c=dl->reloq_context;
    if(!dl->reloq_frame||!c||!c->pause||end<=begin)return;
    int64_t a=c->clock_base+begin/10000,b=c->clock_base+end/10000,z=c->clock_base+after/10000;
    c->pause(c->pause_context,a,b,z,pause_source(c),pause_factor(d));
}
static int32_t STDCALL message(void *h,int32_t kind,int32_t value,void *context)
{
    struct capture *c=context;(void)h;
    if(kind==1 && value>0) {
        size_t n=(size_t)value;
        if(n>sizeof c->phon || n>SIZE_MAX-c->r->phonemes_length) {
            c->r->error=1;return 2;
        }
        if(c->phoneme_sink) {
            if(c->phoneme_sink(c->phoneme_context,c->phon,n)) {c->r->error=1;return 2;}
        } else {
            if(!c->q->phonemes || c->r->phonemes_length+n>=c->q->phonemes_capacity) {
                c->r->error=1;return 2;
            }
            memcpy(c->q->phonemes+c->r->phonemes_length,c->phon,n);
            c->q->phonemes[c->r->phonemes_length+n]=0;
        }
        c->r->phonemes_length+=n;
    } else if(kind==2 && c->q->phonemes_only && c->q->phoneme_indices) {
        report_index(c,value,(int64_t)c->r->phonemes_length);
    }
    return 1;
}
const struct reloq61_request *reloq61_melody_observer(void *state,int64_t *ticks)
{
    delta_state *d=state;
    if(!d->dlang)return NULL;
    DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    struct capture *c=dl->reloq_context;
    if(!dl->reloq_frame||!c||!c->q->syllable)return NULL;
    *ticks=c->r->ticks;
    return c->q;
}

static int frame(void *context,const int32_t *p,int32_t volume)
{
    struct capture *c=context;
    volume=cjk_pack_slow_wpm(c,volume);
    if(c->q->frame && c->q->frame(c->q->context,p,volume)) {
        c->r->error=2;return 0;
    }
    ++c->r->frames;c->r->ticks+=p[0];return 1;
}
/* Compact planning bypasses dense frame interpolation and PCM work. The
 * original C rules and their sparse targets still run exactly once. */
int reloq61_wants_spans(void *context)
{
    const struct capture *c=context;return c->q->span!=NULL;
}
/* Only the private outer guide consumes pitch and voicing alone.
 * The two nested English passes in Mandarin have their own phoneme
 * buffer and need complete acoustic arrays for the word bank. */
static int pitch_guide_request(const struct reloq61_request *q)
{
    return q->guide&&q->span&&q->syllable&&!q->phonemes&&!q->phonemes_only;
}
int reloq61_pitch_only_spans(void *context)
{
    return pitch_guide_request(((const struct capture *)context)->q);
}
void reloq61_clock_begin(void *context,int32_t from)
{
    struct capture *c=context;
    /* The module restarts its local array clock for a new text stretch.
       Source indices exposed to the host use one utterance-wide clock. */
    if(!from)c->clock_base=c->r->ticks;
}
/* An English bank has already emitted its sentence-final audio. If the
 * Mandarin array restarts from zero afterwards, its first native window must
 * reset the interpolation cursor as a new window, rather than inherit the
 * old English end time and silently discard the Chinese output. */
int reloq61_bank_clock_restart(void *context,int32_t from,int32_t bounded,int32_t continuing)
{
    struct capture *c=context;
    if(!c->english_sentence_pending||from)return 0;
    c->english_sentence_pending=0;
    return bounded&&!continuing;
}
int reloq61_array_span(void *context,int32_t from,int32_t to,
    const struct reloq61_curve curves[62],int32_t volume)
{
    struct capture *c=context;
    volume=cjk_pack_slow_wpm(c,volume);
    if(c->q->span(c->q->context,from,to,curves,volume)) {
        c->r->error=2;return 0;
    }
    c->r->frames+=(size_t)(to-from);c->r->ticks+=to-from;return 1;
}
static void index_at(int32_t value,void *context)
{
    struct capture *c=context;
    if(c->index_original)
        ((void (*)(int32_t,void *))c->index_original)(value,c->index_data);
}
void reloq61_index_at(void *context,int32_t value,int64_t tick)
{
    struct capture *c=context;
    /* Public phoneme output uses the native ECI index callback below.
     * The acoustic timing hook would report those marks a second time. */
    if(c->q->phonemes_only&&c->q->phoneme_indices)return;
    /* Device IDs belong to IndexManager. Its payload is the caller's
       index; reporting the internal ID would silently lose/reorder marks. */
    if(value>0) {
        Index *ix=sti_getIndex(&c->thread->indexmgr,(uint32_t)value);
        if(ix&&ix->kind==0) {
            int64_t control=(int64_t)INT32_MAX-ix->payload;
            if(control>=0&&(uint64_t)control<c->q->control_count) {
                const struct reloq61_mark *v=c->q->controls+(size_t)control;
                if(c->q->control)c->q->control(c->q->context,v->pitch,v->index,
                    c->clock_base+tick,(size_t)control);
            } else if(c->q->index)report_index(c,ix->payload,c->clock_base+tick);
        }
    }
}
void reloq61_word_at(void *context,int32_t characters)
{
    struct capture *c=context;
    if(!c->q->phonemes_only) {
        size_t source_characters=characters>0?(size_t)characters:0;
        size_t setup=source_characters<c->setup_pending?source_characters:c->setup_pending;
        source_characters-=setup;c->setup_pending-=setup;
        /* The callback describes the word about to be spoken. Positions
           consumed by the preceding callback belong at this word's start,
           rather than at the start of the preceding word. */
        if(c->metadata&&c->source_started) {
            while(c->next_mark<c->q->mark_count &&
                  c->q->marks[c->next_mark].offset<=c->consumed) {
                size_t ordinal=c->next_mark++;
                const struct reloq61_mark *m=c->q->marks+ordinal;
                if(acoustic_mark(c,ordinal))continue;
                if(m->index<0)continue;
                /* Frames already emitted for preceding words are the host's
                   authoritative clock. The unused native PCM device keeps
                   its own lookahead watermark across normal utterances. */
                if(c->q->index)report_index(c,m->index,c->r->ticks);
            }
            size_t end=c->consumed+source_characters;
            c->consumed=end;
        }
        stb_staticWordCallback(characters,c->thread);
    }
}
void reloq61_parameter_begin(void *engine,int32_t characters)
{
    delta_state *d=ew_machine(engine);
    if(!d)return;
    DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    if(dl->reloq_frame&&characters>0)
        ((struct capture *)dl->reloq_context)->setup_pending+=(size_t)characters;
}
void reloq61_source_begin(void *engine)
{
    delta_state *d=ew_machine(engine);
    if(!d)return;
    DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    if(dl->reloq_frame)((struct capture *)dl->reloq_context)->source_started=1;
}
static int greek_english(void *context,const char *text,char *phonemes,size_t capacity)
{
    const struct reloq61_request *request=context;
    struct reloq61_request q=*request;struct reloq61_result r;
    q.language=0x10000;q.text=text;q.marks=NULL;q.mark_count=0;
    q.phonemes_only=1;q.phonemes=phonemes;q.phonemes_capacity=capacity;
    q.annotations=0;q.index=NULL;q.frame=NULL;q.span=NULL;
    q.controls=NULL;q.control_count=0;q.control=NULL;
    struct provider_worker *worker=owner_worker;
    void *previous=reloq61_worker_scope(worker&&worker->language==0x120000?worker->english:NULL);
    int result=reloq61_generate(&q,&r);
    reloq61_worker_scope(previous);return result;
}
/* The foreign-word rule calls the same native English analyzer used by an
   English voice. Only the current lexical word is analyzed: the caller's
   sentence, language, marks and acoustic clock stay in their own kernel. */
int reloq61_english_word(void *state,const char *text,char *phonemes,size_t capacity)
{
    delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang *,d->dlang);
    const struct capture *c=dl->reloq_context;
    if(!dl->reloq_frame||!c)return -1;
    struct reloq61_request q=*c->q;struct reloq61_result r;
    q.language=0x10000;q.text=text;q.marks=NULL;q.mark_count=0;
    q.phonemes_only=1;q.phonemes=phonemes;q.phonemes_capacity=capacity;
    q.annotations=0;q.index=NULL;q.frame=NULL;q.span=NULL;
    q.controls=NULL;q.control_count=0;q.control=NULL;
    struct provider_worker *worker=owner_worker;
    void *previous=reloq61_worker_scope(worker?worker->english:NULL);
    int status=reloq61_generate(&q,&r);
    reloq61_worker_scope(previous);return status;
}
extern int reloq61_english_word(void *,const char *,char *,size_t);
int reloq61_english_word_context(void *state,const char *text,char *phonemes,size_t capacity,
    struct reloq61_english_segment *phones,size_t phone_capacity,size_t *count,struct reloq61_english_spelling *spelling,
    uint32_t *classes,unsigned (*classify)(const char *),int prefer_segments)
{
    struct reloq61_english_letter_mark letters[256];
    struct reloq61_english_capture plan={.phones=phones,.capacity=phone_capacity,.letters=letters,.letter_capacity=256,
        .source_classes=classes,.classify_source=classify,.prefer_segments=prefer_segments};
    void *previous=reloq61_english_plan_scope(&plan);
    int status=reloq61_english_word(state,text,phonemes,capacity);
    reloq61_english_plan_scope(previous);
    *count=status||plan.failed?0:plan.count;
    for(size_t i=0;i<*count;++i)phones[i].origin&=127;
    if(spelling){spelling->count=status?0:plan.letter_count;for(size_t i=0;i<spelling->count;++i)spelling->letters[i]=letters[i].letter;}
    return status;
}
int reloq61_english_word_plan(void *state,const char *text,char *phonemes,size_t capacity,
    struct reloq61_english_segment *phones,size_t phone_capacity,size_t *count,struct reloq61_english_spelling *spelling)
{
    return reloq61_english_word_context(state,text,phonemes,capacity,phones,phone_capacity,count,spelling,NULL,NULL,0);
}

/* Word sync points are recycled at sentence reset. Bank ownership ends at
 * that same boundary, in speech and phoneme-only requests alike. Keeping old
 * mappings would mistake a later word for an already-emitted earlier bank. */
void reloq61_english_banks_reset(void*state)
{
 delta_state*d=state;DeltaLang*dl=EVV_AT(DeltaLang*,d->dlang);
 struct capture*c=dl->reloq_context;if(!dl->reloq_frame||!c)return;
 for(size_t i=0;i<c->bank_count;++i)reloq61_english_bank_free(c->banks[i]);
 c->bank_count=0;
}
unsigned reloq61_english_bank_attach(void*state,struct reloq61_english_bank*p)
{
 delta_state*d=state;DeltaLang*dl=EVV_AT(DeltaLang*,d->dlang);struct capture*c=dl->reloq_context;if(!dl->reloq_frame||!c||!p)return 0;
 if(c->bank_count==c->bank_capacity){size_t cap=c->bank_capacity?c->bank_capacity*2:8;if(cap>65535)return 0;void*v=realloc(c->banks,cap*sizeof*c->banks);if(!v)return 0;c->banks=v;c->bank_capacity=cap;}
 c->banks[c->bank_count++]=p;return (unsigned)c->bank_count;
}
struct reloq61_english_bank *reloq61_english_bank_at(void*state,unsigned index)
{
 delta_state*d=state;DeltaLang*dl=EVV_AT(DeltaLang*,d->dlang);struct capture*c=dl->reloq_context;return dl->reloq_frame&&c&&index&&index<=c->bank_count?c->banks[index-1]:NULL;
}
struct reloq61_english_bank *reloq61_english_bank_for_word(void*state,int32_t record)
{
 delta_state*d=state;DeltaLang*dl=EVV_AT(DeltaLang*,d->dlang);struct capture*c=dl->reloq_context;
 if(!dl->reloq_frame||!c||!record)return NULL;
 int32_t left=*EVV_AT(int32_t*,record)&~3;
 for(size_t i=0;i<c->bank_count;++i){struct reloq61_english_bank*p=c->banks[i];for(size_t j=0;j<p->word_count;++j)if(p->word_points[j]==left)return p;}
 return NULL;
}
static struct reloq61_bank_span *bank_span(struct reloq61_english_bank*p)
{
 if(p->span_count==p->span_capacity){size_t cap=p->span_capacity?p->span_capacity*2:32;if(cap>16384){p->failed=1;return NULL;}void*v=realloc(p->spans,cap*sizeof*p->spans);if(!v){p->failed=1;return NULL;}p->spans=v;p->span_capacity=cap;}
 return p->spans+p->span_count++;
}
static int bank_take_span(void*context,int32_t from,int32_t to,const struct reloq61_curve curves[62],int32_t volume)
{
 struct reloq61_bank_span*p=bank_span(context);if(!p)return 1;memcpy(p->curve,curves,sizeof p->curve);p->from=from;p->to=to;p->volume=volume;p->step=1;return 0;
}
static int bank_take_frame(void*context,const int32_t values[62],int32_t volume)
{
 struct reloq61_bank_span*p=bank_span(context);if(!p)return 1;for(unsigned k=0;k<62;++k)p->curve[k]=(struct reloq61_curve){0,values[k],values[0],values[k]};p->from=0;p->to=values[0];p->volume=volume;p->step=values[0];return 0;
}
extern int reloq61_generate_with_pauses(const struct reloq61_request *,struct reloq61_result *,int,pause_sink,void*);
static void bank_pause(void*context,int64_t from,int64_t to,int64_t after,size_t source,int32_t factor)
{
 (void)source;(void)factor; /* The host word supplies the final clock. */
 (void)after;struct reloq61_english_bank*p=context;if(to>from){p->pause_from=from;p->pause_to=to;}
}
/* Lexical analysis supplies the host graph first. Acoustic work is deferred
 * until its Mandarin phrase boundaries are known, retaining no future word's
 * acoustic spans. This is request-local state, not a pronunciation cache. */
static int bank_generate(void*state,struct reloq61_english_bank*p,int lexical)
{
 delta_state*d=state;DeltaLang*dl=EVV_AT(DeltaLang*,d->dlang);const struct capture*c=dl->reloq_context;
 if(!dl->reloq_frame||!c)return -1;
 struct reloq61_request q=*c->q;struct reloq61_result result;
 q.language=0x10000;q.text=p->text;q.marks=NULL;q.mark_count=0;q.annotations=0;q.index=NULL;q.phonemes_only=lexical;
 q.controls=NULL;q.control_count=0;q.control=NULL;
 char timed[sizeof p->text+32];
 if(q.guide&&q.guide->english_score) {
  /* The host has already opened its foreign word bank. Both passes
   * need the same syllables. Only the acoustic pass reports timing. */
  q.text=q.guide->english_score;q.annotations=1;
  if(lexical)q.syllable=NULL;
 }
 if(!lexical&&c->q->cjk_has_wpm) {
  int32_t factor;memcpy(&factor,(char *)d+DG_BASE+464,sizeof factor);
  if(factor>0) {
   int32_t wpm=factor>=35610000&&factor<=35640000&&(factor-35600000)%10000==0?
       (factor-35600000)/10000:(int32_t)((178000000LL+factor/2)/factor);
   if(wpm>=1&&wpm<=6000) {
    p->wpm=wpm;
    /* The donor bank stores its timing in 16-bit cells. Generate its
     * targets at no less than 20 WPM and stream-expand them afterward. */
    int n=snprintf(timed,sizeof timed,"`vwpm%d %s",wpm<20?20:wpm,p->text);
    if(n<0||(size_t)n>=sizeof timed)return -1;
    q.text=timed;q.annotations=1;
   }
  }
 }
 /* Embedded English keeps the selected model, pitch and rate. Its neutral
  * inflection is local to this bank; the Mandarin request remains intact. */
 if(!lexical&&p->neutral_inflection)q.voice[3]=0;
 char phonemes[16384];q.phonemes=phonemes;q.phonemes_capacity=sizeof phonemes;q.context=p;q.span=bank_take_span;q.frame=bank_take_frame;
 struct provider_worker*w=owner_worker;void*previous_worker=reloq61_worker_scope(w?w->english:NULL);void*previous_bank=reloq61_english_bank_scope(p);
 int status=reloq61_generate_with_pauses(&q,&result,c->pause_policy,bank_pause,p);
 reloq61_english_bank_scope(previous_bank);reloq61_worker_scope(previous_worker);
 /* Mandarin reads the levels from the lexical pass, before the
  * English pitch planner has a chance to restore a reduced word. */
 if(lexical&&q.guide&&q.guide->english_score) {
  if(q.guide->words!=p->word_count)return -1;
  for(unsigned i=0;i<q.guide->words;++i)p->pitch_word_stress[i]=q.guide->levels[i];
 }
 return status||p->failed?-1:0;
}
struct reloq61_english_bank *reloq61_english_bank_build(void*state,const char*text)
{
 struct reloq61_english_bank*p=calloc(1,sizeof*p);if(!p)return NULL;
 size_t n=strlen(text);if(n>=sizeof p->text){free(p);return NULL;}memcpy(p->text,text,n+1);p->neutral_inflection=1;
 if(bank_generate(state,p,1)||!p->phone_count||!p->word_count){reloq61_english_bank_free(p);return NULL;}return p;
}
/* The donor ends a word with its own release even when a native Chinese
 * word follows. Shorten that release, rather than discarding the sound or
 * altering Chinese onset and punctuation pauses. Map every acoustic target
 * through the same monotone clock so the full final phone remains audible. */
static int32_t bank_transition_time(int32_t at,int32_t begin,int32_t end,int32_t cut)
{
 if(at<=begin)return at;
 if(at>=end)return at-cut;
 return begin+(int32_t)(((int64_t)(at-begin)*(end-begin-cut)+(end-begin)/2)/(end-begin));
}
static void bank_shorten_release(struct reloq61_english_bank*p)
{
 if(!p->shorten_release||!p->span_count||!p->syllable_count)return;
 int32_t end=p->spans[p->span_count-1].to;
 if(p->pause_to>p->pause_from&&p->pause_from>=0&&p->pause_from<=end)end=(int32_t)p->pause_from;
 int32_t begin=p->syllables[p->syllable_count-1].to,tail=end-begin;
 if(begin<0||tail<4)return;
 int32_t cut=tail/2;if(cut>20)cut=20;
 for(size_t i=0;i<p->span_count;++i){
  struct reloq61_bank_span*s=p->spans+i;
  s->from=bank_transition_time(s->from,begin,end,cut);
  s->to=bank_transition_time(s->to,begin,end,cut);
  for(unsigned k=0;k<62;++k){
   s->curve[k].at_l=bank_transition_time(s->curve[k].at_l,begin,end,cut);
   s->curve[k].at_r=bank_transition_time(s->curve[k].at_r,begin,end,cut);
  }
 }
 if(p->pause_to>p->pause_from){
  p->pause_from=bank_transition_time((int32_t)p->pause_from,begin,end,cut);
  p->pause_to=bank_transition_time((int32_t)p->pause_to,begin,end,cut);
 }
}
int reloq61_english_bank_render(void*state,struct reloq61_english_bank*p,int nonfinal)
{
 if(!p||p->rendering||p->emitted||p->span_count)return -1;
 p->rendering=1;p->nonfinal=nonfinal;int result=bank_generate(state,p,0);p->rendering=0;
 if(!result&&nonfinal)bank_shorten_release(p);
 return result||!p->span_count||!p->atom_count||!p->syllable_count?-1:0;
}

extern int32_t arrayStreamFind(void*,const char*);
extern void reloq61_array_bank_begin(delta_state*,int32_t);
extern int reloq61_array_bank_put(void*,int,int32_t,int32_t);
extern int32_t sendArrayParameters(delta_state*,int32_t,int32_t,int32_t,int32_t,int32_t,int32_t,int32_t,const int32_t*,const int32_t*);
static int32_t bank_value(const struct reloq61_curve*c,int32_t at)
{
 if(c->at_l==c->at_r||c->val_l==c->val_r)return c->val_l;
 float value=(float)(at-c->at_l);value*=(float)(c->val_r-c->val_l);value/=(float)(c->at_r-c->at_l);return (int32_t)((float)c->val_l+value);
}
int reloq61_english_bank_prepare(void *state,const struct reloq61_english_bank *p,int32_t from)
{
 delta_state *d=state;DeltaLang *dl=EVV_AT(DeltaLang*,d->dlang);
 /* Native arrays restart at zero for each new text stretch. Mirror that
  * reset before checking the bank's local monotonic clock. */
 if(!from)reloq61_array_reset(d);
 if(from<dl->at||!p->span_count)return -1;if(from==dl->at)return 0;
 int32_t map[63],defaults[62];map[0]=1;
 for(unsigned k=0;k<62;++k){map[k+1]=k?arrayStreamFind(d,reloq61_parameter_names[k]):-1;defaults[k]=bank_value(p->spans[0].curve+k,0);}
 /* This window completes existing native targets. Keep their interpolation
  * cursors: resetting them discards a Chinese vowel's already-read F0 tail. */
 return sendArrayParameters(d,dl->at,from,1,0,1,0,1,map,defaults)?0:-1;
}
static int32_t bank_final_pitch(const struct reloq61_english_bank *p,int32_t limit)
{
 size_t i=0;while(i+1<p->pitch_count&&p->pitch[i+1].at<=limit)++i;
 if(i+1==p->pitch_count)return p->pitch[i].value;
 const struct reloq61_bank_pitch *a=p->pitch+i,*b=a+1;
 struct reloq61_curve c={a->at,a->value,b->at,b->value};return bank_value(&c,limit);
}
int reloq61_english_bank_emit(void*state,const struct reloq61_english_bank*p,int32_t from,int32_t to)
{
 delta_state*d=state;DeltaLang*dl=EVV_AT(DeltaLang*,d->dlang);struct capture*c=dl->reloq_context;
 if(!dl->reloq_frame||!c||!p||!p->span_count)return -1;
 if(from<dl->at||to<from)return -1;
 int32_t map[63],defaults[62];map[0]=1;for(unsigned k=0;k<62;++k){map[k+1]=k?arrayStreamFind(d,reloq61_parameter_names[k]):-1;defaults[k]=bank_value(p->spans[0].curve+k,0);}
 /* The preceding Chinese word may retain a bounded acoustic tail. Emit
  * that tail in its own clock before replacing any future targets. */
 if(from>dl->at&&!sendArrayParameters(d,dl->at,from,1,0,1,0,1,map,defaults))return -1;
 int32_t limit=p->spans[p->span_count-1].to;if(p->trim_pause&&p->pause_to>p->pause_from)limit=(int32_t)p->pause_from;
 if(limit<=0||from>INT32_MAX-limit||to-from!=limit)return -1;
 reloq61_array_bank_begin(d,from);
 for(unsigned k=1;k<62;++k){int stream=map[k+1];if(stream<0)continue;
  if(k==1&&p->pitch_count){
   if(!reloq61_array_bank_put(d,stream,from,p->pitch[0].value))return -1;
   for(size_t i=0;i<p->pitch_count;++i)if(p->pitch[i].at>=0&&p->pitch[i].at<=limit&&!reloq61_array_bank_put(d,stream,from+p->pitch[i].at,p->pitch[i].value))return -1;
   if(!reloq61_array_bank_put(d,stream,from+limit,bank_final_pitch(p,limit)))return -1;continue;
  }
  int32_t last_at=0,last_value=bank_value(p->spans[0].curve+k,0);
  if(!reloq61_array_bank_put(d,stream,from,last_value))return -1;
  const struct reloq61_curve*last_curve=p->spans[0].curve+k;
  for(size_t i=0;i<p->span_count;++i){const struct reloq61_bank_span*s=p->spans+i;if(s->from>=limit)break;const struct reloq61_curve*q=s->curve+k;last_curve=q;
   int32_t times[2]={q->at_l,q->at_r},values[2]={q->val_l,q->val_r};
   for(unsigned j=0;j<2;++j){int32_t at=times[j],value=values[j];if(at<last_at||at<0||at>limit||(at==last_at&&value==last_value))continue;if(!reloq61_array_bank_put(d,stream,from+at,value))return -1;last_at=at;last_value=value;}
  }
  int32_t value=bank_value(last_curve,limit);if((last_at!=limit||last_value!=value)&&!reloq61_array_bank_put(d,stream,from+limit,value))return -1;
 }
 int32_t previous_volume=dl->reloq_volume;
 dl->reloq_volume=p->wpm>0&&p->wpm<20?
     10000+c->q->voice[7]*100+20+p->wpm:p->spans[0].volume;
 int sent=sendArrayParameters(d,from,from+limit,1,1,1,0,1,map,defaults);
 if(p->wpm>0&&p->wpm<20)dl->reloq_volume=previous_volume;
 if(!sent)return -1;
 /* A following native window may restart its cursors. Leave the exact
  * boundary values queued so that its first interpolation is continuous. */
 for(unsigned k=1;k<62;++k)if(map[k+1]>=0){const struct reloq61_curve*last=p->spans[0].curve+k;for(size_t i=0;i<p->span_count&&p->spans[i].from<limit;++i)last=p->spans[i].curve+k;if(!reloq61_array_bank_put(d,map[k+1],from+limit,(k==1&&p->pitch_count)?bank_final_pitch(p,limit):bank_value(last,limit)))return -1;}


 if(!p->trim_pause){
  c->english_sentence_pending=1;
  if(p->pause_to>p->pause_from&&c->pause)c->pause(c->pause_context,c->clock_base+from+p->pause_from,c->clock_base+from+p->pause_to,c->clock_base+from+p->pause_to,pause_source(c),pause_factor(d));
 }
 return 0;
}
static int generate_core_impl(const struct reloq61_request *,struct reloq61_result *,reloq61_phoneme_sink,void *);
static int generate_core(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context)
{
    struct reloq61_english_sr_scope saved_sr=
        reloq61_english_sr_scope((struct reloq61_english_sr_scope){0});
    reloq61_interval_filter saved_filter=
        reloq61_interval_filter_scope(reloq61_english_sr_interval);
    struct reloq61_german_final_a saved=reloq61_german_final_scope((struct reloq61_german_final_a){0});
    int result=generate_core_impl(q,r,sink,context);
    reloq61_interval_filter_scope(saved_filter);
    reloq61_english_sr_scope(saved_sr);
    struct reloq61_german_final_a used=reloq61_german_final_scope(saved);
    if(used.failed){r->error=1;result=-1;}
    reloq61_german_final_dispose(used);
    return result;
}
/* Text normalization projects both public indices and word-volume positions
 * through the same source map, including English clocks and Greek names. */
static struct reloq61_mark *project_marks(const struct reloq61_mark *input,
    size_t count,const size_t *map,size_t length)
{
    if(!count)return NULL;
    if(!input||count>SIZE_MAX/sizeof *input)return NULL;
    struct reloq61_mark *out=malloc(count*sizeof *out);
    if(!out)return NULL;
    for(size_t i=0;i<count;++i) {
        if(input[i].offset>length){free(out);return NULL;}
        out[i]=input[i];out[i].offset=map[input[i].offset];
    }
    return out;
}
/* Greek and Catalan render character names as phonetic groups. A word
 * position inside a group is in the expanded text, while the pause
 * classifier still reads the source. Undo the projection after removing
 * provider indices and before looking up the user's duration. */
struct projected_pause {
    const size_t *map;
    size_t length;
    pause_sink sink;
    void *context;
};
static void source_pause(void *context,int64_t from,int64_t to,int64_t after,
                         size_t position,int32_t factor)
{
    const struct projected_pause *p=context;
    size_t lo=0,hi=p->length+1;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        if(p->map[mid]<=position)lo=mid+1;else hi=mid;
    }
    p->sink(p->context,from,to,after,lo?lo-1:0,factor);
}
static int projected_generate(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context,char *text,size_t *map)
{
    size_t length=strlen(q->text);
    struct reloq61_mark *marks=project_marks(q->marks,q->mark_count,map,length);
    struct reloq61_mark *volumes=project_marks(q->controls,q->control_count,map,length);
    int result=-1;
    if((!q->mark_count||marks)&&(!q->control_count||volumes)) {
        struct reloq61_request request=*q;
        request.text=text;request.marks=marks;request.controls=volumes;
        struct projected_pause pause={map,length,pause_request.sink,pause_request.context};
        if(pause.sink && pause_request.policy==3 &&
           (q->language==0x120000||q->language==RELOQ61_CATALAN)) {
            pause_request.sink=source_pause;
            pause_request.context=&pause;
        }
        result=generate_core(&request,r,sink,context);
        pause_request.sink=pause.sink;
        pause_request.context=pause.context;
    }
    free(text);free(map);free(marks);free(volumes);return result;
}
static int english_clock_generate(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context)
{
    initialize();
    char *text=NULL;size_t *map=NULL;
    int projected=reloq61_english_clock_text(q->text,q->annotations,q->language,&text,&map);
    if(projected<0)return -1;
    if(!projected)return generate_core(q,r,sink,context);
    return projected_generate(q,r,sink,context,text,map);
}
static int german_clock_generate(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context)
{
    initialize();
    char *text=NULL;size_t *map=NULL;
    int projected=reloq61_german_clock_text(q->text,q->annotations,q->language,&text,&map);
    if(projected<0)return -1;
    if(!projected)return generate_core(q,r,sink,context);
    return projected_generate(q,r,sink,context,text,map);
}
/* The Greek frontend may add prominence controls taken from the English
 * analyzer. They must not disable Greek's own stress rules elsewhere in a
 * mixed utterance. Only a control supplied by the caller has that effect. */
static _Thread_local int greek_user_prominence=-1;
static int greek_source_prominence(const struct reloq61_request *q)
{
    if(!q->annotations)return 0;
    const char *text=q->text;size_t n=strlen(text);
    for(size_t i=0;i<n;++i)if(text[i]=='`') {
        size_t back=i;while(back&&text[back-1]=='\\')--back;
        if((i-back)&1)continue;
        struct reloq_inline_tag tag=reloq_inline_tag_read((const unsigned char *)text+i,n-i,0);
        if(tag.kind==RELOQ_TAG_PROMINENCE)return 1;
        if(tag.length)i+=tag.length-1;
    }
    return 0;
}
static int greek_symbol_in_dictionary(void *context,uint32_t cp)
{
    struct provider_worker *worker=context;
    if(!worker||!worker->dictionary)return 0;
    unsigned char value=0;
    if(cp>0&&cp<128)value=(unsigned char)cp;
    else if(cp>=0xa0&&cp<=0xff)value=(unsigned char)cp;
    else switch(cp) {
        case 0x20ac:value=0x80;break;case 0x2022:value=0x95;break;
        case 0x2122:value=0x99;break;case 0x2030:value=0x89;break;
        case 0x2dc:value=0x98;break;default:return 0;
    }
    char key[2]={(char)value,0};
    for(int volume=0;volume<3;++volume)
        if(es_engsynDictLookup(worker->dictionary,volume,key))return 1;
    return 0;
}
/* Ask the active native SPR parser before altering an explicitly typed
 * phonetic group. A valid group produces one SPR word; an invalid group is
 * instead read as several character names. On errors leave the text alone. */
static int native_valid_spr(void *context,const char *text,size_t length)
{
    if(!context||length<2||length>1024)return -1;
    char input[1025],phonemes[16384];memcpy(input,text,length);input[length]=0;
    struct reloq61_request q=*(const struct reloq61_request *)context;
    struct reloq61_result r;
    q.text=input;q.annotations=1;q.phonemes_only=1;
    q.phonemes=phonemes;q.phonemes_capacity=sizeof phonemes;
    q.marks=NULL;q.mark_count=0;q.index=NULL;q.frame=NULL;q.span=NULL;
    q.controls=NULL;q.control_count=0;q.control=NULL;q.context=NULL;q.phoneme_indices=0;
    int policy=pause_request.policy;pause_sink sink=pause_request.sink;
    void *pause_context=pause_request.context;
    pause_request.policy=0;pause_request.sink=NULL;pause_request.context=NULL;
    int status=generate_core(&q,&r,NULL,NULL);
    pause_request.policy=policy;pause_request.sink=sink;pause_request.context=pause_context;
    if(status||r.error||r.unsupported)return -1;
    unsigned groups=0;
    for(const char *p=phonemes;(p=strstr(p,"`["))!=NULL;p+=2)++groups;
    return groups==1?1:groups>1?0:-1;
}
static int greek_generate(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context)
{
    char *expanded=NULL,*text=NULL;size_t *first=NULL,*map=NULL;
    struct provider_worker *worker=owner_worker&&owner_worker->language==0x120000?owner_worker:NULL;
    int projected=reloq_greek_symbol_text(q->text,q->annotations,greek_symbol_in_dictionary,
                                          worker,native_valid_spr,(void *)q,&expanded,&first);
    if(projected<0)return -1;
    const char *source=projected?expanded:q->text;
    if(reloq_greek_text(source,q->annotations,greek_english,(void *)q,&text,&map)) {
        free(expanded);free(first);return -1;
    }
    if(projected) {
        size_t n=strlen(q->text),expanded_n=strlen(expanded);
        for(size_t i=0;i<=n;++i) {
            if(first[i]>expanded_n){free(expanded);free(first);free(text);free(map);return -1;}
            first[i]=map[first[i]];
        }
        free(map);map=first;free(expanded);
    }
    struct reloq61_request request=*q;request.annotations=1;
    int saved=greek_user_prominence;greek_user_prominence=greek_source_prominence(q);
    int result=projected_generate(&request,r,sink,context,text,map);
    greek_user_prominence=saved;return result;
}

const char *reloq61_ca_entry(const unsigned char *key,size_t size)
{
    struct provider_worker *w=owner_worker;
    if(!w||w->language!=RELOQ61_CATALAN||!w->dictionary||size>=128)return NULL;
    char word[128];
    memcpy(word,key,size);word[size]=0;
    for(int volume=0;volume<3;++volume) {
        const char *entry=es_engsynDictLookup(w->dictionary,volume,word);
        if(entry)return entry;
    }
    return NULL;
}

static int catalan_generate(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context)
{
    char *text=NULL;
    size_t *map=NULL;
    initialize();
    memset(r,0,sizeof *r);
    if(reloq61_ca_text(q->text,q->annotations,!text_options.dictionary_disabled,
                       native_valid_spr,(void *)q,&text,&map))return -1;
    struct reloq61_request request=*q;
    request.annotations=1;
    return projected_generate(&request,r,sink,context,text,map);
}

int reloq61_generate(const struct reloq61_request *q,struct reloq61_result *r)
{
    if(q&&r&&q->text&&q->language==RELOQ61_CATALAN)return catalan_generate(q,r,NULL,NULL);
    if(q&&r&&q->language==0x120000){initialize();memset(r,0,sizeof *r);return greek_generate(q,r,NULL,NULL);}
    if(q&&r&&q->text&&(q->language==0x10000||q->language==0x10001))
        return english_clock_generate(q,r,NULL,NULL);
    if(q&&r&&q->text&&q->language==0x40000)
        return german_clock_generate(q,r,NULL,NULL);
    return generate_core(q,r,NULL,NULL);
}
int reloq61_generate_phonemes(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context)
{
    if(!q||!r||!q->phonemes_only||!sink)return -1;
    struct reloq61_request request=*q;request.phonemes=NULL;request.phonemes_capacity=0;
    if(request.text&&request.language==RELOQ61_CATALAN)return catalan_generate(&request,r,sink,context);
    if(request.language==0x120000) {
        initialize();memset(r,0,sizeof *r);return greek_generate(&request,r,sink,context);
    }
    if(request.text&&(request.language==0x10000||request.language==0x10001))
        return english_clock_generate(&request,r,sink,context);
    if(request.text&&request.language==0x40000)
        return german_clock_generate(&request,r,sink,context);
    return generate_core(&request,r,sink,context);
}

/* The Greek and Catalan text frontends emit one closed SPR group per word. Those
 * groups describe pronunciation and do not leave an annotation mode set.
 * Any other tag, including explicit user controls and spelling modes, keeps
 * the conservative full-reset path. */
static int closed_spr_only(const char *text)
{
    int found=0;const char *p=text;
    while((p=strchr(p,'`'))!=NULL) {
        if(p[1]!='[')return 0;
        const char *end=strchr(p+2,']');
        if(!end||memchr(p+2,'`',(size_t)(end-(p+2))))return 0;
        found=1;p=end+1;
    }
    return found;
}
static int generate_core_impl(const struct reloq61_request *q,struct reloq61_result *r,
    reloq61_phoneme_sink sink,void *context)
{
    struct capture c;OldInst *h;delta_state *d;DeltaLang *dl;
    int16_t pcm[4096];size_t begin=0,n;int ok=1;
    if(!q||!r||!q->text||(q->mark_count&&!q->marks)||
       (q->sample_rate && q->sample_rate!=8000 && q->sample_rate!=11025))return -1;
    memset(r,0,sizeof *r);memset(&c,0,sizeof c);c.q=q;c.r=r;
    if(q->language==0x120000&&greek_user_prominence>=0)
        c.greek_explicit_prominence=greek_user_prominence;
    else if(q->language==0x120000) {
        for(const char *p=q->text;(p=strchr(p,'`'))!=NULL;++p)
            if(p[1]>='0'&&p[1]<='2'){c.greek_explicit_prominence=1;break;}
    }
    c.phoneme_sink=sink;c.phoneme_context=context;
    c.pause_policy=pause_request.policy;c.pause=pause_request.sink;c.pause_context=pause_request.context;
    if(q->phonemes && q->phonemes_capacity)q->phonemes[0]=0;
    struct provider_worker *worker=owner_worker&&owner_worker->language==q->language?owner_worker:NULL;
    int annotated=strchr(q->text,'`')!=NULL;
    int reusable_text=!annotated||((q->language==0x120000||q->language==RELOQ61_CATALAN)&&closed_spr_only(q->text));
    int controls_changed=worker&&(worker->last_phonemes!=q->phonemes_only||
        worker->last_annotations!=q->annotations||worker->last_sample_rate!=q->sample_rate||
        worker->last_text_options.dictionary_disabled!=text_options.dictionary_disabled||
        worker->last_text_options.phrase_prediction!=text_options.phrase_prediction||
        worker->last_text_options.original_questions!=text_options.original_questions||
        memcmp(worker->last_voice,q->voice,sizeof worker->last_voice));
    /* The private planner has no user text, indexes or dictionary. A
     * complete, closed score can run as the next utterance with its
     * existing audio configuration. Each call still processes all the
     * syllables and calculates fresh timing, accents and pitch. Inline
     * voice tags and errors require the normal full reset. */
    int clean_guide=pitch_guide_request(q)&&(!annotated||closed_spr_only(q->text));
    int ready_guide=clean_guide&&worker&&worker->guide_ready&&!controls_changed;
    /* English duration rules carry state across phrases. Spanish does
     * so for the closing tone of an aside, represented in a guide by
     * a ')' before a separate stop. Start those scores with fresh rule
     * state and voice controls without reloading the language. */
    int family=q->language>>16;
    int restart_rules=ready_guide&&(family==1||(family==2&&strchr(q->text,')')));
    int reset=worker&&(ready_guide?restart_rules:!worker->prepared||annotated||controls_changed);
    int recover=worker&&worker->recoverable_cancel&&reusable_text&&!controls_changed;
    int prepared=worker&&worker->handle&&!reset;
    initialize();h=worker?worker->handle:NULL;
    void *previous_inline=reloq61_inline_scope(h?&((ECIinstance *)h->fresh)->queue:NULL);
    if(h) {
        /* Restore the complete engine environment before reuse, including
           annotation/spelling modes changed by the preceding text. */
        eo_registerCallback(h,NULL,NULL);
        eo_clearInput(h);
        int reset_error=0;
        if(reset) {
            struct SynthThread *thread=((ECIinstance *)h->fresh)->thread;
            delta_state *machine=thread?ew_machine(thread->engine):NULL;
            int error=machine?getEngsynError(machine):0;
            if(restart_rules&&!error)
                reset_error=stl_stop(thread);
            else if(recover && (error==-3||error==-7))
                reset_error=stl_stop_after_cancel(thread);
            else reset_error=api_reset(h->fresh,q->language);
        }
        if(reset_error) {
            reloq61_inline_scope(NULL);release_handle(worker,h);h=NULL;
        }
        else if(reset) {
            /* 6.1 intentionally sends voice settings only on change, even
               when ready is set. Reset its controller's sent-value state
               to the same defaults as the freshly reset native engine. */
            restore_controller(worker);
        }
    }
    if(!h) {
        h=eo_newEx(q->language);
        if(worker&&h) {
            memcpy(worker->env,h->env,sizeof h->env);
            memcpy(worker->env_saved,h->env_saved,sizeof h->env_saved);
            memcpy(worker->voice,h->voice,sizeof h->voice);
            memcpy(worker->voice_saved,h->voice_saved,sizeof h->voice_saved);
            worker->ready=h->ready;worker->ready2=h->ready2;
            worker->wideband=h->wideband;worker->wideband_sent=h->wideband_sent;
            worker->pauses=h->pauses;worker->pauses_sent=h->pauses_sent;
        }
    }
    if(worker)worker->handle=h;
    if(worker){worker->prepared=0;worker->guide_ready=0;worker->recoverable_cancel=0;}
    if(!h){reloq61_inline_scope(previous_inline);r->error=100;return -1;}
    /* Drain constructor messages before moving this private instance onto
       the already serialized host worker. The engine setup and message
       bodies remain identical to the ordinary ECI path. */
    if(!es_synchronize(h)) {
        release_handle(worker,h);
        reloq61_inline_scope(previous_inline);r->error=102;return -1;
    }
    d=ew_machine(((ECIinstance *)h->fresh)->thread->engine);
    c.thread=((ECIinstance *)h->fresh)->thread;
    if(!d){r->error=101;release_handle(worker,h);reloq61_inline_scope(previous_inline);return -1;}
    reloq61_inline_scope(&((ECIinstance *)h->fresh)->queue);
    if(worker&&dictionary_bind(worker,d)) {
        dictionary_clear(worker);
        r->error=103;release_handle(worker,h);reloq61_inline_scope(previous_inline);return -1;
    }
    dl=EVV_AT(DeltaLang *,d->dlang);
    /* The private host owns PCM and starts each request's clock at zero.
       The native device would otherwise retain its preceding absolute
       sample/index watermark even though its array clock restarts. */
    reloq61_array_reset(d);
    r->unsupported=dl->unsupported61;
    dl->reloq_frame=frame;dl->reloq_context=&c;
    c.index_original=dl->device->index_cb;c.index_data=dl->device->index_data;
    dl->device->index_cb=(void *)index_at;dl->device->index_data=&c;
    eo_registerCallback(h,(void *)message,&c);
    ok=prepared?1:configure(h,q,worker?worker->pcm:pcm);
    n=strlen(q->text);
    int metadata=!(q->phonemes_only&&q->phoneme_indices);
    for(size_t j=0;j<q->mark_count;++j) {
        if(q->marks[j].offset>n || (j&&q->marks[j].offset<q->marks[j-1].offset))ok=0;
        if(q->marks[j].pitch>=0)metadata=0;
    }
    if(metadata) {
        c.metadata=1;
        c.acoustic_marks=q->span!=NULL;c.source_length=n;c.source_has_spr=strstr(q->text,"`[")!=NULL;
        /* synthesizingWord is a lexical lookahead callback. Several weak
         * words can be reported before the preceding acoustic word has
         * emitted its arrays; applying a setter there lets a later reset
         * erase it. Queue private ECI indices at the already admitted word
         * boundaries instead. sendArrayParameters delivers those indices
         * at the actual acoustic boundary, in the same native utterance.
         * Word-boundary public indices use that same clock. Interior marks
         * and explicit phonetic annotations retain source metadata so a
         * token, number or SPR group is never split by an index.
         */
        if(q->control_count>(size_t)INT32_MAX)ok=0;
        size_t mark=0,control=0;
        while(ok) {
            while(mark<q->mark_count&&!acoustic_mark(&c,mark))++mark;
            if(mark==q->mark_count&&control==q->control_count)break;
            int is_mark=control==q->control_count ||
                (mark<q->mark_count&&q->marks[mark].offset<=q->controls[control].offset);
            size_t at=is_mark?q->marks[mark].offset:q->controls[control].offset;
            int32_t payload=is_mark?q->marks[mark++].index:INT32_MAX-(int32_t)control++;
            if(at<begin||at>n){ok=0;break;}
            char *part=malloc(at-begin+1);
            if(!part){ok=0;break;}
            memcpy(part,q->text+begin,at-begin);part[at-begin]=0;
            if(*part)ok=et_addText(h,part);
            free(part);
            if(ok)ok=et_insertIndex(h,payload);
            begin=at;
        }
        if(ok&&n>begin)ok=et_addText(h,q->text+begin);
    }
    /* Explicit provider pitch annotations are the legacy adapter route.
       Production ReLoq pitch changes use metadata and its own renderer. */
    for(size_t j=0;!metadata&&j<q->mark_count && ok;++j) {
        const struct reloq61_mark *m=q->marks+j;
        if(m->offset<begin||m->offset>n){ok=0;break;}
        char *part=malloc(m->offset-begin+1);
        if(!part){ok=0;break;}
        memcpy(part,q->text+begin,m->offset-begin);part[m->offset-begin]=0;
        if(*part)ok=et_addText(h,part);free(part);
        if(m->pitch>=0) {
            char control[32];
            if(m->pitch>100){ok=0;break;}
            /* Queue a pitch annotation within the same phrase. Changing
               the host voice here would finish the preceding text stretch
               and change its timing as well as its pitch. */
            snprintf(control,sizeof control,"`vb%d ",m->pitch);
            ok=et_addText(h,control)&&ok;
        }
        if(m->index>=0)ok=et_insertIndex(h,m->index)&&ok;
        begin=m->offset;
    }
    if(!metadata && ok && n>begin)ok=et_addText(h,q->text+begin);
    /* These 6.1 modules report consumed input through synthesizingWord.
       Explicitly wire that route for the private provider; capability
       negotiation inherited from the 4.3 host otherwise leaves it quiet
       and holds every source index until the final flush. */
    if(!q->phonemes_only) {
        ELOQ_CB(d,0x14)=(void *)stb_staticWordCallback;
        ELOQ_CB(d,0x18)=((ECIinstance *)h->fresh)->thread;
    }
    if(ok) {
        if(q->phonemes_only)ok=ev_generatePhonemes(h,sizeof c.phon,c.phon);
        else ok=et_synthesize(h)&&es_synchronize(h);
    }
    if(ok&&c.metadata&&q->index)
        while(c.next_mark<q->mark_count) {
            size_t ordinal=c.next_mark++;
            const struct reloq61_mark *m=q->marks+ordinal;
            if(acoustic_mark(&c,ordinal))continue;
            if(m->index>=0)report_index(&c,m->index,r->ticks);
        }
    for(size_t i=0;i<c.bank_count;++i)reloq61_english_bank_free(c.banks[i]);
    free(c.banks);
    free(c.aragonese_elisions);
    if(dl->unsupported61)r->unsupported=dl->unsupported61;
    dl->reloq_frame=0;dl->reloq_context=0;
    dl->device->index_cb=c.index_original;dl->device->index_data=c.index_data;
    eo_registerCallback(h,NULL,NULL);
    if(worker && r->error==2 && !r->unsupported && reloq61_cancel_requested()) {
        /* A host-requested stop during audio delivery is not a corrupt
         * engine. Preserve its instance and immutable dictionaries; the
         * next caller performs the existing full reset before reuse. */
        worker->prepared=0;
        /* The first request can be interrupted before prepare_next has ever
         * run. Its render callback runs only after configuration and
         * dictionary binding; retain those exact controls as well. */
        worker->recoverable_cancel=reusable_text&&metadata;
        if(worker->recoverable_cancel)remember_controls(worker,q);
    } else if(!worker || !ok || r->error || r->unsupported) {
        release_handle(worker,h);
    } else if(clean_guide&&metadata&&!reloq61_cancel_requested()) {
        worker->guide_ready=1;
        remember_controls(worker,q);
    } else if(!q->guide&&!annotated&&metadata) {
        /* Prime only ordinary reader input. */
        if(!prepare_next(worker,q))release_handle(worker,h);
    }
    reloq61_inline_scope(previous_inline);
    if(r->unsupported)return 1;
    return ok&&!r->error?0:-1;
}
int reloq61_generate_with_pauses(const struct reloq61_request *q,struct reloq61_result *r,
    int policy,pause_sink sink,void *context)
{
    int previous_policy=pause_request.policy;pause_sink previous_sink=pause_request.sink;
    void *previous_context=pause_request.context;
    pause_request.policy=policy;pause_request.sink=sink;pause_request.context=context;
    int status=reloq61_generate(q,r);
    pause_request.policy=previous_policy;pause_request.sink=previous_sink;pause_request.context=previous_context;
    return status;
}
