package org.reloq.tts;

import android.media.AudioFormat;
import android.speech.tts.SynthesisCallback;
import android.speech.tts.SynthesisRequest;
import android.speech.tts.TextToSpeech;
import android.speech.tts.TextToSpeechService;
import android.speech.tts.Voice;
import android.util.Log;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Future;

public final class ReLoqService extends TextToSpeechService {
    private final Object contextGuard = new Object();
    private final Object dictionaryGuard = new Object();
    private final ExecutorService worker = Executors.newSingleThreadExecutor(r ->
        new Thread(r,"ReLoq C engine"));
    private long context;
    private volatile boolean destroyed;
    private boolean dictionariesStarted,legacyFilesCleaned;
    private Future<?> dictionaryStartup;
    private String speechDictionaryPath;
    private int speechDictionaryLanguage=-1,speechDictionaryVoice=-1;
    private SpeechDictionary speechDictionary;
    private volatile PcmQueue active;
    private volatile Catalog.Language selected = Catalog.LANGUAGES[3];

    private static void sendAudio(SynthesisCallback callback,PcmQueue queue,byte[] block) {
        for(int offset=0;offset<block.length;) {
            int count=Math.min(callback.getMaxBufferSize(),block.length-offset);
            if(count<=0 || queue.isCancelled() ||
                callback.audioAvailable(block,offset,count)!=TextToSpeech.SUCCESS) {
                queue.cancel();return;
            }
            offset+=count;
        }
    }

    @Override public void onCreate(){super.onCreate();startDictionariesIfUnlocked();}

    /** Never touch credential-protected files before the first unlock. */
    private boolean startDictionariesIfUnlocked() {
        if(!BootPreferences.unlocked(this))return false;
        synchronized(dictionaryGuard) {
            if(destroyed)return false;
            if(!dictionariesStarted) {
                BootPreferences.refresh(this);
                dictionaryStartup=DictionaryStore.start(this);
                dictionariesStarted=true;
                new Thread(() -> {
                    try {UpdateScheduler.schedule(getApplicationContext());}
                    catch(RuntimeException error) {Log.w("ReLoq","Update scheduling failed",error);}
                },"ReLoq update scheduling").start();
            } else if(dictionaryStartup!=null&&dictionaryStartup.isDone()) {
                try {dictionaryStartup.get();}
                catch(java.util.concurrent.ExecutionException error) {dictionaryStartup=DictionaryStore.retryStartup(this);}
                catch(InterruptedException error) {Thread.currentThread().interrupt();}
            }
            return true;
        }
    }
    @Override protected String[] onGetLanguage() {
        Catalog.Language item = selected;
        return new String[]{item.locale.getISO3Language(),item.locale.getISO3Country(),""};
    }
    @Override protected int onIsLanguageAvailable(String lang, String country, String variant) {
        Catalog.Language item=Catalog.find(lang,country);
        if (item==null) return TextToSpeech.LANG_NOT_SUPPORTED;
        return country!=null && (country.equalsIgnoreCase(item.locale.getCountry()) ||
            country.equalsIgnoreCase(item.locale.getISO3Country()))
            ? TextToSpeech.LANG_COUNTRY_AVAILABLE : TextToSpeech.LANG_AVAILABLE;
    }
    @Override protected int onLoadLanguage(String lang, String country, String variant) {
        Catalog.Language item=Catalog.find(lang,country);
        if (item!=null) selected=item;
        return onIsLanguageAvailable(lang,country,variant);
    }
    @Override public List<Voice> onGetVoices() {
        List<Voice> result=new ArrayList<>();
        for (Catalog.Language item:Catalog.LANGUAGES)
            for (int p=0;p<Catalog.PROFILES.length;++p)
                result.add(new Voice(item.voice(p),item.locale,Voice.QUALITY_NORMAL,
                    Voice.LATENCY_VERY_LOW,false,Collections.emptySet()));
        // Automatic detection voices: script runs switch engines per language.
        for (int p=0;p<Catalog.PROFILES.length;++p)
            result.add(new Voice(AutoLanguage.voice(p),java.util.Locale.US,
                Voice.QUALITY_NORMAL,Voice.LATENCY_VERY_LOW,false,Collections.emptySet()));
        return result;
    }
    @Override public int onIsValidVoiceName(String name) {
        return Catalog.forVoice(name)==null&&!AutoLanguage.isVoice(name)
            ? TextToSpeech.ERROR : TextToSpeech.SUCCESS;
    }
    @Override public int onLoadVoice(String name) {
        Catalog.Language item=Catalog.forVoice(name);
        if(item==null) {
            if(!AutoLanguage.isVoice(name)) return TextToSpeech.ERROR;
            selected=Catalog.LANGUAGES[0];
            return TextToSpeech.SUCCESS;
        }
        selected=item;
        return TextToSpeech.SUCCESS;
    }
    @Override public String onGetDefaultVoiceNameFor(String lang,String country,String variant) {
        Catalog.Language item=Catalog.find(lang,country);
        int p=BootPreferences.forService(this,BootPreferences.unlocked(this)).getInt("profile",0);
        return item==null ? null : item.voice(Catalog.profile(null,p));
    }

    /** Disk I/O and core creation stay on the persistent engine worker. */
    private long ensureContext() throws Exception {
        // Generated lexicons live in credential storage; defer cleanup until
        // an unlocked request even if the native context was created earlier.
        if(!legacyFilesCleaned&&BootPreferences.unlocked(this)) {
            File[] oldData=getFilesDir().listFiles();
            if(oldData!=null)for(File old:oldData)
                if(old.getName().matches("german-(?:[0-9a-f]{64}|0\\.2\\.(?:189|190))\\.rlex") ||
                   old.getName().equals("german.rlex.tmp"))old.delete();
            legacyFilesCleaned=true;
        }
        synchronized(contextGuard) {
            if(destroyed) return 0;
            if(context!=0) return context;
        }
        long created=NativeEngine.create();
        if(created==0) throw new IllegalStateException("Native engine initialization failed");
        synchronized(contextGuard) {
            if(!destroyed) { context=created; return created; }
        }
        NativeEngine.destroy(created);
        return 0;
    }
    // TalkBack can send a line break as a separate request. A raw
    // separator is layout. Never infer reading mode from request timing.
    private static boolean onlyLineBreaks(String text) {
        boolean line=false;
        for(int i=0;i<text.length();++i) {
            char c=text.charAt(i);
            if(c=='\n'||c=='\r'||c=='\u0085'||c=='\u2028'||c=='\u2029')line=true;
            else if(!Character.isWhitespace(c)&&!Character.isSpaceChar(c))return false;
        }
        return line;
    }

    @Override protected void onSynthesizeText(SynthesisRequest request,SynthesisCallback callback) {
        PcmQueue queue=new PcmQueue(16);
        active=queue;
        try {
            synthesize(request,callback,queue);
        } catch(RuntimeException failure) {
            // A failed consumer must release a producer waiting on a full
            // queue before another request can use the single engine worker.
            queue.cancel();
            try {callback.error(TextToSpeech.ERROR_SERVICE);}
            catch(RuntimeException unavailable) { /* The client disconnected. */ }
        } finally {
            if(queue.isCancelled())stopNative(queue);
            if(active==queue)active=null;
            try {callback.done();}
            catch(RuntimeException unavailable) { /* The client disconnected. */ }
        }
    }

    private void synthesize(SynthesisRequest request,SynthesisCallback callback,PcmQueue queue) {
        android.content.SharedPreferences preferences=BootPreferences.forService(this,BootPreferences.unlocked(this));
        Catalog.Language item=null;
        boolean autoLanguage=AutoLanguage.isVoice(request.getVoiceName());
        if(!autoLanguage) item=Catalog.forVoice(request.getVoiceName());
        if(item==null&&!autoLanguage) item=Catalog.find(request.getLanguage(),request.getCountry());
        boolean androidVoice=preferences.getBoolean("androidVoice",true);
        if(!androidVoice) {
            int stored=VoiceSettings.bounded(AutoLanguage.fromPreference(preferences.getInt("language",AutoLanguage.toPreference(3))),0,AutoLanguage.INDEX);
            autoLanguage=stored==AutoLanguage.INDEX;
            if(autoLanguage) {
                // Falls back to the stored base language for pure numbers,
                // symbols and scripts without an Eloquence variant.
                int base=VoiceSettings.bounded(preferences.getInt("autoBase",0),0,Catalog.LANGUAGES.length-1);
                item=Catalog.LANGUAGES[base];
            } else item=Catalog.LANGUAGES[stored];
        }
        if(autoLanguage&&item==null) {
            int base=VoiceSettings.bounded(preferences.getInt("autoBase",0),0,Catalog.LANGUAGES.length-1);
            item=Catalog.LANGUAGES[base];
        }
        if(item==null) {
            String language=request.getLanguage();
            String voice=request.getVoiceName();
            if((language==null||language.isEmpty()||"und".equalsIgnoreCase(language))
                    &&(voice==null||voice.isEmpty())) {
                item=selected;
            } else {
                callback.error(TextToSpeech.ERROR_INVALID_REQUEST);
                return;
            }
        }
        if(queue.isCancelled())return;
        final boolean automatic=autoLanguage;
        selected=item;
        int profile=Catalog.profile(androidVoice?request.getVoiceName():null,
            preferences.getInt("profile",0));
        VoiceSettings settings=Preferences.read(preferences,profile);
        settings.numberMode=VoiceSettings.bounded(preferences.getInt("numberMode",NumberReading.AUTO),0,2);
        settings.digitThreshold=VoiceSettings.bounded(preferences.getInt("numberDigitThreshold",5),1,20);
        int rate=VoiceSettings.bounded(settings.rate,0,Catalog.RATES.length-1);
        int[] controls=settings.controls(request.getSpeechRate(),request.getPitch(),item.id);
        String originalText=request.getCharSequenceText().toString();
        if(settings.ignoreSSML && originalText.indexOf('<')>=0)
            originalText=NativeEngine.filterSSML(originalText);
        if(!settings.tags && originalText.indexOf('`')>=0) {
            // Formatting delimiters separate words but do not supply pause punctuation.
            originalText=originalText.replaceAll("(?<!`)`++(?=[\\p{P}\\s]|$)","").replaceAll("`+"," ");
        }
        final String speechText=originalText;
        final int dialect=item.id;
        final boolean unlocked=startDictionariesIfUnlocked();
        final Future<?> startup;
        synchronized(dictionaryGuard) { startup=unlocked?dictionaryStartup:null; }
        // If unlock races this request after the credential check, the
        // device copy remains usable for this utterance.
        final BootDictionaries.Lease bootDictionaries=!unlocked?BootDictionaries.acquire(this):null;
        boolean submitted=false;
        try {
            if(callback.start(Catalog.RATES[rate],AudioFormat.ENCODING_PCM_16BIT,1)!=TextToSpeech.SUCCESS)
                { queue.cancel(); return; }
            worker.execute(() -> {
                boolean success=false;
                DictionaryStore.Lease dictionaries=null;
                try {
                    if(onlyLineBreaks(speechText)||(speechText.isEmpty()&&settings.ignoreSSML)) {
                        success=true;return;
                    }
                    if(!queue.isCancelled()) {
                        if(startup!=null)startup.get();
                        if(queue.isCancelled())return;
                        if(unlocked)dictionaries=DictionaryStore.acquire(this);
                        else if(preferences.getBoolean("dictionaryRequired",false)&&
                                (bootDictionaries==null||bootDictionaries.path==null))
                            throw new IllegalStateException("Direct Boot dictionary snapshot unavailable");
                        long handle=ensureContext();
                        if(handle!=0 && !queue.isCancelled()) {
                            String path=dictionaries!=null?dictionaries.path:
                                bootDictionaries!=null?bootDictionaries.path:null;
                            NativeEngine.dictionary(handle,path);
                            int voice=profile+1;
                            if(speechDictionary==null||!java.util.Objects.equals(path,speechDictionaryPath)||
                               dialect!=speechDictionaryLanguage||voice!=speechDictionaryVoice) {
                                speechDictionary=SpeechDictionary.load(path==null?null:new File(path),dialect,voice);
                                speechDictionaryPath=path;speechDictionaryLanguage=dialect;speechDictionaryVoice=voice;
                            }
                            SpeechDictionary.Result changed=speechDictionary.apply(speechText);
                            String prepared=NumberReading.prepare(changed.text,
                                (dialect>>16)==6 && settings.numberMode==NumberReading.AUTO
                                    ? NumberReading.AUTO : NumberReading.VALUE,
                                dialect,settings.digitThreshold,settings.tags,settings.smartSymbols);
                            if(!automatic) {
                                success=NativeEngine.synthesize(handle,dialect,controls,
                                    prepared.getBytes(StandardCharsets.UTF_8),queue,changed.matched);
                            } else {
                                // The dictionary already ran on the whole text;
                                // the guarded flag carries over to every segment.
                                int latin=AutoLanguage.latinDialect(dialect);
                                List<AutoLanguage.Segment> segments=
                                    AutoLanguage.segments(prepared,latin,dialect);
                                success=true;
                                // Even the first run can be a single character from prose.
                                boolean inContext=segments.size()>1;
                                for(int segmentIndex=0;segmentIndex<segments.size();++segmentIndex) {
                                    AutoLanguage.Segment segment=segments.get(segmentIndex);
                                    if(queue.isCancelled())break;
                                    if(segment.text.trim().isEmpty())continue;
                                    // Voice controls such as the acoustic clock
                                    // are per language, so recompute per segment.
                                    // A language switch is not a sentence end.
                                    // Keep punctuation pauses for the engine;
                                    // only shorten an open-ended segment tail.
                                    int[] segmentControls=settings.controls(
                                        request.getSpeechRate(),request.getPitch(),segment.dialect);
                                    if(segmentIndex<segments.size()-1&&segmentControls[9]==0&&
                                       !NumberReading.endsWithPausePunctuation(segment.text))
                                        segmentControls[9]=1;
                                    if(!NativeEngine.synthesize(handle,segment.dialect,
                                        segmentControls,segment.text.getBytes(StandardCharsets.UTF_8),
                                        queue,changed.matched,inContext))success=false;
                                }
                            }
                        }
                    }
                } catch(Throwable error) { Log.e("ReLoq","Synthesis failed",error); }
                finally {
                    try {
                        if(dictionaries!=null)dictionaries.close();
                        if(bootDictionaries!=null)bootDictionaries.close();
                    } finally {queue.finish(success);}
                }
            });
            submitted=true;
            VolumeGain limiter=settings.volumeGainDb>0?new VolumeGain(settings.volumeGainDb,Catalog.RATES[rate]):null;
            byte[] block;
            while((block=queue.read())!=null) {
                sendAudio(callback,queue,limiter==null?block:limiter.process(block));
            }
            if(limiter!=null&&!queue.isCancelled())sendAudio(callback,queue,limiter.finish());
            if(queue.hasFailed() && !queue.isCancelled()) callback.error(TextToSpeech.ERROR_SYNTHESIS);
        } catch(InterruptedException error) {
            Thread.currentThread().interrupt(); queue.cancel();
        } catch(RejectedExecutionException error) {
            queue.cancel(); callback.error(TextToSpeech.ERROR_SERVICE);
        } finally {
            if(!submitted&&bootDictionaries!=null)bootDictionaries.close();
        }
    }
    private void stopNative(PcmQueue queue) {
        synchronized(contextGuard) { if(context!=0) NativeEngine.stop(context,queue); }
    }
    @Override protected void onStop() {
        PcmQueue queue=active;
        if(queue!=null) queue.cancel();
        if(queue!=null) stopNative(queue);
    }
    @Override public void onDestroy() {
        onStop();
        final long detached;
        synchronized(contextGuard) { destroyed=true; detached=context; context=0; }
        synchronized(dictionaryGuard) {if(dictionariesStarted){DictionaryStore.stop();dictionariesStarted=false;}}
        worker.execute(() -> { if(detached!=0) NativeEngine.destroy(detached); });
        worker.shutdown();
        super.onDestroy();
    }
}
