/* Merge user files with the selected source into per-user immutable snapshots.
 * Source files are never changed. A snapshot is only published after every
 * volume was read successfully and the source metadata is still unchanged. */
#include "settings.h"
#include "dictionary_merge.h"
#include "dictionary_hint.h"
#include "../common/nvda_speech.h"
#ifdef RELOQ_SAPI_SNAPSHOT_TEST
#include "test_snapshot_host.h"
#else
#include <wincrypt.h>
#endif
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <wchar.h>

#define LIMIT (8u*1024u*1024u)
struct volume {int dialect;const WCHAR *prefix;};
static const struct volume volumes[]={
    {0x10000,L"ENU"},{0x10001,L"ENG"},{0x20000,L"ESP"},{0x20001,L"ESM"},
    {0x30000,L"FRA"},{0x30001,L"FRC"},{0x40000,L"DEU"},{0x50000,L"ITA"},
    {0x60000,L"CHS"},{0x70000,L"PTB"},{0x80000,L"JPN"},{0x90000,L"FIN"},
    {0xa0000,L"KOR"},{0x120000,L"ELL"},{0x130000,L"ARA"},{0x140000,L"CAT"}};
static const WCHAR *const suffixes[]={L"main.dic",L"Root.dic",L"abbr.dic"};
/* Both Chinese dialects use the same native CHS dictionary filenames, as in
 * the NVDA manager. Files selected for either dialect therefore contribute
 * to the same ordered volume. */
static int same_volume_language(int left,int right)
{return left==right||(left>>16==6&&right>>16==6);}
/* Short-lived metadata cache keeps ordinary SAPI announcements responsive;
 * changes are rechecked shortly and the previous complete snapshot remains
 * usable while a personal file is temporarily inaccessible. */
static SRWLOCK cache_lock=SRWLOCK_INIT;
static struct {
    int valid;DWORD enabled,source;ULONGLONG checked;
    WCHAR directory[1024],path[2048];size_t count;
    struct sapi_dictionary_file files[SAPI_DICTIONARY_FILES_MAX];
} cache;
static int mkdirs(WCHAR *path)
{
    for(WCHAR *p=path+3;*p;++p)if(*p==L'\\'){
        *p=0;BOOL ok=CreateDirectoryW(path,NULL);DWORD e=GetLastError();*p=L'\\';
        if(!ok&&e!=ERROR_ALREADY_EXISTS)return 0;}
    return CreateDirectoryW(path,NULL)||GetLastError()==ERROR_ALREADY_EXISTS;
}
static int snapshot_root(WCHAR *path,size_t capacity)
{
    DWORD n=GetEnvironmentVariableW(L"LOCALAPPDATA",path,(DWORD)capacity);
    const WCHAR suffix[]=L"\\ReLoq C\\SAPI5\\Dictionaries\\Snapshots";
    if(!n||n>=capacity||n+wcslen(suffix)>=capacity)return 0;
    wcscat(path,suffix);return mkdirs(path);
}
static int volume_path(WCHAR *out,size_t capacity,const WCHAR *directory,size_t language,unsigned volume)
{return swprintf(out,capacity,L"%ls\\%ls%ls",directory,volumes[language].prefix,suffixes[volume])>=0;}
static int attributes(HCRYPTHASH hash,const WCHAR *path,int required)
{
    WIN32_FILE_ATTRIBUTE_DATA a={0};BOOL exists=GetFileAttributesExW(path,GetFileExInfoStandard,&a);
    if(!exists){DWORD error=GetLastError();
        if(required||!(error==ERROR_FILE_NOT_FOUND||error==ERROR_PATH_NOT_FOUND))return 0;}
    if(exists&&(a.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY))return 0;
    return CryptHashData(hash,(const BYTE *)path,(DWORD)((wcslen(path)+1)*sizeof(WCHAR)),0)&&
           CryptHashData(hash,(const BYTE *)&exists,sizeof exists,0)&&
           (!exists||(CryptHashData(hash,(const BYTE *)&a.ftLastWriteTime,sizeof a.ftLastWriteTime,0)&&
                      CryptHashData(hash,(const BYTE *)&a.nFileSizeHigh,sizeof a.nFileSizeHigh,0)&&
                      CryptHashData(hash,(const BYTE *)&a.nFileSizeLow,sizeof a.nFileSizeLow,0)));
}
static int signature(const WCHAR *base,const struct sapi_dictionary_file *files,size_t count,int community,WCHAR hex[65])
{
    HCRYPTPROV provider=0;HCRYPTHASH hash=0;BYTE value[32];DWORD length=sizeof value;int ok=0;
    if(!CryptAcquireContextW(&provider,NULL,NULL,PROV_RSA_AES,CRYPT_VERIFYCONTEXT)||
       !CryptCreateHash(provider,CALG_SHA_256,0,0,&hash))goto done;
    static const BYTE version[]="reloq-speech-dictionaries-2";
    if(!CryptHashData(hash,version,sizeof version,0)||
       !CryptHashData(hash,(const BYTE *)&community,sizeof community,0)||
       !CryptHashData(hash,(const BYTE *)base,(DWORD)((wcslen(base)+1)*sizeof(WCHAR)),0))goto done;
    if(base[0])for(size_t i=0;i<sizeof volumes/sizeof *volumes;++i)for(unsigned j=0;j<3;++j){
        WCHAR path[2048];if(!volume_path(path,2048,base,i,j)||!attributes(hash,path,0))goto done;}
    for(size_t i=0;i<count;++i){
        if(!CryptHashData(hash,(const BYTE *)&files[i].dialect,sizeof files[i].dialect,0)||
           !CryptHashData(hash,(const BYTE *)&files[i].volume,sizeof files[i].volume,0)||
           !CryptHashData(hash,(const BYTE *)&files[i].format,sizeof files[i].format,0)||
           !CryptHashData(hash,(const BYTE *)&files[i].voice,sizeof files[i].voice,0)||
           !attributes(hash,files[i].path,1))goto done;
    }
    if(!CryptGetHashParam(hash,HP_HASHVAL,value,&length,0)||length!=32)goto done;
    for(size_t i=0;i<32;++i)swprintf(hex+2*i,3,L"%02x",value[i]);hex[64]=0;ok=1;
done:if(hash)CryptDestroyHash(hash);if(provider)CryptReleaseContext(provider,0);return ok;
}
static int read_file(const WCHAR *path,int required,unsigned char **data,size_t *length)
{
    *data=NULL;*length=0;FILE *f=_wfopen(path,L"rb");
    if(!f){DWORD attr=GetFileAttributesW(path);return !required&&attr==INVALID_FILE_ATTRIBUTES&&
        (GetLastError()==ERROR_FILE_NOT_FOUND||GetLastError()==ERROR_PATH_NOT_FOUND);}
    if(fseek(f,0,SEEK_END)){fclose(f);return 0;}
    long size=ftell(f);
    if(size<0||(unsigned long)size>LIMIT||fseek(f,0,SEEK_SET)){fclose(f);return 0;}
    unsigned char *bytes=malloc(size?(size_t)size:1);if(!bytes){fclose(f);return 0;}
    size_t n=fread(bytes,1,(size_t)size,f);
    int ok=n==(size_t)size&&fgetc(f)==EOF&&!ferror(f);fclose(f);
    if(!ok){free(bytes);return 0;}*data=bytes;*length=n;return 1;
}
static int ready(const WCHAR *path)
{
    WCHAR marker[2048];WIN32_FILE_ATTRIBUTE_DATA a;
    return swprintf(marker,2048,L"%ls\\ready",path)>=0&&
        GetFileAttributesExW(marker,GetFileExInfoStandard,&a)&&!(a.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY);
}
static int speech_file(const struct sapi_dictionary_file *file,const unsigned char *data,size_t length,int *is_speech)
{
    *is_speech=file->format==SAPI_DICT_NVDA||
        (file->format==SAPI_DICT_AUTO&&sapi_dictionary_looks_nvda(data,length));
    if(!*is_speech)return 1;
    struct reloq_nvda_speech *dictionary=reloq_nvda_speech_new();if(!dictionary)return 0;
    int ok=reloq_nvda_speech_add(dictionary,data,length);reloq_nvda_speech_free(dictionary);return ok;
}
static void clear_stage(const WCHAR *path)
{
    WCHAR file[2048];for(size_t i=0;i<sizeof volumes/sizeof *volumes;++i)for(unsigned j=0;j<3;++j)
        if(volume_path(file,2048,path,i,j))DeleteFileW(file);
    if(swprintf(file,2048,L"%ls\\nvda-*.nvda",path)>=0){WIN32_FIND_DATAW item;
        HANDLE search=FindFirstFileW(file,&item);
        if(search!=INVALID_HANDLE_VALUE){do{
            if(!(item.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)&&
               swprintf(file,2048,L"%ls\\%ls",path,item.cFileName)>=0)DeleteFileW(file);
        }while(FindNextFileW(search,&item));FindClose(search);}}
    if(swprintf(file,2048,L"%ls\\nvda.ready",path)>=0)DeleteFileW(file);
    if(swprintf(file,2048,L"%ls\\.reloq-context-origin",path)>=0)DeleteFileW(file);
    if(swprintf(file,2048,L"%ls\\ready",path)>=0)DeleteFileW(file);RemoveDirectoryW(path);
}
static void context_personal(unsigned char keys[2][26*26],int language,const unsigned char *data,size_t length)
{
    int slot=language==0x10000?0:language==0x10001?1:-1;if(slot<0)return;
    for(size_t start=0;start<length;) {
        size_t end=start;while(end<length&&data[end]!='\r'&&data[end]!='\n')++end;
        size_t tab=start;while(tab<end&&data[tab]!='\t')++tab;
        size_t a=start,b=tab,value=tab<end?tab+1:end;
        while(a<b&&(data[a]==' '||data[a]=='\t'))++a;
        while(b>a&&(data[b-1]==' '||data[b-1]=='\t'))--b;
        while(value<end&&(data[value]==' '||data[value]=='\t'))++value;
        if(b-a==2&&value<end) {
            unsigned x=data[a],y=data[a+1];if(x>='a'&&x<='z')x-=32;if(y>='a'&&y<='z')y-=32;
            if(x>='A'&&x<='Z'&&y>='A'&&y<='Z')keys[slot][(x-'A')*26+y-'A']=1;
        }
        start=end;while(start<length&&(data[start]=='\r'||data[start]=='\n'))++start;
    }
}
static int build(const WCHAR *base,const struct sapi_dictionary_file *files,size_t count,const WCHAR *stage,int community)
{
    unsigned char personal[2][26*26]={{0}};
    for(size_t lang=0;lang<sizeof volumes/sizeof *volumes;++lang)for(unsigned volume=0;volume<3;++volume){
        struct sapi_dictionary_input input[SAPI_DICTIONARY_FILES_MAX+1]={0};size_t used=0;WCHAR path[2048];
        if(base[0]){
            unsigned char *data=NULL;size_t length=0;
            if(!volume_path(path,2048,base,lang,volume)||!read_file(path,0,&data,&length))return 0;
            if(data)input[used++]=(struct sapi_dictionary_input){data,length};
        }
        int ok=1;
        for(size_t i=0;i<count;++i)if(same_volume_language(files[i].dialect,volumes[lang].dialect)&&files[i].volume==volume){
            unsigned char *data=NULL;size_t length=0;
            if(!read_file(files[i].path,1,&data,&length)){ok=0;break;}
            int is_speech=0;
            if(!speech_file(files+i,data,length,&is_speech)){free(data);ok=0;break;}
            if(is_speech)free(data);else {
                context_personal(personal,files[i].dialect,data,length);
                input[used++]=(struct sapi_dictionary_input){data,length};}}
        unsigned char *merged=NULL;size_t size=0;
        if(ok&&used)ok=sapi_dictionary_merge(input,used,volumes[lang].dialect==0x40000&&volume==1,&merged,&size);
        for(size_t i=0;i<used;++i)free((void *)input[i].data);
        if(ok&&used){if(!volume_path(path,2048,stage,lang,volume))ok=0;
            else {FILE *f=_wfopen(path,L"wb");if(!f)ok=0;else{ok=fwrite(merged,1,size,f)==size;if(fclose(f))ok=0;}}}
        free(merged);if(!ok)return 0;
    }
    int has_speech=0;
    for(size_t i=0;i<count;++i){unsigned char *data=NULL;size_t length=0;int is_speech=0;
        if(!read_file(files[i].path,1,&data,&length))return 0;
        int ok=speech_file(files+i,data,length,&is_speech);
        if(ok&&is_speech){WCHAR path[2048];has_speech=1;
            if(swprintf(path,2048,L"%ls\\nvda-%03u-%08x-%lu.nvda",stage,(unsigned)i,
                (unsigned)files[i].dialect,(unsigned long)files[i].voice)<0)ok=0;
            else {FILE *out=_wfopen(path,L"wb");if(!out)ok=0;
                else {ok=fwrite(data,1,length,out)==length;if(fclose(out))ok=0;}}}
        free(data);if(!ok)return 0;
    }
    if(has_speech){WCHAR path[2048];if(swprintf(path,2048,L"%ls\\nvda.ready",stage)<0)return 0;
        FILE *f=_wfopen(path,L"wb");if(!f)return 0;if(fclose(f))return 0;}
    WCHAR marker[2048];if(swprintf(marker,2048,L"%ls\\.reloq-context-origin",stage)<0)return 0;
    FILE *origin=_wfopen(marker,L"wb");if(!origin)return 0;
    int good=fprintf(origin,"RELOQ-CONTEXT-1\nC=%d\n",community?1:0)>0;
    for(int slot=0;slot<2;++slot)for(int i=0;i<26*26;++i)if(personal[slot][i])
        if(fprintf(origin,"P=%s:%c%c\n",slot?"ENG":"ENU",'A'+i/26,'A'+i%26)<0)good=0;
    if(fclose(origin))good=0;if(!good)return 0;
    if(swprintf(marker,2048,L"%ls\\ready",stage)<0)return 0;
    FILE *f=_wfopen(marker,L"wb");if(!f)return 0;return fclose(f)==0;
}
HRESULT sapi_dictionary_prepare(const struct sapi_settings *settings,const struct sapi_dictionary_file *files,
                                size_t count,WCHAR *path,size_t capacity)
{
    if(!settings||!path||!capacity||(!files&&count)||count>SAPI_DICTIONARY_FILES_MAX)return E_INVALIDARG;path[0]=0;
    WCHAR base[2048]=L"";
    if(settings->dictionaries){
        if(settings->directory[0])wcscpy(base,settings->directory);
        else if(!sapi_default_dictionary_path(base,2048))return E_FAIL;
        WIN32_FILE_ATTRIBUTE_DATA a;
        if(!GetFileAttributesExW(base,GetFileExInfoStandard,&a)||!(a.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY))return E_FAIL;
    }
    int community=settings->dictionaries&&!settings->directory[0];
    HRESULT result=S_OK;
    if(!count&&!community){if(wcslen(base)>=capacity)result=E_INVALIDARG;else wcscpy(path,base);return result;}
    WCHAR root[2048],before[65],after[65],target[2048],stage[2048];
    if(!snapshot_root(root,2048)||!signature(base,files,count,community,before)||
       swprintf(target,2048,L"%ls\\%ls",root,before)<0||wcslen(target)>=capacity)return E_FAIL;
    if(ready(target)){wcscpy(path,target);return S_OK;}
    if(swprintf(stage,2048,L"%ls\\stage-%lu-%lu",root,(unsigned long)GetCurrentProcessId(),
        (unsigned long)GetCurrentThreadId())<0)return E_FAIL;
    clear_stage(stage);
    if(!CreateDirectoryW(stage,NULL))return E_FAIL;
    if(!build(base,files,count,stage,community)||!signature(base,files,count,community,after)||wcscmp(before,after))result=E_FAIL;
    else if(!MoveFileExW(stage,target,MOVEFILE_WRITE_THROUGH)&&!ready(target))result=E_FAIL;
    else {wcscpy(path,target);result=S_OK;}
    clear_stage(stage);return result;
}
HRESULT sapi_dictionary_resolve(const struct sapi_settings *settings,WCHAR *path,size_t capacity)
{
    if(!settings||!path||!capacity)return E_INVALIDARG;
    struct sapi_dictionary_file *files=calloc(SAPI_DICTIONARY_FILES_MAX,sizeof *files);if(!files)return E_OUTOFMEMORY;
    size_t count=0;HRESULT result=sapi_dictionary_files_load(files,SAPI_DICTIONARY_FILES_MAX,&count);
    DWORD source=sapi_dictionary_source();ULONGLONG now=GetTickCount64();int match=0;
    int cacheable=count||(settings->dictionaries&&!settings->directory[0]);
    if(SUCCEEDED(result)&&cacheable){
        AcquireSRWLockShared(&cache_lock);
        match=cache.valid&&cache.enabled==settings->dictionaries&&cache.source==source&&
              cache.count==count&&!wcscmp(cache.directory,settings->directory)&&
              !memcmp(cache.files,files,count*sizeof *files);
        if(match&&now-cache.checked<500&&wcslen(cache.path)<capacity){
            wcscpy(path,cache.path);ReleaseSRWLockShared(&cache_lock);free(files);return S_OK;
        }
        ReleaseSRWLockShared(&cache_lock);
    }
    if(SUCCEEDED(result))result=sapi_dictionary_prepare(settings,files,count,path,capacity);
    if(FAILED(result)&&match){
        AcquireSRWLockShared(&cache_lock);
        if(cache.valid&&cache.enabled==settings->dictionaries&&cache.source==source&&cache.count==count&&
           !wcscmp(cache.directory,settings->directory)&&!memcmp(cache.files,files,count*sizeof *files)&&
           ready(cache.path)&&wcslen(cache.path)<capacity){wcscpy(path,cache.path);result=S_OK;}
        ReleaseSRWLockShared(&cache_lock);
    } else if(SUCCEEDED(result)&&cacheable){
        AcquireSRWLockExclusive(&cache_lock);
        cache.valid=1;cache.enabled=settings->dictionaries;cache.source=source;cache.checked=now;
        wcscpy(cache.directory,settings->directory);wcscpy(cache.path,path);cache.count=count;
        memcpy(cache.files,files,count*sizeof *files);
        ReleaseSRWLockExclusive(&cache_lock);
    }
    if(FAILED(result)){
        /* A disconnected or temporarily inaccessible personal file must
         * not prevent a new voice from speaking. Use the available community
         * directory, or no dictionary, and retry the files next time. The
         * dialog still validates them with sapi_dictionary_prepare. */
        path[0]=0;
        if(settings->dictionaries){
            if(settings->directory[0]&&wcslen(settings->directory)<capacity)wcscpy(path,settings->directory);
            else if(!settings->directory[0]&&FAILED(sapi_dictionary_prepare(settings,NULL,0,path,capacity)))
                (void)sapi_default_dictionary_path(path,capacity);
            WIN32_FILE_ATTRIBUTE_DATA info;
            if(path[0]&&(!GetFileAttributesExW(path,GetFileExInfoStandard,&info)||
                         !(info.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)))path[0]=0;
        }
        result=S_OK;
    }
    free(files);return result;
}
