/* Thin Android transport for the same native C core used by NVDA.
 * A persistent Java worker owns every engine. Only stop crosses threads. */
#include <jni.h>
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include "reloq_eci.h"
#include "reloq_voice_controls.h"
#include "reloq_unicode.h"
#define RELOQ_SSML_UNIT jchar
#include "reloq_ssml.h"

JNIEXPORT jstring JNICALL
Java_org_reloq_tts_NativeEngine_filterSSML(JNIEnv *env,jclass type,jstring text)
{
    (void)type;
    jsize n=(*env)->GetStringLength(env,text);
    if(!n)return text;
    jchar *copy=malloc((size_t)n*sizeof *copy);
    if(!copy)return text;
    (*env)->GetStringRegion(env,text,0,n,copy);
    if((*env)->ExceptionCheck(env)){free(copy);return NULL;}
    size_t kept=reloq_filter_ssml(copy,(size_t)n,NULL);
    jstring result=kept==(size_t)n?text:(*env)->NewString(env,copy,(jsize)kept);
    free(copy);
    return result;
}

#define PCM_SAMPLES 1100
typedef struct {
    int dialect;
    ECIHand handle;
    short *pcm;
    char *dictionary;
    int controls[23+RELOQ_ECI_EQ_FILTER_COUNT*RELOQ_ECI_EQ_FILTER_STRIDE],configured;
} language_engine;
typedef struct {
    JavaVM *vm;
    pthread_mutex_t guard;
    ECIHand active;
    char *dictionary;
    language_engine *engines;
    size_t engine_limit;
    jobject sink;
    jmethodID write, cancelled;
} android_engine;

JNIEXPORT jboolean JNICALL
Java_org_reloq_tts_NativeEngine_isEmoji(JNIEnv *env,jclass type,jint codepoint)
{
    (void)env;(void)type;
    return reloq_unicode_is_emoji((uint32_t)codepoint)?JNI_TRUE:JNI_FALSE;
}

JNIEXPORT jboolean JNICALL
Java_org_reloq_tts_NativeEngine_isDefaultEmoji(JNIEnv *env,jclass type,jint codepoint)
{
    (void)env;(void)type;
    return reloq_unicode_is_default_emoji((uint32_t)codepoint)?JNI_TRUE:JNI_FALSE;
}

JNIEXPORT jbyteArray JNICALL
Java_org_reloq_tts_NativeEngine_symbolNameUtf8(JNIEnv *env,jclass type,jint codepoint,jint language)
{
    (void)type;char name[1024];
    if(!reloq_unicode_symbol_name((uint32_t)codepoint,language,name,sizeof name))return NULL;
    jsize n=(jsize)strlen(name);jbyteArray result=(*env)->NewByteArray(env,n);
    if(result)(*env)->SetByteArrayRegion(env,result,0,n,(const jbyte *)name);
    return result;
}

static int same_path(const char *a,const char *b)
{return (!a&&!b)||(a&&b&&!strcmp(a,b));}

static int set_pitch_hz(ECIHand handle,int hz)
{
    if(hz<RELOQ_PITCH_HZ_MIN||hz>RELOQ_PITCH_HZ_MAX ||
       eciSetParam(handle,RELOQ_ECI_REAL_WORLD_UNITS,1)<0)return 0;
    int result=eciSetVoiceParam(handle,0,2,hz);
    int restored=eciSetParam(handle,RELOQ_ECI_REAL_WORLD_UNITS,0);
    return result>=0&&restored>=0;
}

static int is_cancelled(JNIEnv *env, android_engine *engine)
{
    jboolean result = (*env)->CallBooleanMethod(env, engine->sink, engine->cancelled);
    return (*env)->ExceptionCheck(env) || result;
}

static int ECICALL receive(ECIHand handle, int message, int samples, void *opaque)
{
    android_engine *engine = opaque;
    JNIEnv *env = NULL;
    int attached = 0, result = 2;
    if ((*engine->vm)->GetEnv(engine->vm, (void **)&env, JNI_VERSION_1_6) != JNI_OK) {
#if defined(__ANDROID__)
        if ((*engine->vm)->AttachCurrentThread(engine->vm, &env, NULL) != JNI_OK)
#else
        if ((*engine->vm)->AttachCurrentThread(engine->vm, (void **)&env, NULL) != JNI_OK)
#endif
            return 2;
        attached = 1;
    }
    if (!is_cancelled(env, engine)) {
        if (message != RELOQ_ECI_WAVEFORM_BUFFER) result = 1;
        else if (samples >= 0 && samples <= PCM_SAMPLES) {
            for (size_t i = 0; i < engine->engine_limit; ++i) {
                if (engine->engines[i].handle != handle) continue;
                jbyteArray data = (*env)->NewByteArray(env, samples * 2);
                if (data) {
                    (*env)->SetByteArrayRegion(env, data, 0, samples * 2,
                        (const jbyte *)engine->engines[i].pcm);
                    if (!(*env)->ExceptionCheck(env) &&
                        (*env)->CallBooleanMethod(env, engine->sink, engine->write, data))
                        result = 1;
                    (*env)->DeleteLocalRef(env, data);
                }
                break;
            }
        }
    }
    /* Exceptions on an attached native thread cannot be delivered to the
     * worker. Abort output and let the synchronous call report failure. */
    if (attached) {
        if ((*env)->ExceptionCheck(env)) { (*env)->ExceptionClear(env); result = 2; }
        (*engine->vm)->DetachCurrentThread(engine->vm);
    }
    return result;
}

JNIEXPORT jlong JNICALL
Java_org_reloq_tts_NativeEngine_create(JNIEnv *env, jclass type)
{
    (void)type;
    android_engine *engine = calloc(1, sizeof *engine);
    if (!engine) return 0;
    /* The engine catalogue is the source of truth. A fixed cache would
     * reject the next language after all previous languages were used. */
    int count=0;
    if(eciGetAvailableLanguages(NULL,&count)!=0||count<=0) {free(engine);return 0;}
    engine->engine_limit=(size_t)count;
    engine->engines=calloc(engine->engine_limit,sizeof *engine->engines);
    if(!engine->engines){free(engine);return 0;}
    if ((*env)->GetJavaVM(env, &engine->vm) != JNI_OK ||
        pthread_mutex_init(&engine->guard, NULL)) {free(engine->engines);free(engine);return 0;}
    return (jlong)(intptr_t)engine;
}

JNIEXPORT jboolean JNICALL
Java_org_reloq_tts_NativeEngine_synthesizeImpl(JNIEnv *env, jclass type,
    jlong pointer, jint dialect, jintArray controls, jbyteArray text, jobject sink, jint text_mode)
{
    (void)type;
    android_engine *engine = (android_engine *)(intptr_t)pointer;
    enum { EQ_END=19+RELOQ_ECI_EQ_FILTER_COUNT*RELOQ_ECI_EQ_FILTER_STRIDE, CONTROL_COUNT=EQ_END+4 };
    if (!engine || (*env)->GetArrayLength(env, controls) != CONTROL_COUNT) return JNI_FALSE;
    engine->sink = (*env)->NewGlobalRef(env, sink);
    if (!engine->sink) return JNI_FALSE;
    jclass sink_type = (*env)->GetObjectClass(env, sink);
    engine->write = (*env)->GetMethodID(env, sink_type, "write", "([B)Z");
    engine->cancelled = (*env)->GetMethodID(env, sink_type, "isCancelled", "()Z");
    (*env)->DeleteLocalRef(env, sink_type);
    int ok = 0;
    ECIHand handle = NULL;
    if (!engine->write || !engine->cancelled || is_cancelled(env, engine)) goto done;
    language_engine *slot = NULL;
    for (size_t i = 0; i < engine->engine_limit; ++i)
        if (engine->engines[i].handle && engine->engines[i].dialect == dialect)
            { slot = &engine->engines[i]; break; }
    if (!slot) {
        for (size_t i = 0; i < engine->engine_limit; ++i)
            if (!engine->engines[i].handle) { slot = &engine->engines[i]; break; }
        if (!slot) goto done;
        handle = eciNewEx(dialect);
        if (!handle) goto done;
        slot->pcm=malloc(PCM_SAMPLES*sizeof *slot->pcm);
        eciSetParam(handle, RELOQ_ECI_VOICE_MODE, RELOQ_ECI_VOICE_GENERIC);
        if (!slot->pcm || eciSetOutputBuffer(handle, PCM_SAMPLES, slot->pcm) <= 0) {
            free(slot->pcm);slot->pcm=NULL;eciDelete(handle);handle=NULL;goto done;
        }
        slot->dialect = dialect;
        slot->handle = handle;
        eciRegisterCallback(handle, receive, engine);
    }
    handle = slot->handle;
    pthread_mutex_lock(&engine->guard);
    engine->active = handle;
    pthread_mutex_unlock(&engine->guard);
    if (is_cancelled(env, engine)) goto done;
    if(!same_path(slot->dictionary,engine->dictionary)) {
        char *copy=NULL;
        if(engine->dictionary) {
            size_t n=strlen(engine->dictionary)+1;copy=malloc(n);
            if(!copy)goto done;
            memcpy(copy,engine->dictionary,n);
        }
        if(!eciSetDictionaryPath(handle,engine->dictionary)){free(copy);goto done;}
        free(slot->dictionary);slot->dictionary=copy;
    }
    jint values[CONTROL_COUNT];
    static const int parameters[19] = {
        RELOQ_ECI_GENDER, RELOQ_ECI_HEAD_SIZE, RELOQ_ECI_NATIVE_PITCH,
        RELOQ_ECI_NATIVE_INFLECTION, RELOQ_ECI_ROUGHNESS,
        RELOQ_ECI_BREATHINESS, RELOQ_ECI_NATIVE_VOLUME,
        RELOQ_ECI_NATIVE_SPEED, RELOQ_ECI_SAMPLE_RATE, RELOQ_ECI_PAUSE_MODE,
        RELOQ_ECI_PROCESS_TAGS, RELOQ_ECI_DICTIONARY, RELOQ_ECI_PHRASE_PREDICTION,
        RELOQ_ECI_ORIGINAL_QUESTIONS, RELOQ_ECI_MELLOW_MODE, RELOQ_ECI_NATIVE_WPM,
        RELOQ_ECI_EQ_LOW, RELOQ_ECI_EQ_MID, RELOQ_ECI_EQ_HIGH
    };
    (*env)->GetIntArrayRegion(env, controls, 0, CONTROL_COUNT, values);
    if ((*env)->ExceptionCheck(env)) goto done;
    for (size_t i = 0; i < CONTROL_COUNT; ++i)
        if(!slot->configured||slot->controls[i]!=values[i]) {
            if(i==2&&values[i]>RELOQ_PITCH_HZ_OFFSET) {
                if(!set_pitch_hz(handle,values[i]-RELOQ_PITCH_HZ_OFFSET))goto done;
            } else if(eciSetParam(handle,i<19?parameters[i]:i<EQ_END?
                RELOQ_ECI_EQ_FILTER_BASE+(int)i-19:i==EQ_END?RELOQ_ECI_ORIGINAL_ACOUSTIC_CLOCK:
                i==EQ_END+1?RELOQ_ECI_WORD_SEGMENTATION:i==EQ_END+2?RELOQ_ECI_CAMEL_CASE:
                RELOQ_ECI_PITCH_DECLINATION,values[i])<0)goto done;
            slot->controls[i]=values[i];
        }
    slot->configured=1;
    eciClearInput(handle);
    jsize length = (*env)->GetArrayLength(env, text);
    jbyte *bytes = (*env)->GetByteArrayElements(env, text, NULL);
    if (!bytes) goto done;
    int accepted = eciAddTextUtf8(handle, bytes, (size_t)length, text_mode);
    (*env)->ReleaseByteArrayElements(env, text, bytes, JNI_ABORT);
    if (accepted && !is_cancelled(env, engine))
        ok = eciSynthesize(handle) && eciSynchronize(handle);
done:
    pthread_mutex_lock(&engine->guard);
    engine->active = NULL;
    pthread_mutex_unlock(&engine->guard);
    if (handle) eciClearInput(handle);
    (*env)->DeleteGlobalRef(env, engine->sink);
    engine->sink = NULL;
    return ok ? JNI_TRUE : JNI_FALSE;
}

JNIEXPORT void JNICALL
Java_org_reloq_tts_NativeEngine_dictionary(JNIEnv *env,jclass type,jlong pointer,jstring path)
{
    (void)type;
    android_engine *engine=(android_engine *)(intptr_t)pointer;if(!engine)return;
    const char *text=path?(*env)->GetStringUTFChars(env,path,NULL):NULL;
    if(path&&!text)return;
    if(same_path(text,engine->dictionary)) {
        if(text)(*env)->ReleaseStringUTFChars(env,path,text);
        return;
    }
    char *copy=NULL;
    if(text) {
        size_t n=strlen(text)+1;copy=malloc(n);
        if(copy)memcpy(copy,text,n);
        (*env)->ReleaseStringUTFChars(env,path,text);
        if(!copy) {
            jclass cls=(*env)->FindClass(env,"java/lang/OutOfMemoryError");
            if(cls)(*env)->ThrowNew(env,cls,"dictionary path");
            return;
        }
    }
    if(same_path(copy,engine->dictionary)){free(copy);return;}
    free(engine->dictionary);engine->dictionary=copy;
    /* Explicit disable releases unused language tables as well. New data
     * loads lazily when a particular language is actually used again. */
    if(!copy)for(size_t i=0;i<engine->engine_limit;++i) {
        language_engine *slot=engine->engines+i;
        if(slot->handle&&slot->dictionary&&eciSetDictionaryPath(slot->handle,NULL)) {
            free(slot->dictionary);slot->dictionary=NULL;
        }
    }
}

JNIEXPORT void JNICALL
Java_org_reloq_tts_NativeEngine_stop(JNIEnv *env, jclass type, jlong pointer, jobject sink)
{
    (void)type;
    android_engine *engine = (android_engine *)(intptr_t)pointer;
    if (!engine) return;
    pthread_mutex_lock(&engine->guard);
    if (engine->active && (*env)->IsSameObject(env, engine->sink, sink))
        eciStop(engine->active);
    pthread_mutex_unlock(&engine->guard);
}

JNIEXPORT void JNICALL
Java_org_reloq_tts_NativeEngine_destroy(JNIEnv *env, jclass type, jlong pointer)
{
    (void)env; (void)type;
    android_engine *engine = (android_engine *)(intptr_t)pointer;
    if (!engine) return;
    for (size_t i = 0; i < engine->engine_limit; ++i) {
        if(engine->engines[i].handle)eciDelete(engine->engines[i].handle);
        free(engine->engines[i].pcm);free(engine->engines[i].dictionary);
    }
    pthread_mutex_destroy(&engine->guard);
    free(engine->engines);
    free(engine->dictionary);free(engine);
}
