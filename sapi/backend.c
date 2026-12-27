/* Synthesize on SAPI's caller thread and deliver each native PCM block
 * directly to its site. Each caller owns its initialized ECI contexts. */
#include "settings.h"
#define RELOQ_SSML_UNIT WCHAR
#include "reloq_ssml.h"
#define RELOQ_ECI_STATIC
#include "reloq_eci.h"
#include "reloq_voice_controls.h"
#include "speed.h"
#include "pitch.h"
#include "pitch_probe.h"
#include "speech_dictionary.h"
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>
#include <wctype.h>
#ifdef RELOQ_SAPI_TEST_HOST
#include <pthread.h>
#endif

struct core_api {
    HMODULE module;
    ECIHand (ECICALL *new_ex)(int);
    ECIHand (ECICALL *destroy)(ECIHand);
    void (ECICALL *callback)(ECIHand,ECICallback,void *);
    int (ECICALL *buffer)(ECIHand,int,short *);
    int (ECICALL *set)(ECIHand,int,int);
    int (ECICALL *set_voice)(ECIHand,int,int,int);
    int (ECICALL *add)(ECIHand,const void *,size_t,int);
    int (ECICALL *index)(ECIHand,int);
    int (ECICALL *pitch)(ECIHand,int);
    int (ECICALL *synthesize)(ECIHand);
    int (ECICALL *stop)(ECIHand);
    int (ECICALL *clear)(ECIHand);
    int (ECICALL *dictionary)(ECIHand,const char *);
};
static struct core_api core;
static INIT_ONCE core_once=INIT_ONCE_STATIC_INIT;
static BOOL CALLBACK load_core(PINIT_ONCE once,PVOID unused,PVOID *context)
{
    (void)once;(void)unused;(void)context;
    WCHAR path[2048];if(!sapi_module_path(path,2048,L"eci.dll"))return FALSE;
    core.module=LoadLibraryExW(path,NULL,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
    if(!core.module)return FALSE;
#define LOAD(field,name) do {FARPROC p=GetProcAddress(core.module,name); \
    if(!p)goto fail;memcpy(&core.field,&p,sizeof p);}while(0)
    LOAD(new_ex,"eciNewEx");LOAD(destroy,"eciDelete");LOAD(callback,"eciRegisterCallback");
    LOAD(buffer,"eciSetOutputBuffer");LOAD(set,"eciSetParam");LOAD(set_voice,"eciSetVoiceParam");LOAD(add,"eciAddTextUtf8");
    LOAD(index,"eciInsertIndex");LOAD(pitch,"eciInsertPitch");LOAD(synthesize,"eciSynthesize");
    LOAD(stop,"eciStop");LOAD(clear,"eciClearInput");LOAD(dictionary,"eciSetDictionaryPath");
#undef LOAD
    /* The initialized provider owns process/thread-local lookup state. Keep
     * its adapter mapped until process exit; per-voice workers still close. */
    HMODULE pinned=NULL;
    if(!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_PIN|GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
        (LPCWSTR)&core_once,&pinned))goto fail;
    InterlockedIncrement(&sapi_locks);
    return TRUE;
fail:FreeLibrary(core.module);memset(&core,0,sizeof core);return FALSE;
}
struct packet {int type;ULONG bytes,volume;SPEVENT event;HRESULT result;short pcm[512];};
struct job {
    struct sapi_settings settings;const SPVTEXTFRAG *fragments;
    DWORD flags,rate;LONG speed;USHORT volume;ULONGLONG interest;
};
static int job_speed(const struct job *job,LONG adjustment)
{
    return job->settings.speed_override?(int)job->settings.speed_value:
        sapi_native_speed(job->speed,adjustment,job->settings.boost);
}
struct bookmark {struct bookmark *next;WCHAR text[];};
struct output;
struct sapi_backend {
    volatile LONG cancel,busy;
    struct job job;int warming,cached;
    int dialect;ULONG fragment_volume;ECIHand handle;short pcm[512];
    struct output *output;
    SPEVENT *events;size_t event_count,event_capacity;
    struct bookmark *bookmarks;
    int dictionary_ready;WCHAR dictionary_path[2048];
    struct reloq_nvda_speech *speech_dictionary;
    WCHAR speech_path[2048];unsigned speech_profile;int speech_ready;
    WIN32_FILE_ATTRIBUTE_DATA dictionary_files[6];
    HANDLE dictionary_watch;FILETIME dictionary_directory_created;
};
static int output_pcm(struct output *,const short *,size_t,ULONG);
static int output_event(struct output *,SPEVENT);
static void cancel_backend(struct sapi_backend *b)
{
    if(InterlockedExchange(&b->cancel,1))return;
    /* The owner stops inside its next callback; a completed render needs no stop. */
}
static int put(struct sapi_backend *b,const struct packet *packet)
{
    if(InterlockedCompareExchange(&b->cancel,0,0)||!b->output)return 0;
    if(packet->type==1)return output_pcm(b->output,packet->pcm,packet->bytes/2,packet->volume);
    if(packet->type==2)return output_event(b->output,packet->event);
    return 0;
}
static int ECICALL callback(ECIHand handle,int message,int value,void *context)
{
    struct sapi_backend *b=context;
    /* Startup preflight deliberately has no SAPI site or audible output. */
    if(b->warming)return InterlockedCompareExchange(&b->cancel,0,0)?eciDataAbort:eciDataProcessed;
    if(InterlockedCompareExchange(&b->cancel,0,0)){core.stop(handle);return 0;}
    int ok=1;
    if(message==RELOQ_ECI_WAVEFORM_BUFFER){
        if(value<0||value>512)return 0;
        ok=output_pcm(b->output,b->pcm,(size_t)value,b->fragment_volume);
    }else if(message==RELOQ_ECI_INDEX_REPLY){
        if(value<1||(size_t)value>b->event_count)return 0;
        ok=output_event(b->output,b->events[value-1]);
    }else return 1;
    if(!ok && InterlockedCompareExchange(&b->cancel,0,0))core.stop(handle);
    return ok;
}
struct output {
    struct sapi_backend *backend;ISpTTSEngineSite *site;
    ULONGLONG offset;USHORT volume;ULONG fragment_volume;DWORD rate;
    short pending[4096];size_t count;HRESULT result;
};
static int output_actions(struct output *o)
{
    struct sapi_backend *b=o->backend;
    if(InterlockedCompareExchange(&b->cancel,0,0))return 0;
    DWORD flags=o->site->lpVtbl->GetActions(o->site);
    if(flags&SPVES_SKIP){SPVSKIPTYPE kind;LONG count=0;
        if(SUCCEEDED(o->site->lpVtbl->GetSkipInfo(o->site,&kind,&count)))o->site->lpVtbl->CompleteSkip(o->site,0);
        cancel_backend(b);}
    if(flags&SPVES_ABORT)cancel_backend(b);
    if((flags&SPVES_VOLUME)&&!b->job.settings.volume_override){USHORT volume=o->volume;
        if(SUCCEEDED(o->site->lpVtbl->GetVolume(o->site,&volume)))o->volume=volume>100?100:volume;}
    return !InterlockedCompareExchange(&b->cancel,0,0);
}
static int output_flush(struct output *o)
{
    size_t samples=o->count;o->count=0;if(!samples)return 1;
    if(!output_actions(o))return 0;
    ULONG bytes=(ULONG)samples*2,at=0;
    while(at<bytes){ULONG written=0;
        HRESULT hr=o->site->lpVtbl->Write(o->site,(BYTE *)o->pending+at,bytes-at,&written);
        if(!output_actions(o))return 0;
        if(hr!=S_OK||!written||written>bytes-at||(written&1)){
            o->result=FAILED(hr)?hr:hr==S_OK?E_FAIL:S_OK;cancel_backend(o->backend);return 0;}
        at+=written;o->offset+=written;
    }
    return 1;
}
static int output_pcm(struct output *o,const short *pcm,size_t samples,ULONG fragment_volume)
{
    if(!output_actions(o))return 0;
    o->fragment_volume=fragment_volume;
    while(samples){
        /* SAPI consumers such as NVDA wait for an initial 50 ms before
         * feeding the device. Deliver that reserve in one synchronous
         * Write instead of crossing COM once per short native frame. The
         * subsequent 20-ms batches bound cancellation and keep streaming. */
        size_t initial=((size_t)o->rate+19)/20;
        size_t already=(size_t)(o->offset/2);
        size_t target=already<initial?initial-already:((size_t)o->rate+49)/50;
        if(!target)target=1;if(target>4096)target=4096;
        size_t room=target>o->count?target-o->count:0;
        if(!room){if(!output_flush(o))return 0;continue;}
        size_t n=samples<room?samples:room;
        if(o->volume==100&&fragment_volume==100)memcpy(o->pending+o->count,pcm,n*sizeof *pcm);
        else for(size_t i=0;i<n;++i)o->pending[o->count+i]=(short)((int64_t)pcm[i]*o->volume*fragment_volume/10000);
        o->count+=n;pcm+=n;samples-=n;
        if(o->count==target&&!output_flush(o))return 0;
    }
    return 1;
}
static int output_event(struct output *o,SPEVENT event)
{
    if(!output_flush(o)||!output_actions(o))return 0;
    event.ullAudioStreamOffset=o->offset;
    HRESULT hr=o->site->lpVtbl->AddEvents(o->site,&event,1);
    if(FAILED(hr)){o->result=hr;cancel_backend(o->backend);return 0;}return 1;
}
static struct bookmark *bookmark_copy(LPCWSTR text,size_t length)
{
    if(length>(SIZE_MAX-sizeof(struct bookmark))/sizeof(WCHAR)-1)return NULL;
    struct bookmark *mark=malloc(sizeof *mark+(length+1)*sizeof(WCHAR));if(!mark)return NULL;
    memcpy(mark->text,text,length*sizeof(WCHAR));mark->text[length]=0;return mark;
}
static int event_mark(struct sapi_backend *b,WORD kind,ULONG offset,ULONG length,LPCWSTR name)
{
    if(!(b->job.interest&((ULONGLONG)1<<kind)))return 1;
    if(b->event_count>=INT_MAX)return 0;
    if(b->event_count==b->event_capacity){size_t n=b->event_capacity?b->event_capacity*2:64;
        if(n>SIZE_MAX/sizeof *b->events)return 0;
        void *p=realloc(b->events,n*sizeof *b->events);if(!p)return 0;
        b->events=p;b->event_capacity=n;}
    SPEVENT event={0};event.eEventId=kind;
    if(kind==SPEI_TTS_BOOKMARK){event.elParamType=SPET_LPARAM_IS_STRING;
        struct bookmark *mark=bookmark_copy(name,length);if(!mark)return 0;
        mark->next=b->bookmarks;b->bookmarks=mark;
        event.wParam=(WPARAM)wcstoul(mark->text,NULL,10);event.lParam=(LPARAM)mark->text;
    }else{event.elParamType=SPET_LPARAM_IS_UNDEFINED;event.wParam=length;event.lParam=offset;}
    b->events[b->event_count++]=event;
    return core.index(b->handle,(int)b->event_count);
}
static int add_wide(struct sapi_backend *b,const WCHAR *text,size_t length,int spell)
{
    if(!length)return 1;
    if(length>INT_MAX)return 0;
    int n=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,text,(int)length,NULL,0,NULL,NULL);
    if(n<=0)return 0;
    char local[512];char *utf8=(size_t)n<=sizeof local?local:malloc((size_t)n);if(!utf8)return 0;
    int ok=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,text,(int)length,utf8,n,NULL,NULL)==n&&
        core.add(b->handle,utf8,(size_t)n,spell);
    if(utf8!=local)free(utf8);return ok;
}
/* eciSetDictionaryPath explicitly reloads the language as well as its .dic
 * files. Preserve initialized linguistic state while file metadata stays
 * unchanged. This retains no text, pronunciation or audio result. */
static HRESULT dictionary(struct sapi_backend *b,const struct sapi_settings *s)
{
    WCHAR path[2048]=L"";WIN32_FILE_ATTRIBUTE_DATA files[6]={0};
#ifdef RELOQ_SAPI_TEST_HOST
    if(s->dictionaries){
        if(s->directory[0])wcscpy(path,s->directory);
        else if(!sapi_module_path(path,2048,L"dictionaries"))return E_FAIL;
    }
#else
    HRESULT resolved=sapi_dictionary_resolve(s,path,2048);
    /* Reuse already initialized dictionaries after a transient error. */
    if(FAILED(resolved))return b->dictionary_ready?S_OK:resolved;
#endif
    if(!b->speech_ready||wcscmp(path,b->speech_path)||b->speech_profile!=s->profile){
        struct reloq_nvda_speech *next=NULL;
        if(!sapi_speech_dictionary_load(path,b->dialect,s->profile,&next))return E_FAIL;
        reloq_nvda_speech_free(b->speech_dictionary);b->speech_dictionary=next;
        wcscpy(b->speech_path,path);b->speech_profile=s->profile;b->speech_ready=1;
    }
    if(path[0]){
        /* Retain initialized dictionaries without testing every file on
         * every announcement. Recheck the directory identity so deleting
         * and recreating it cannot strand the watch on the old directory. */
        WIN32_FILE_ATTRIBUTE_DATA dir={0};
        int exists=GetFileAttributesExW(path,GetFileExInfoStandard,&dir)!=0;
        int same=b->dictionary_ready&&!wcscmp(path,b->dictionary_path);
        if(b->dictionary_watch&&(!same||!exists||
           memcmp(&dir.ftCreationTime,&b->dictionary_directory_created,sizeof(FILETIME)))) {
            FindCloseChangeNotification(b->dictionary_watch);b->dictionary_watch=NULL;
        }
        int already_watching=b->dictionary_watch!=NULL;
        if(exists&&!b->dictionary_watch&&
           (dir.ftCreationTime.dwLowDateTime||dir.ftCreationTime.dwHighDateTime)) {
            HANDLE watch=FindFirstChangeNotificationW(path,FALSE,
                FILE_NOTIFY_CHANGE_FILE_NAME|FILE_NOTIFY_CHANGE_LAST_WRITE|FILE_NOTIFY_CHANGE_SIZE|FILE_NOTIFY_CHANGE_CREATION);
            if(watch!=INVALID_HANDLE_VALUE) {
                b->dictionary_watch=watch;b->dictionary_directory_created=dir.ftCreationTime;
            }
        }
        if(b->dictionary_watch) {
            DWORD changed=WaitForSingleObject(b->dictionary_watch,0);
            if(changed==WAIT_TIMEOUT&&same&&already_watching)return S_OK;
            if(changed!=WAIT_TIMEOUT&&(changed!=WAIT_OBJECT_0||!FindNextChangeNotification(b->dictionary_watch))) {
                FindCloseChangeNotification(b->dictionary_watch);b->dictionary_watch=NULL;
            }
        }
        const WCHAR *prefix=NULL;
        switch(b->dialect){
        case 0x10000:prefix=L"ENU";break;case 0x10001:prefix=L"ENG";break;
        case 0x20000:prefix=L"ESP";break;case 0x20001:prefix=L"ESM";break;
        case 0x30000:prefix=L"FRA";break;case 0x30001:prefix=L"FRC";break;
        case 0x40000:prefix=L"DEU";break;case 0x50000:prefix=L"ITA";break;
        case 0x60000:prefix=L"CHS";break;case 0x70000:prefix=L"PTB";break;
        case 0x80000:prefix=L"JPN";break;case 0x90000:prefix=L"FIN";break;
        case 0xa0000:prefix=L"KOR";break;case 0x120000:prefix=L"ELL";break;case 0x130000:prefix=L"ARA";break;
        case 0x140000:prefix=L"CAT";break;
        default:return E_INVALIDARG;}
        static const WCHAR *suffix[]={L"main.dic",L"Root.dic",L"abbr.dic"};
        for(unsigned i=0;i<6;++i){WCHAR file[2112];
            if(i>=3&&b->dialect!=0x60000&&b->dialect!=0xa0000&&b->dialect!=0x120000)break;
            swprintf(file,2112,L"%ls\\%ls%ls",path,i<3?prefix:L"ENU",suffix[i%3]);
            if(!GetFileAttributesExW(file,GetFileExInfoStandard,files+i)){
                DWORD error=GetLastError();
                if(error!=ERROR_FILE_NOT_FOUND&&error!=ERROR_PATH_NOT_FOUND)return HRESULT_FROM_WIN32(error);
                memset(files+i,0,sizeof files[i]);
            }
            files[i].ftLastAccessTime=(FILETIME){0,0};
        }
    }
    if(!path[0]&&b->dictionary_watch) {
        FindCloseChangeNotification(b->dictionary_watch);b->dictionary_watch=NULL;
    }
    if(b->dictionary_ready&&!wcscmp(path,b->dictionary_path)&&
       !memcmp(files,b->dictionary_files,sizeof files))return S_OK;
    char utf8[8192];const char *directory=NULL;
    if(path[0]){
        if(!WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,path,-1,utf8,sizeof utf8,NULL,NULL))return E_INVALIDARG;
        directory=utf8;
    }
    /* A new handle already has an empty native dictionary. */
    if((b->dictionary_ready||directory)&&!core.dictionary(b->handle,directory))return E_FAIL;
    wcscpy(b->dictionary_path,path);memcpy(b->dictionary_files,files,sizeof files);
    b->dictionary_ready=1;return S_OK;
}
static int set_hertz(ECIHand handle,int hz)
{
    if(core.set(handle,RELOQ_ECI_REAL_WORLD_UNITS,1)<0)return 0;
    int result=core.set_voice(handle,0,2,hz);
    int restored=core.set(handle,RELOQ_ECI_REAL_WORLD_UNITS,0);
    return result>=0&&restored>=0;
}
static HRESULT configure(struct sapi_backend *b,const struct job *j)
{
    const struct sapi_settings *s=&j->settings;
    static const int rates[]={8000,11025,22050,16000,32000,44100,48000};
    int rate=-1;for(int i=0;i<7;++i)if((DWORD)rates[i]==j->rate)rate=i;
    if(rate<0)return E_INVALIDARG;
    if(!b->handle){b->handle=core.new_ex(b->dialect);if(!b->handle)return E_OUTOFMEMORY;
        core.callback(b->handle,callback,b);if(!core.buffer(b->handle,512,b->pcm))return E_FAIL;}
    if(!core.clear(b->handle))return E_FAIL;
    int eq[3];sapi_equalizer_gains(s,eq);
    struct {int key,value;} parameters[]={
        {RELOQ_ECI_VOICE_MODE,1},{RELOQ_ECI_SYNTH_MODE,1},{RELOQ_ECI_SAMPLE_RATE,rate},
        {RELOQ_ECI_NATIVE_SPEED,job_speed(j,0)},
        {RELOQ_ECI_NATIVE_WPM,s->speed_override&&s->speed_wpm_enabled?(int)s->speed_wpm:0},
        {RELOQ_ECI_NATIVE_PITCH,(int)s->pitch},{RELOQ_ECI_NATIVE_VOLUME,100},
        {RELOQ_ECI_NATIVE_INFLECTION,(int)s->inflection},{RELOQ_ECI_HEAD_SIZE,(int)s->head},
        {RELOQ_ECI_ROUGHNESS,(int)s->roughness},{RELOQ_ECI_BREATHINESS,(int)s->breathiness},
        {RELOQ_ECI_GENDER,(int)s->gender},{RELOQ_ECI_PROCESS_TAGS,(int)s->tags},
        {RELOQ_ECI_PAUSE_MODE,(int)s->pauses},{RELOQ_ECI_DICTIONARY,!s->abbreviations},
        {RELOQ_ECI_PHRASE_PREDICTION,(int)s->prediction},
        {RELOQ_ECI_ORIGINAL_QUESTIONS,(int)s->original_questions},
        {RELOQ_ECI_PITCH_DECLINATION,(int)s->pitch_declination},
        {RELOQ_ECI_FRAGMENT_PITCH,1},
        {RELOQ_ECI_VOLUME_BOOST,(int)s->volume_boost},
        {RELOQ_ECI_MELLOW_MODE,(int)s->mellow_mode},
        {RELOQ_ECI_ORIGINAL_ACOUSTIC_CLOCK,(int)s->original_acoustic_clock},
        {RELOQ_ECI_WORD_SEGMENTATION,(int)s->word_segmentation},
        {RELOQ_ECI_PUNCTUATION,s->read_punctuation?1+(int)s->punctuation_level:0},
        {RELOQ_ECI_READ_EMOJI,(int)s->read_emoji},
        {RELOQ_ECI_REPEAT_COUNTS,(int)s->repeat_counts},
        {RELOQ_ECI_NUMBER_READING,(int)s->number_mode},{RELOQ_ECI_DIGIT_THRESHOLD,(int)s->digit_threshold},
        {RELOQ_ECI_CAMEL_CASE,(int)s->camel_case},
        {RELOQ_ECI_EQ_LOW,eq[0]},{RELOQ_ECI_EQ_MID,eq[1]},{RELOQ_ECI_EQ_HIGH,eq[2]}};
    for(size_t i=0;i<sizeof parameters/sizeof *parameters;++i)
        if(core.set(b->handle,parameters[i].key,parameters[i].value)==-1)return E_FAIL;
    if(s->read_punctuation&&s->punctuation_level==4){
        int at=0;
        for(int i=0;i<RELOQ_ECI_PUNCTUATION_LIMIT&&s->custom_punctuation[i];++i){
            unsigned cp=s->custom_punctuation[i];
            if(cp>=0xd800&&cp<=0xdbff){
                unsigned lo=s->custom_punctuation[i+1];
                if(lo<0xdc00||lo>0xdfff)continue;
                cp=0x10000+((cp-0xd800)<<10)+(lo-0xdc00);++i;
            }else if(cp<=32||(cp>=0xdc00&&cp<=0xdfff))continue;
            if(core.set(b->handle,RELOQ_ECI_PUNCTUATION_BASE+at++,(int)cp)<0)return E_FAIL;
        }
        if(at<RELOQ_ECI_PUNCTUATION_LIMIT&&core.set(b->handle,RELOQ_ECI_PUNCTUATION_BASE+at,0)<0)return E_FAIL;
    }
    if(s->pauses==3)for(int i=0;i<10;++i)
        if(core.set(b->handle,RELOQ_ECI_PAUSE_PERIOD+i,(int)s->pause_ms[i])==-1)return E_FAIL;
    for(int i=0;i<SAPI_EQ_FILTER_COUNT;++i){const struct sapi_eq_filter *f=s->eq_filters+i;
        int values[]={s->eq_enabled?(int)f->enabled:0,(int)f->frequency,(int)f->gain,(int)f->width};
        for(int j=0;j<RELOQ_ECI_EQ_FILTER_STRIDE;++j)
            if(core.set(b->handle,RELOQ_ECI_EQ_FILTER_BASE+i*RELOQ_ECI_EQ_FILTER_STRIDE+j,values[j])==-1)return E_FAIL;
    }
    if(s->pitch_hz_enabled&&!set_hertz(b->handle,(int)s->pitch_hz))return E_FAIL;
    return dictionary(b,s);
}
static int sentence_end(WCHAR c)
{return c==L'.'||c==L'!'||c==L'?'||c==0x3002||c==0xff01||c==0xff1f;}
static ULONG sentence_length(const SPVTEXTFRAG *fragment,size_t at,const size_t *source)
{
    uint64_t begin=(uint64_t)fragment->ulTextSrcOffset+(source?source[at]:at),end=begin;
    for(const SPVTEXTFRAG *f=fragment;f;f=f->pNext,at=0){
        if(f->State.eAction!=SPVA_Speak&&f->State.eAction!=SPVA_SpellOut&&f->State.eAction!=SPVA_Pronounce)continue;
        for(;at<f->ulTextLen;++at){end=(uint64_t)f->ulTextSrcOffset+(source&&f==fragment?source[at]:at)+1;
            if(sentence_end(f->pTextStart[at]))return end>begin&&end-begin<=ULONG_MAX?(ULONG)(end-begin):0;}
    }
    return end>begin&&end-begin<=ULONG_MAX?(ULONG)(end-begin):0;
}
struct speech_fragment {char *text;size_t length,*wide,*map;int matched;};
static void fragment_free(struct speech_fragment *f)
{free(f->text);free(f->wide);free(f->map);memset(f,0,sizeof *f);}
static int fragment_prepare(struct sapi_backend *b,const SPVTEXTFRAG *f,struct speech_fragment *out)
{
    memset(out,0,sizeof *out);
    if(!b->speech_dictionary||f->State.eAction==SPVA_SpellOut||!f->ulTextLen)return 1;
    size_t count=f->ulTextLen;if(count>INT_MAX||count>=SIZE_MAX/sizeof(size_t))return 0;
    int bytes=WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,f->pTextStart,(int)count,NULL,0,NULL,NULL);
    if(bytes<=0)return 0;char *utf8=malloc((size_t)bytes+1);size_t *wide=malloc((count+1)*sizeof *wide);
    if(!utf8||!wide){free(utf8);free(wide);return 0;}
    if(WideCharToMultiByte(CP_UTF8,WC_ERR_INVALID_CHARS,f->pTextStart,(int)count,utf8,bytes,NULL,NULL)!=bytes){free(utf8);free(wide);return 0;}
    size_t at=0,offset=0;wide[0]=0;
    while(at<count){uint32_t c=(uint32_t)f->pTextStart[at++];
        if(c>=0xd800&&c<=0xdbff&&at<count){wide[at]=offset;
            c=0x10000+((c-0xd800)<<10)+((uint32_t)f->pTextStart[at++]-0xdc00);}
        offset+=c<0x80?1:c<0x800?2:c<0x10000?3:4;wide[at]=offset;
    }
    if(offset!=(size_t)bytes||!reloq_nvda_speech_apply(b->speech_dictionary,utf8,(size_t)bytes,
            &out->text,&out->length,&out->map,&out->matched)){
        free(utf8);free(wide);fragment_free(out);return 0;}
    free(utf8);out->wide=wide;return 1;
}
static int fragment_add(struct sapi_backend *b,const SPVTEXTFRAG *f,const struct speech_fragment *t,size_t start,size_t end)
{
    if(start==end)return 1;
    if(!t->text)return add_wide(b,f->pTextStart+start,end-start,f->State.eAction==SPVA_SpellOut);
    size_t first=t->map[t->wide[start]],last=t->map[t->wide[end]];
    return last>=first&&last<=t->length&&(! (last-first)||core.add(b->handle,t->text+first,last-first,t->matched?2:0));
}
/* Preserve SAPI's original source offsets while applying substitutions to a
 * whole ordinary fragment before sending its word-boundary chunks to ECI. */
static int fragment_speak_mapped(struct sapi_backend *b,const SPVTEXTFRAG *f,int *sentence,
                                 int *has_text,const size_t *source)
{
    struct speech_fragment t;if(!fragment_prepare(b,f,&t))return 0;int status=1;
    if(!(b->job.interest&(((ULONGLONG)1<<SPEI_WORD_BOUNDARY)|((ULONGLONG)1<<SPEI_SENTENCE_BOUNDARY)))){
        status=fragment_add(b,f,&t,0,f->ulTextLen);
        *has_text|=t.text?t.length!=0:f->ulTextLen!=0;fragment_free(&t);return status;
    }
    size_t at=0,next_poll=0;
    while(at<f->ulTextLen){size_t start=at;
        if(at>=next_poll){if(!output_actions(b->output)){status=-1;break;}next_poll=at+256;}
        WCHAR c=f->pTextStart[at];
        if(iswspace(c)||iswpunct(c)){++at;
            if(sentence_end(c))*sentence=1;
            if(!fragment_add(b,f,&t,start,at)){status=0;break;}
        }else{
            do{++at;if((at&1023)==0&&!output_actions(b->output)){status=-1;break;}
                if(c>=0xd800&&c<=0xdbff&&at<f->ulTextLen)++at;
                if(at>=f->ulTextLen)break;c=f->pTextStart[at];
            }while(!iswspace(c)&&!iswpunct(c));
            if(status<0)break;
            size_t begin=source?source[start]:start,end=source?source[at-1]+1:at;
            if(begin>UINT32_MAX-f->ulTextSrcOffset||end-begin>UINT32_MAX){status=0;break;}
            if(*sentence){if(!event_mark(b,SPEI_SENTENCE_BOUNDARY,f->ulTextSrcOffset+(ULONG)begin,sentence_length(f,start,source),NULL)){status=0;break;}*sentence=0;}
            if(!event_mark(b,SPEI_WORD_BOUNDARY,f->ulTextSrcOffset+(ULONG)begin,(ULONG)(end-begin),NULL)||
               !fragment_add(b,f,&t,start,at)){status=0;break;}
        }
        *has_text|=t.text?t.length!=0:1;
    }
    fragment_free(&t);return status;
}
/* Filter before applying imported dictionaries. The dictionary map indexes
 * the clean text, while SAPI events must index the caller's original text. */
static int fragment_speak(struct sapi_backend *b,const SPVTEXTFRAG *f,int *sentence,int *has_text)
{
    size_t n=f->ulTextLen;
    if(!b->job.settings.ignore_ssml||f->State.eAction!=SPVA_Speak||!n||
       !wmemchr(f->pTextStart,L'<',n))
        return fragment_speak_mapped(b,f,sentence,has_text,NULL);
    if(n>SIZE_MAX/sizeof(WCHAR)||n>SIZE_MAX/sizeof(size_t))return 0;
    WCHAR *copy=malloc(n*sizeof *copy);
    size_t *source=malloc(n*sizeof *source);
    if(!copy||!source){free(copy);free(source);return 0;}
    memcpy(copy,f->pTextStart,n*sizeof *copy);
    size_t kept=reloq_filter_ssml(copy,n,source);
    SPVTEXTFRAG clean=*f;
    clean.pTextStart=copy;
    clean.ulTextLen=(ULONG)kept;
    int status=!kept||fragment_speak_mapped(b,&clean,sentence,has_text,kept<n?source:NULL);
    free(copy);free(source);
    return status;
}
struct joined_fragment {SPVTEXTFRAG fragment;WCHAR *owned;};
static int compatible_fragments(const SPVTEXTFRAG *a,const SPVTEXTFRAG *b)
{
    return a&&b&&a->State.eAction==SPVA_Speak&&b->State.eAction==SPVA_Speak&&
        a->pTextStart&&b->pTextStart&&a->ulTextSrcOffset<=UINT32_MAX-a->ulTextLen&&
        a->ulTextSrcOffset+a->ulTextLen==b->ulTextSrcOffset&&
        a->State.LangID==b->State.LangID&&a->State.RateAdj==b->State.RateAdj&&
        a->State.EmphAdj==b->State.EmphAdj&&a->State.Volume==b->State.Volume&&
        a->State.PitchAdj.MiddleAdj==b->State.PitchAdj.MiddleAdj&&
        a->State.PitchAdj.RangeAdj==b->State.PitchAdj.RangeAdj;
}
static void joined_free(struct joined_fragment *nodes,size_t count)
{if(nodes){for(size_t i=0;i<count;++i)free(nodes[i].owned);free(nodes);}}
static int join_fragments(struct sapi_backend *b,const SPVTEXTFRAG *first,struct joined_fragment **result,size_t *result_count)
{
    struct joined_fragment *nodes=NULL;size_t count=0,capacity=0,polled=0;
    while(first){
        if((polled++&127)==0&&!output_actions(b->output)){joined_free(nodes,count);return -1;}
        const SPVTEXTFRAG *last=first;size_t length=first->ulTextLen;
        while(compatible_fragments(last,last->pNext)){
            if((polled++&127)==0&&!output_actions(b->output)){joined_free(nodes,count);return -1;}
            const SPVTEXTFRAG *next=last->pNext;
            if(length>UINT32_MAX||next->ulTextLen>UINT32_MAX-length||
               length>SIZE_MAX/sizeof(WCHAR)-1||next->ulTextLen>SIZE_MAX/sizeof(WCHAR)-1-length)break;
            length+=next->ulTextLen;last=next;
        }
        if(count==capacity){if(capacity>SIZE_MAX/2){joined_free(nodes,count);return 0;}
            size_t n=capacity?capacity*2:16;
            if(n>SIZE_MAX/sizeof *nodes){joined_free(nodes,count);return 0;}
            void *p=realloc(nodes,n*sizeof *nodes);if(!p){joined_free(nodes,count);return 0;}nodes=p;capacity=n;}
        nodes[count]=(struct joined_fragment){.fragment=*first};
        if(last!=first){WCHAR *text=malloc((length+1)*sizeof *text);if(!text){joined_free(nodes,count);return 0;}
            size_t at=0;for(const SPVTEXTFRAG *part=first;;part=part->pNext){
                if((polled++&127)==0&&!output_actions(b->output)){free(text);joined_free(nodes,count);return -1;}
                memcpy(text+at,part->pTextStart,part->ulTextLen*sizeof *text);at+=part->ulTextLen;if(part==last)break;}
            text[length]=0;nodes[count].owned=text;nodes[count].fragment.pTextStart=text;nodes[count].fragment.ulTextLen=(ULONG)length;
        }
        ++count;first=last->pNext;
    }
    for(size_t i=0;i<count;++i)nodes[i].fragment.pNext=i+1<count?&nodes[i+1].fragment:NULL;
    *result=nodes;*result_count=count;return 1;
}
/* A screen reader can send one word per fragment with only a tracking
 * bookmark between words. Other clients split a single token for styling
 * or index every character. A source offset jump alone can also be XML. */
static int word_edge(WCHAR c)
{
    /* Limit inference to scripts in the voice catalogue that use spaces.
     * Do not depend on the caller's C locale for accented letters. */
    if(c<128)return iswalnum(c);
    if(c>=0x2000)return 0;
#ifdef RELOQ_SAPI_TEST_HOST
    return iswalnum(c);
#else
    WORD type=0;
    return GetStringTypeW(CT_CTYPE1,&c,1,&type)&&(type&C1_ALPHA);
#endif
}
static int missing_word_space(const SPVTEXTFRAG *left,const SPVTEXTFRAG *right,int bookmark)
{
    if(!left||right->State.eAction!=SPVA_Speak||!right->ulTextLen)return 0;
    uint64_t end=(uint64_t)left->ulTextSrcOffset+left->ulTextLen;
    if(right->ulTextSrcOffset!=end+1){
        if(!bookmark||right->ulTextSrcOffset==end)return 0;
        if(left->ulTextLen==1&&right->ulTextLen==1)return 0;
    }
    WCHAR a=left->pTextStart[left->ulTextLen-1],z=right->pTextStart[0];
    return word_edge(a)&&word_edge(z)&&!(iswdigit(a)&&iswdigit(z));
}
static HRESULT synthesize_prepared(struct sapi_backend *b)
{
    int sentence=1,has_text=0,last_pitch=(int)b->job.settings.pitch;
    const SPVTEXTFRAG *previous=NULL;
    int bookmark=0;
    int last_hz=b->job.settings.pitch_hz_enabled?(int)b->job.settings.pitch_hz:0;
    int last_rate=job_speed(&b->job,0),last_range=0,last_emphasis=0;
    size_t delivered_events=0;b->fragment_volume=100;
    b->event_count=0;
    for(const SPVTEXTFRAG *f=b->job.fragments;f;f=f->pNext){
        if(!output_actions(b->output))return S_OK;
        if(f->State.eAction==SPVA_Bookmark){
            if(!f->pTextStart||!event_mark(b,SPEI_TTS_BOOKMARK,0,f->ulTextLen,f->pTextStart))return E_FAIL;
            bookmark=1;
            continue;
        }
        if(f->State.eAction==SPVA_Silence){
            previous=NULL;bookmark=0;
            /* Silence is represented by a packet, outside the pronunciation
             * frontend. Flush only where the host explicitly requested it. */
            if(has_text){if(!core.synthesize(b->handle)||!core.clear(b->handle))return E_FAIL;has_text=0;delivered_events=b->event_count;}
            uint64_t samples=(uint64_t)b->job.rate*f->State.SilenceMSecs/1000;
            struct packet p={.type=1,.volume=100};
            while(samples){size_t n=samples>512?512:(size_t)samples;p.bytes=(ULONG)n*2;
                if(!put(b,&p))return S_OK;samples-=n;}
            continue;
        }
        if(f->State.eAction==SPVA_ParseUnknownTag||f->State.eAction==SPVA_Section)continue;
        if(f->State.eAction!=SPVA_Speak&&f->State.eAction!=SPVA_SpellOut&&f->State.eAction!=SPVA_Pronounce)return E_NOTIMPL;
        if(f->State.eAction==SPVA_Pronounce&&f->State.pPhoneIds)return E_NOTIMPL;
        if(!f->pTextStart&&f->ulTextLen)return E_INVALIDARG;
        int speed=job_speed(&b->job,f->State.RateAdj);
        ULONG fragment_volume=b->job.settings.volume_override?100:
            f->State.Volume>100?100:f->State.Volume;
        if(speed!=last_rate||f->State.PitchAdj.RangeAdj!=last_range||f->State.EmphAdj!=last_emphasis||
           fragment_volume!=b->fragment_volume){
            if(has_text){if(!core.synthesize(b->handle)||!core.clear(b->handle))return E_FAIL;
                has_text=0;delivered_events=b->event_count;}
            int inflection=(int)lround(b->job.settings.inflection*pow(2.0,f->State.PitchAdj.RangeAdj/10.0))+f->State.EmphAdj*3;
            if(inflection<0)inflection=0;if(inflection>100)inflection=100;
            if(core.set(b->handle,RELOQ_ECI_NATIVE_SPEED,speed)==-1||
               core.set(b->handle,RELOQ_ECI_NATIVE_INFLECTION,inflection)==-1)return E_FAIL;
            last_rate=speed;last_range=f->State.PitchAdj.RangeAdj;last_emphasis=f->State.EmphAdj;
            b->fragment_volume=fragment_volume;
            if(last_hz? !set_hertz(b->handle,last_hz):
               core.set(b->handle,RELOQ_ECI_NATIVE_PITCH,last_pitch)==-1)return E_FAIL;
        }
        /* Add only to the engine stream. Word and sentence events must
         * continue to refer to offsets in the original SAPI input. */
        if(has_text&&missing_word_space(previous,f,bookmark)&&!core.add(b->handle," ",1,0))return E_FAIL;
        if(f->ulTextLen){
            previous=f->State.eAction==SPVA_Speak?f:NULL;
            bookmark=0;
        }
        /* SAPI already parsed XML. Set the actual baseline before the first
         * text in each utterance. An inline pitch mark at offset zero would
         * still plan intonation around the previous baseline. */
        if(b->job.settings.pitch_hz_enabled) {
            int pitch=sapi_hertz_pitch((int)b->job.settings.pitch_hz,
                b->job.settings.pitch_override?0:f->State.PitchAdj.MiddleAdj);
            if(pitch!=last_hz){if(!set_hertz(b->handle,pitch))return E_FAIL;last_hz=pitch;}
        } else {
            int pitch=sapi_native_pitch((int)b->job.settings.pitch,
                b->job.settings.pitch_override?0:f->State.PitchAdj.MiddleAdj);
            if(pitch!=last_pitch){
                if(has_text){
                    if(!core.pitch(b->handle,pitch))return E_FAIL;
                }else if(core.set(b->handle,RELOQ_ECI_NATIVE_PITCH,pitch)==-1)return E_FAIL;
                last_pitch=pitch;
            }
        }
        int spoken=fragment_speak(b,f,&sentence,&has_text);
        if(spoken<0)return S_OK;if(!spoken)return E_FAIL;
    }
    if(InterlockedCompareExchange(&b->cancel,0,0))return S_OK;
    if(has_text&&!core.synthesize(b->handle))return InterlockedCompareExchange(&b->cancel,0,0)?S_OK:E_FAIL;
    /* Bookmark-only streams still need their zero-position index callbacks. */
    if(!has_text&&b->event_count>delivered_events){for(size_t i=delivered_events;i<b->event_count;++i){
        struct packet p={.type=2,.event=b->events[i]};if(!put(b,&p))return S_OK;}}
    return S_OK;
}
/* During an explicit listening test, make SAPI's incoming MiddleAdj
 * values audible before rendering each corresponding run. Each run gets
 * a fresh baseline and a separate ECI synthesis, without a pitch mark
 * that could be moved by text normalisation or coarticulation. */
static int probe_speech(const SPVTEXTFRAG *f)
{
    if(!f->pTextStart||!f->ulTextLen||
       (f->State.eAction!=SPVA_Speak&&f->State.eAction!=SPVA_SpellOut&&
        f->State.eAction!=SPVA_Pronounce))return 0;
    for(ULONG i=0;i<f->ulTextLen;++i)if(!iswspace(f->pTextStart[i]))return 1;
    return 0;
}
static HRESULT probe_label(struct sapi_backend *b,LONG adjustment)
{
    WCHAR label[64];
    const WCHAR *prefix=b->dialect==0x40000?L"Tonh\u00f6he ":b->dialect==0x10000?L"Pitch ":L"";
    unsigned magnitude=(unsigned)(adjustment<0?-(int64_t)adjustment:adjustment);
    int n=swprintf(label,64,L"%ls%ls%u",prefix,adjustment<0?L"minus ":L"",magnitude);
    b->fragment_volume=100;b->event_count=0;
    if(n<=0||n>=64||!add_wide(b,label,(size_t)n,0)||!core.synthesize(b->handle)||
       !core.clear(b->handle))return E_FAIL;
    return S_OK;
}
static HRESULT probe_groups(struct sapi_backend *b,struct joined_fragment *nodes,size_t count)
{
    for(size_t start=0;start<count;){
        size_t first=start;
        while(first<count&&!probe_speech(&nodes[first].fragment)){
            if((first&127)==0&&!output_actions(b->output))return S_OK;
            ++first;
        }
        b->job.fragments=&nodes[start].fragment;
        if(start){
            HRESULT hr=configure(b,&b->job);if(FAILED(hr))return hr;
        }
        if(first==count)return synthesize_prepared(b);
        LONG requested=nodes[first].fragment.State.PitchAdj.MiddleAdj;
        size_t end=first+1;
        for(size_t j=end;j<count;++j){
            if((j&127)==0&&!output_actions(b->output))return S_OK;
            const SPVTEXTFRAG *f=&nodes[j].fragment;
            if(probe_speech(f)){
                if(f->State.PitchAdj.MiddleAdj!=requested)break;
                end=j+1;
            }else if(f->State.eAction==SPVA_Silence)end=j+1;
            if(j+1==count)end=count;
        }
        /* Only split our private list. A bookmark immediately before the
         * next group stays attached to its text, after the next label. */
        /* Empty XML runs and spaces can have their own adjustment.
         * They have no voice and must not set the group's baseline. */
        for(size_t j=start;j<end;++j){
            SPVTEXTFRAG *f=&nodes[j].fragment;
            if(f->State.eAction==SPVA_Speak||f->State.eAction==SPVA_SpellOut||
               f->State.eAction==SPVA_Pronounce)f->State.PitchAdj.MiddleAdj=requested;
        }
        nodes[end-1].fragment.pNext=NULL;
        HRESULT hr=probe_label(b,requested);
        if(FAILED(hr)||!output_actions(b->output))return hr;
        hr=synthesize_prepared(b);
        if(FAILED(hr)||!output_actions(b->output))return hr;
        start=end;
    }
    return S_OK;
}
static HRESULT synthesize(struct sapi_backend *b)
{
    HRESULT hr=configure(b,&b->job);if(FAILED(hr))return hr;
    struct joined_fragment *joined=NULL;size_t count=0;
    const SPVTEXTFRAG *original=b->job.fragments;
    int probe=original&&pitch_probe_enabled();
    if((probe||b->speech_dictionary||b->job.settings.ignore_ssml)&&original){
        int result=join_fragments(b,original,&joined,&count);
        if(result<0)return S_OK;if(!result)return E_OUTOFMEMORY;
        b->job.fragments=&joined[0].fragment;
    }
    hr=probe?probe_groups(b,joined,count):synthesize_prepared(b);
    b->job.fragments=original;joined_free(joined,count);return hr;
}
/* ECI contexts and their provider data belong to their creating thread.
 * Reuse a few per caller without sharing them between threads or retaining
 * speech. The slot destructor runs on that same thread at thread exit. */
enum {CONTEXT_CACHE_SIZE=4};
struct context_cache {struct sapi_backend *slot[CONTEXT_CACHE_SIZE];};
static void context_destroy(struct sapi_backend *b)
{
    if(!b)return;
    if(b->handle)core.destroy(b->handle);
    if(b->dictionary_watch)FindCloseChangeNotification(b->dictionary_watch);
    reloq_nvda_speech_free(b->speech_dictionary);
    free(b->events);
    while(b->bookmarks){struct bookmark *next=b->bookmarks->next;free(b->bookmarks);b->bookmarks=next;}
    free(b);
}
static void cache_destroy(void *value)
{
    struct context_cache *cache=value;if(!cache)return;
    for(unsigned i=0;i<CONTEXT_CACHE_SIZE;++i)context_destroy(cache->slot[i]);
    free(cache);
}
#ifdef RELOQ_SAPI_TEST_HOST
static pthread_once_t cache_once=PTHREAD_ONCE_INIT;
static pthread_key_t cache_key;
static int cache_key_ready;
static void cache_open(void){cache_key_ready=pthread_key_create(&cache_key,cache_destroy)==0;}
static struct context_cache *thread_cache(void)
{
    pthread_once(&cache_once,cache_open);if(!cache_key_ready)return NULL;
    struct context_cache *cache=pthread_getspecific(cache_key);
    if(!cache){cache=calloc(1,sizeof *cache);if(cache&&pthread_setspecific(cache_key,cache)){free(cache);cache=NULL;}}
    return cache;
}
#else
static INIT_ONCE cache_once=INIT_ONCE_STATIC_INIT;
static DWORD cache_key=FLS_OUT_OF_INDEXES;
typedef BOOLEAN (WINAPI *shutdown_query)(void);
static shutdown_query query_shutdown;
static void WINAPI cache_gone(void *value)
{
    /* ExitProcess has already stopped the provider's other threads. Joining
     * them from an FLS callback would hang the host; the OS reclaims their
     * resources. Ordinary thread exits still free their own contexts. */
    if(query_shutdown&&!query_shutdown())cache_destroy(value);
}
static BOOL CALLBACK cache_open(PINIT_ONCE once,PVOID unused,PVOID *context)
{
    (void)once;(void)unused;(void)context;
    HMODULE ntdll=GetModuleHandleW(L"ntdll.dll");
    FARPROC p=ntdll?GetProcAddress(ntdll,"RtlDllShutdownInProgress"):NULL;
    if(!p)return FALSE;
    memcpy(&query_shutdown,&p,sizeof p);
    cache_key=FlsAlloc(cache_gone);return cache_key!=FLS_OUT_OF_INDEXES;
}
static struct context_cache *thread_cache(void)
{
    if(!InitOnceExecuteOnce(&cache_once,cache_open,NULL,NULL))return NULL;
    struct context_cache *cache=FlsGetValue(cache_key);
    if(!cache){cache=calloc(1,sizeof *cache);if(cache&&!FlsSetValue(cache_key,cache)){free(cache);cache=NULL;}}
    return cache;
}
#endif
static struct sapi_backend *context_acquire(int dialect)
{
    struct context_cache *cache=thread_cache();int slot=-1;
    if(cache){
        for(unsigned i=0;i<CONTEXT_CACHE_SIZE;++i){struct sapi_backend *b=cache->slot[i];
            if(b&&!b->busy&&b->dialect==dialect){b->busy=1;return b;}}
        for(unsigned i=0;i<CONTEXT_CACHE_SIZE;++i)if(!cache->slot[i]){slot=(int)i;break;}
        if(slot<0)for(unsigned i=0;i<CONTEXT_CACHE_SIZE;++i)if(!cache->slot[i]->busy){
            slot=(int)i;context_destroy(cache->slot[i]);cache->slot[i]=NULL;break;}
    }
    struct sapi_backend *b=calloc(1,sizeof *b);if(!b)return NULL;
    b->dialect=dialect;b->busy=1;b->cached=slot>=0;
    if(slot>=0)cache->slot[slot]=b;return b;
}
static void context_release(struct sapi_backend *b)
{b->busy=0;if(!b->cached)context_destroy(b);}
static struct sapi_backend *backend_new(int dialect,const struct sapi_settings *initial)
{
    if(!InitOnceExecuteOnce(&core_once,load_core,NULL,NULL))return NULL;
    if(initial&&initial->rate>=7)return NULL;
    struct sapi_backend *public=calloc(1,sizeof *public);if(!public)return NULL;public->dialect=dialect;
    if(initial){
        static const DWORD rates[]={8000,11025,22050,16000,32000,44100,48000};
        struct sapi_backend *b=context_acquire(dialect);
        if(b){struct job job={.settings=*initial,.rate=rates[initial->rate]};b->warming=1;
            InterlockedExchange(&b->cancel,0);
            if(SUCCEEDED(configure(b,&job))&&core.add(b->handle,"a",1,0))core.synthesize(b->handle);
            if(b->handle)core.clear(b->handle);b->warming=0;context_release(b);}
    }
    return public;
}
struct sapi_backend *sapi_backend_new(int dialect){return backend_new(dialect,NULL);}
struct sapi_backend *sapi_backend_new_prepared(int dialect,const struct sapi_settings *settings)
{return settings?backend_new(dialect,settings):NULL;}
void sapi_backend_delete(struct sapi_backend *b){free(b);}
HRESULT sapi_backend_speak(struct sapi_backend *b,const struct sapi_settings *settings,DWORD flags,
    const WAVEFORMATEX *format,const SPVTEXTFRAG *fragments,ISpTTSEngineSite *site)
{
    if(InterlockedCompareExchange(&b->busy,1,0))return HRESULT_FROM_WIN32(ERROR_BUSY);
    struct sapi_backend *context=context_acquire(b->dialect);
    if(!context){InterlockedExchange(&b->busy,0);return E_OUTOFMEMORY;}
    LONG speed=0;USHORT volume=100;site->lpVtbl->GetRate(site,&speed);site->lpVtbl->GetVolume(site,&volume);
    if(speed< -10)speed=-10;if(speed>10)speed=10;if(volume>100)volume=100;
    ULONGLONG interest=0;site->lpVtbl->GetEventInterest(site,&interest);
    context->job=(struct job){.settings=*settings,.fragments=fragments,.flags=flags,.rate=format->nSamplesPerSec,.speed=speed,.volume=volume,.interest=interest};
    struct output output={.backend=context,.site=site,
        .volume=settings->volume_override?(USHORT)settings->volume_value:volume,
        .fragment_volume=100,.rate=format->nSamplesPerSec,.result=S_OK};
    context->output=&output;InterlockedExchange(&context->cancel,0);
    HRESULT result=output_actions(&output)?synthesize(context):S_OK;
    if(SUCCEEDED(result)&&!InterlockedCompareExchange(&context->cancel,0,0))output_flush(&output);
    if(FAILED(output.result))result=output.result;
    else if(InterlockedCompareExchange(&context->cancel,0,0))result=S_OK;
    if(context->handle)core.clear(context->handle);
    free(context->events);context->events=NULL;context->event_count=context->event_capacity=0;
    while(context->bookmarks){struct bookmark *next=context->bookmarks->next;free(context->bookmarks);context->bookmarks=next;}
    context->output=NULL;context_release(context);
    InterlockedExchange(&b->busy,0);return result;
}
