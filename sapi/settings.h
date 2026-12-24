#ifndef RELOQ_SAPI_SETTINGS_H
#define RELOQ_SAPI_SETTINGS_H
#ifdef RELOQ_SAPI_TEST_HOST
#include "test_host.h"
#else
#include "sapi_ddk.h"
#endif
#include <stddef.h>
#include "../include/reloq_eci.h"
struct sapi_language {int dialect;WORD lcid;const WCHAR *name,*locale,*sample;};
#define SAPI_EQ_FILTER_COUNT 5
struct sapi_eq_filter {DWORD enabled,frequency,gain,width;};
struct sapi_settings {
    DWORD schema,profile,pitch,inflection,head,roughness,breathiness,gender;
    DWORD rate,pauses,tags,abbreviations,prediction,dictionaries,boost;
    WCHAR directory[1024];
    DWORD original_questions,mellow_mode,pitch_hz,pitch_hz_enabled;
    DWORD speed_override,speed_value,pitch_override,volume_override,volume_value;
    DWORD speed_wpm_enabled,speed_wpm;
    /* Encoded gains use 12 as 0 dB; custom values survive preset changes. */
    DWORD eq_enabled,eq_preset,eq_low,eq_mid,eq_high;
    struct sapi_eq_filter eq_filters[SAPI_EQ_FILTER_COUNT];
    DWORD original_acoustic_clock;
    DWORD word_segmentation,camel_case;
    DWORD reduced_pitch_declination; /* 2.2.1 compatibility */
    DWORD pitch_declination; /* shared by all language voices */
    DWORD ignore_ssml;
    DWORD repeat_counts; /* bit 0 for symbols, bit 1 for emoji */
    DWORD number_mode,digit_threshold;
    DWORD read_emoji,pause_ms[10];
    DWORD pause_format;
    DWORD volume_boost;
    DWORD read_punctuation, punctuation_level;
    WCHAR custom_punctuation[RELOQ_ECI_PUNCTUATION_LIMIT+1];
};
#ifndef RELOQ_SAPI_TEST_HOST
_Static_assert(offsetof(struct sapi_settings,number_mode)==2280,"Preserve the 2.6.1 settings prefix");
_Static_assert(offsetof(struct sapi_settings,read_emoji)==2288,"Preserve the 2.6.2 settings prefix");
_Static_assert(offsetof(struct sapi_settings,pause_format)==2332,"Preserve the dev1 pause settings");
_Static_assert(offsetof(struct sapi_settings,volume_boost)==2336,"Preserve the 2.7.0 settings prefix");
_Static_assert(offsetof(struct sapi_settings,read_punctuation)==2340,"Preserve the dev2 settings prefix");
_Static_assert(sizeof(struct sapi_settings)==2608,"SAPI settings must be compatible across x86/x64");
#endif
static inline void sapi_equalizer_gains(const struct sapi_settings *s,int result[3])
{
    static const int presets[4][3]={{12,12,12},{16,12,11},{11,12,16},{12,11,8}};
    if(!s->eq_enabled){result[0]=result[1]=result[2]=12;return;}
    if(s->eq_preset<4){for(int i=0;i<3;++i)result[i]=presets[s->eq_preset][i];return;}
    result[0]=(int)s->eq_low;result[1]=(int)s->eq_mid;result[2]=(int)s->eq_high;
}
extern HMODULE sapi_module;
extern volatile LONG sapi_objects,sapi_locks;
const struct sapi_language *sapi_language_at(size_t);
size_t sapi_language_count(void);
int sapi_language_index(int);
void sapi_settings_default(struct sapi_settings *);
void sapi_settings_profile(struct sapi_settings *,unsigned);
HRESULT sapi_settings_read(int,struct sapi_settings *);
HRESULT sapi_settings_write(int,const struct sapi_settings *);
HRESULT sapi_settings_shared(BOOL *);
HRESULT sapi_settings_set_shared(int,BOOL);
HRESULT sapi_settings_dialog(HWND,int);
int sapi_module_path(WCHAR *,size_t,const WCHAR *);
#define SAPI_DICTIONARY_FILES_MAX 64
enum {SAPI_DICT_AUTO=0,SAPI_DICT_ECI=1,SAPI_DICT_NVDA=2};
struct sapi_dictionary_file {int dialect;DWORD volume;WCHAR path[1024];DWORD format,voice;};
#ifndef RELOQ_SAPI_TEST_HOST
HRESULT sapi_dictionary_files_load(struct sapi_dictionary_file *,size_t,size_t *);
HRESULT sapi_dictionary_files_save(const struct sapi_dictionary_file *,size_t);
HRESULT sapi_dictionary_resolve(const struct sapi_settings *,WCHAR *,size_t);
HRESULT sapi_dictionary_prepare(const struct sapi_settings *,const struct sapi_dictionary_file *,size_t,WCHAR *,size_t);
HRESULT sapi_dictionary_files_dialog(HWND,int,const struct sapi_settings *);
DWORD sapi_dictionary_source(void);
HRESULT sapi_dictionary_choose(DWORD);
HRESULT sapi_dictionary_download(void);
struct sapi_dictionary_update {size_t added,total,added_files,total_files;int known,compared;};
HRESULT sapi_dictionary_download_report(struct sapi_dictionary_update *);
HRESULT sapi_dictionary_download_source(DWORD,struct sapi_dictionary_update *);
int sapi_alternative_dictionary_available(void);
int sapi_default_dictionary_path(WCHAR *,size_t);
#endif
HRESULT sapi_register(BOOL,BOOL);
const WCHAR *sapi_profile_name(unsigned);
int sapi_sample_rate(unsigned);
struct sapi_backend;
struct sapi_backend *sapi_backend_new(int);
struct sapi_backend *sapi_backend_new_prepared(int,const struct sapi_settings *);
void sapi_backend_delete(struct sapi_backend *);
HRESULT sapi_backend_speak(struct sapi_backend *,const struct sapi_settings *,DWORD,const WAVEFORMATEX *,const SPVTEXTFRAG *,ISpTTSEngineSite *);
#endif
