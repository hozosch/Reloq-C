"""Exercise the real service across a locked/unlocked transition with host stubs.

The stubs refuse credential storage while locked and replace JNI with a PCM
producer. This checks service lifecycle and routing, not Android discovery,
native library loading or actual device playback.
"""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from codegen import generate
from verify_apk import verify_direct_boot_manifest

ROOT=Path(__file__).resolve().parents[1]
STUBS={
"org/reloq/tts/UpdateScheduler.java": """package org.reloq.tts;
final class UpdateScheduler { static void schedule(android.content.Context context) {} }""",
"android/content/SharedPreferences.java": """package android.content;
import java.util.Map;
public interface SharedPreferences {
 Map<String,?> getAll(); long getLong(String k,long d); int getInt(String k,int d); boolean getBoolean(String k,boolean d); String getString(String k,String d); Editor edit();
 interface Editor { Editor clear(); Editor remove(String k); Editor putLong(String k,long v); Editor putInt(String k,int v); Editor putBoolean(String k,boolean v); Editor putString(String k,String v); void apply(); boolean commit(); }
}""",
"android/content/Context.java": """package android.content;
import java.io.File; import java.nio.file.Files; import java.util.*; import android.os.UserManager;
public class Context {
 public static final int MODE_PRIVATE=0; public static final String USER_SERVICE="user";
 public static boolean locked; private final boolean device;
 public static final Memory ce=new Memory(),de=new Memory(),deDictionaries=new Memory(),diagnostics=new Memory();
 private static File ceFiles,deFiles;
 static {try{File root=Files.createTempDirectory("reloq-boot-test").toFile();
  ceFiles=new File(root,"ce");deFiles=new File(root,"de");ceFiles.mkdirs();deFiles.mkdirs();}
  catch(Exception e){throw new RuntimeException(e);}}
 public Context(){this(false);} private Context(boolean d){device=d;}
 public Object getSystemService(String n){return new UserManager();}
 public Context createDeviceProtectedStorageContext(){return new Context(true);}
 public SharedPreferences getSharedPreferences(String n,int m){
  if(!device&&locked)throw new AssertionError("credential preferences accessed before unlock");
  if(n.equals("tts-diagnostic-94"))return diagnostics;
  return device?(n.equals("speech-dictionaries")?deDictionaries:de):ce;
 }
 public File getFilesDir(){if(!device&&locked)throw new AssertionError("credential files before unlock");return device?deFiles:ceFiles;}
 public Context getApplicationContext(){return this;}
 public static class Memory implements SharedPreferences {
  public final Map<String,Object> data=new HashMap<>(); public Map<String,?> getAll(){return new HashMap<>(data);}
  public long getLong(String k,long d){return (Long)data.getOrDefault(k,d);}
  public int getInt(String k,int d){return (Integer)data.getOrDefault(k,d);}
  public boolean getBoolean(String k,boolean d){return (Boolean)data.getOrDefault(k,d);}
  public String getString(String k,String d){return (String)data.getOrDefault(k,d);}
  public Editor edit(){return new Editor(){Map<String,Object> v=new HashMap<>(); boolean clear;
   public Editor clear(){clear=true;return this;} public Editor putInt(String k,int x){v.put(k,x);return this;}
   public Editor putLong(String k,long x){v.put(k,x);return this;}
   public Editor putBoolean(String k,boolean x){v.put(k,x);return this;}
   public Editor putString(String k,String x){v.put(k,x);return this;} public Editor remove(String k){v.put(k,null);return this;}
   public void apply(){if(clear)data.clear();for(Map.Entry<String,Object> e:v.entrySet())if(e.getValue()==null)data.remove(e.getKey());else data.put(e.getKey(),e.getValue());}
   public boolean commit(){apply();return true;}};}
 }
}""",
"android/os/UserManager.java": """package android.os; public class UserManager {
 public boolean isUserUnlocked(){return !android.content.Context.locked;} }""",
"android/content/BroadcastReceiver.java": "package android.content; public abstract class BroadcastReceiver { public abstract void onReceive(Context c,Intent i); public PendingResult goAsync(){return new PendingResult();} public static class PendingResult { public void finish(){} } }",
"android/content/Intent.java": """package android.content; public class Intent {
 public static final String ACTION_MY_PACKAGE_REPLACED="android.intent.action.MY_PACKAGE_REPLACED";
 private String action; public Intent(String a){action=a;} public String getAction(){return action;} }""",
"android/media/AudioFormat.java": "package android.media; public class AudioFormat { public static final int ENCODING_PCM_16BIT=2; }",
"android/util/Log.java": "package android.util; public class Log { public static int e(String a,String b,Throwable c){return 0;} public static int w(String a,String b,Throwable c){return 0;} }",
"android/speech/tts/TextToSpeech.java": """package android.speech.tts; public class TextToSpeech {
 public static final int SUCCESS=0, ERROR=-1, ERROR_INVALID_REQUEST=-8, ERROR_SYNTHESIS=-3, ERROR_SERVICE=-4,
 LANG_NOT_SUPPORTED=-2, LANG_COUNTRY_AVAILABLE=1, LANG_AVAILABLE=0; }""",
"android/speech/tts/Voice.java": """package android.speech.tts; import java.util.*; public class Voice {
 public static final int QUALITY_NORMAL=300,LATENCY_VERY_LOW=100;
 public Voice(String n,Locale l,int q,int t,boolean net,Set<String> features){} }""",
"android/speech/tts/SynthesisRequest.java": """package android.speech.tts; public class SynthesisRequest {
 public static String voiceName,text,language="de",country="DE";
 public String getVoiceName(){return voiceName;} public String getLanguage(){return language;} public String getCountry(){return country;}
 public int getSpeechRate(){return 100;} public int getPitch(){return 100;} public CharSequence getCharSequenceText(){return text==null?"Test":text;} }""",
"android/speech/tts/SynthesisCallback.java": """package android.speech.tts; public class SynthesisCallback {
 public int rate,bytes,errors,done; public int start(int r,int f,int c){rate=r;return 0;} public int getMaxBufferSize(){return 2;}
 public int audioAvailable(byte[] b,int o,int n){bytes+=n;return 0;} public void error(int e){++errors;} public int done(){++done;return 0;} }""",
"android/speech/tts/TextToSpeechService.java": """package android.speech.tts; import java.util.List;
public abstract class TextToSpeechService extends android.content.Context {
 public void onCreate(){} public void onDestroy(){} public void onTaskRemoved(android.content.Intent i){} protected abstract String[] onGetLanguage();
 protected abstract int onIsLanguageAvailable(String a,String b,String c); protected abstract int onLoadLanguage(String a,String b,String c);
 public abstract List<Voice> onGetVoices(); public abstract int onIsValidVoiceName(String n); public abstract int onLoadVoice(String n);
 public abstract String onGetDefaultVoiceNameFor(String a,String b,String c); protected abstract void onSynthesizeText(SynthesisRequest r,SynthesisCallback c);
 protected abstract void onStop(); }""",
"org/reloq/tts/DictionaryStore.java": """package org.reloq.tts; import android.content.Context;
final class DictionaryStore { static int starts,stops,acquires,closes;static java.util.concurrent.Executor WORK=Runnable::run;
 static java.util.concurrent.CompletableFuture<Void> startup=java.util.concurrent.CompletableFuture.completedFuture(null);
 static void syncBoot(Context c) throws Exception {BootDictionaries.publish(c,BootDictionaries.prepare(c,Context.ce.getString("dictionarySnapshot",null)));}
 static java.util.concurrent.Future<?> start(Context c){if(Context.locked)throw new AssertionError();++starts;try{syncBoot(c);}catch(Exception e){throw new RuntimeException(e);}return startup;}
 static java.util.concurrent.Future<?> retryStartup(Context c){return startup;}
 static void stop(){++stops;} static Lease acquire(Context c){if(Context.locked)throw new AssertionError();++acquires;return new Lease(Context.ce.getString("dictionarySnapshot",null));}
 static class Lease { final String path;Lease(String p){path=p;} void close(){++closes;} } }""",
"org/reloq/tts/NativeEngine.java": """package org.reloq.tts;
final class NativeEngine { static int created,synthesized,blocks=1;static int[] controls;static String path,text;static boolean guarded;
 static final java.util.List<int[]> controlsList=new java.util.ArrayList<>();
 static final java.util.List<Integer> dialects=new java.util.ArrayList<>();
 static final java.util.List<String> texts=new java.util.ArrayList<>();
 static long create(){++created;return 42;} static void dictionary(long c,String p){path=p;}
 static String filterSSML(String text){return text.replace("<speak>","").replace("</speak>","");}
 static final java.util.List<Boolean> contexts=new java.util.ArrayList<>();
 static boolean synthesize(long c,int d,int[] v,byte[] t,Object sink,boolean g){
  return synthesize(c,d,v,t,sink,g,false);}
 static boolean synthesize(long c,int d,int[] v,byte[] t,Object sink,boolean g,boolean split){
  contexts.add(split);++synthesized;controls=v;
  text=new String(t,java.nio.charset.StandardCharsets.UTF_8);guarded=g;
  if(!(sink instanceof PcmQueue))return true;
  dialects.add(d);texts.add(text);
  controlsList.add(v);
  int count=blocks;
  for(int i=0;i<count;++i)if(!((PcmQueue)sink).write(new byte[]{1,2,3,4}))return false;
  return true;}
 static void stop(long c,PcmQueue q){} static void destroy(long c){} }""",
"org/reloq/tts/DirectBootTest.java": """package org.reloq.tts;
import android.content.*;import android.speech.tts.*;import java.io.*;import java.nio.file.*;import java.util.concurrent.*;
public class DirectBootTest {
 static void check(boolean b){if(!b)throw new AssertionError();}
 static void speak(ReLoqService s,int expectedBytes){SynthesisCallback c=new SynthesisCallback();s.onSynthesizeText(new SynthesisRequest(),c);
  check(c.errors==0&&c.done==1&&c.bytes==expectedBytes&&c.rate==16000);}
 static void speak(ReLoqService s){speak(s,4);}
 public static void main(String[] x) throws Exception {
  Context.ce.data.put("profile",5);Context.ce.data.put("language",1);Context.ce.data.put("androidVoice",false);
  Context.ce.data.put("rate",2);Context.ce.data.put("androidPitch",false);Context.ce.data.put("voice.5.pitch",48);
  Context.ce.data.put("wordSegmentation",true);Context.ce.data.put("camelCase",true);
  Context.ce.data.put("ignoreSSML",true);
  Context.ce.data.put("dictionarySources","private URI");
  File first=new File(new Context().getFilesDir(),"dictionaries/snapshots/"+"a".repeat(64));check(first.mkdirs());
  Files.writeString(new File(first,"DEUmain.dic").toPath(),"Apfel\\tApfelwort\\n");
  Files.writeString(new File(first,".reloq-context-origin").toPath(),"RELOQ-CONTEXT-1\\nC=1\\nP=ENU:MA\\n");
  Files.writeString(new File(first,"nvda-000-00040000-6.nvda").toPath(),"Test\\tErfolg\\t0\\t2\\n");
  Context.ce.data.put("dictionarySnapshot",first.getAbsolutePath());
  new UpgradeReceiver().onReceive(new Context(),new Intent(Intent.ACTION_MY_PACKAGE_REPLACED));
  check(!Context.de.data.containsKey("dictionarySources"));
  Context.locked=true;BootPreferences.refresh(new Context());
  ReLoqService s=new ReLoqService();s.onCreate();
  check(Boolean.TRUE.equals(Context.de.data.get("ignoreSSML")));
  SynthesisRequest.text="<speak>Test</speak>";
  check(s.onGetDefaultVoiceNameFor("de","DE","").endsWith("-Sandy"));speak(s);
  check(NativeEngine.created==1&&NativeEngine.synthesized==1&&NativeEngine.path!=null&&NativeEngine.controls[2]==48);
  check(NativeEngine.text.equals("Erfolg")&&NativeEngine.guarded);
  SynthesisRequest.text=null;
  check(NativeEngine.controls[40]==1&&NativeEngine.controls[41]==1);
  check(Files.readString(new File(NativeEngine.path,"DEUmain.dic").toPath()).contains("Apfelwort"));
  check(Files.readString(new File(NativeEngine.path,".reloq-context-origin").toPath()).contains("P=ENU:MA"));
  check(DictionaryStore.starts==0&&DictionaryStore.acquires==0);
  Context.locked=false;Context.ce.data.put("voice.5.pitch",62);
  Context.ce.data.put("voice.5.pitchHertz",151);Context.ce.data.put("voice.5.pitchHertzMode",true);
  File second=new File(new Context().getFilesDir(),"dictionaries/snapshots/"+"b".repeat(64));check(second.mkdirs());
  Files.writeString(new File(second,"DEUmain.dic").toPath(),"Birne\\tBirnenwort\\nTokenX\\tbei\\n");
  BootDictionaries.Lease old=BootDictionaries.acquire(new Context());String oldPath=old.path;
  BootDictionaries.Lease another=BootDictionaries.acquire(new Context());
  String prepared=BootDictionaries.prepare(new Context(),second.getAbsolutePath());another.close();
  File preparedFile=new File(new Context().createDeviceProtectedStorageContext().getFilesDir(),"speech-dictionaries/"+prepared+"/ready");
  check(preparedFile.isFile());BootDictionaries.publish(new Context(),prepared);
  check(new File(oldPath).isDirectory());old.close();check(!new File(oldPath).exists());
  Context.ce.data.put("dictionarySnapshot",second.getAbsolutePath());
  DictionaryStore.startup=new CompletableFuture<>();
  CountDownLatch entered=new CountDownLatch(1);
  FutureTask<Void> firstSpeech=new FutureTask<>(() -> {entered.countDown();speak(s);return null;});
  new Thread(firstSpeech).start();check(entered.await(2,TimeUnit.SECONDS));
  Thread.sleep(100);check(NativeEngine.synthesized==1&&DictionaryStore.acquires==0);
  DictionaryStore.startup.complete(null);firstSpeech.get(3,TimeUnit.SECONDS);
  check(NativeEngine.created==1&&NativeEngine.synthesized==2&&NativeEngine.controls[2]==1151);
  check(NativeEngine.text.equals("Test")&&!NativeEngine.guarded);
  check(second.getAbsolutePath().equals(NativeEngine.path));
  check(DictionaryStore.starts==1&&DictionaryStore.acquires==1&&DictionaryStore.closes==1);
  check(Context.de.data.get("voice.5.pitch").equals(62)&&Context.de.data.get("voice.5.pitchHertz").equals(151));s.onDestroy();check(DictionaryStore.stops==1);
  Context.locked=true;
  new UpgradeReceiver().onReceive(new Context(),new Intent(Intent.ACTION_MY_PACKAGE_REPLACED));
  ReLoqService next=new ReLoqService();next.onCreate();speak(next);
  check(NativeEngine.created==2&&NativeEngine.controls[2]==1151&&NativeEngine.path!=null);
  check(Files.readString(new File(NativeEngine.path,"DEUmain.dic").toPath()).contains("Birnenwort"));
  check(DictionaryStore.starts==1&&DictionaryStore.acquires==1);next.onDestroy();check(DictionaryStore.stops==1);
  Context.deDictionaries.data.put("active","f".repeat(64));
  ReLoqService missing=new ReLoqService();missing.onCreate();
  int beforeMissing=NativeEngine.synthesized;SynthesisCallback unavailable=new SynthesisCallback();
  missing.onSynthesizeText(new SynthesisRequest(),unavailable);
  check(unavailable.errors==1&&unavailable.done==1&&unavailable.bytes==0&&NativeEngine.synthesized==beforeMissing);
  missing.onDestroy();
  Context.locked=false;Context.ce.data.remove("dictionarySnapshot");Context.ce.data.remove("dictionarySources");
  BootPreferences.refresh(new Context());DictionaryStore.syncBoot(new Context());
  Context.locked=true;ReLoqService disabled=new ReLoqService();disabled.onCreate();speak(disabled);
  check(NativeEngine.path==null);disabled.onDestroy();
  Context.locked=false;Context.ce.data.put("dictionarySnapshot",second.getAbsolutePath());DictionaryStore.syncBoot(new Context());
  Context.locked=true;BootDictionaries.Lease nativeCopy=BootDictionaries.acquire(new Context());
  check(nativeCopy.path!=null);System.out.println("BOOT_SNAPSHOT\\t"+nativeCopy.path);
  // An upgrade must interpret the stored 2.5.2 value as Automatic even
  // though the Catalan entry now occupies that position in the spinner.
  Context.de.data.put("language",16);
  Context.de.data.put("androidVoice",false);
  SynthesisRequest.voiceName=AutoLanguage.voice(0);
  SynthesisRequest.text="正在接收ai响应";
  NativeEngine.controlsList.clear();
  int beforeAutomatic=NativeEngine.synthesized;
  ReLoqService automatic=new ReLoqService();automatic.onCreate();
  try {speak(automatic,12);
   check(NativeEngine.synthesized-beforeAutomatic==3);
   check(NativeEngine.controlsList.size()==3);
   check(NativeEngine.controlsList.get(0)[9]==1&&NativeEngine.controlsList.get(1)[9]==1);
   check(NativeEngine.controlsList.get(2)[9]==0);}
  finally {automatic.onDestroy();}
  Context.de.data.put("autoBase",2);
  SynthesisRequest.text="2";
  NativeEngine.dialects.clear();NativeEngine.texts.clear();
  ReLoqService englishNumber=new ReLoqService();englishNumber.onCreate();
  try {speak(englishNumber,4);
   check(NativeEngine.dialects.equals(java.util.Arrays.asList(0x10001)));
   check(NativeEngine.texts.equals(java.util.Arrays.asList("2")));}
  finally {englishNumber.onDestroy();}
  SynthesisRequest.text="这是一段没有标点的中文内容";
  ReLoqService chineseWithOtherBase=new ReLoqService();chineseWithOtherBase.onCreate();
  try {
   for(int base=0;base<Catalog.LANGUAGES.length;++base) {
    Context.de.data.put("autoBase",base);
    int before=NativeEngine.synthesized;
    NativeEngine.dialects.clear();NativeEngine.texts.clear();
    speak(chineseWithOtherBase,4);
    check(NativeEngine.synthesized-before==1);
    int selectedBase=Catalog.LANGUAGES[base].id;
    int expected=selectedBase==0x80000||selectedBase==0x60001?selectedBase:0x60000;
    check(NativeEngine.dialects.equals(java.util.Arrays.asList(expected)));
    check(NativeEngine.texts.equals(java.util.Arrays.asList(SynthesisRequest.text)));
   }
  } finally {chineseWithOtherBase.onDestroy();}
  // A system auto voice must not override a manually selected app language.
  Context.de.data.put("language",1);
  SynthesisRequest.text="Hallo世界";
  NativeEngine.dialects.clear();
  ReLoqService manuallySelected=new ReLoqService();manuallySelected.onCreate();
  try {speak(manuallySelected,4);
   check(NativeEngine.dialects.equals(java.util.Arrays.asList(0x40000)));}
  finally {manuallySelected.onDestroy();}
  // Check a separate selection of Catalan while the device is locked.
  Context.de.data.put("language",17);
  SynthesisRequest.text="Bon dia";
  NativeEngine.dialects.clear();
  ReLoqService catalan=new ReLoqService();catalan.onCreate();
  try {speak(catalan,4);
   check(NativeEngine.dialects.equals(java.util.Arrays.asList(0x140000)));}
  finally {catalan.onDestroy();}
  // An automatic voice selected by the Android client still uses the user's base language.
  Context.de.data.put("androidVoice",true);
  Context.de.data.put("autoBase",10);
  SynthesisRequest.text="2";
  NativeEngine.dialects.clear();
  ReLoqService systemAuto=new ReLoqService();systemAuto.onCreate();
  try {speak(systemAuto,4);
   check(NativeEngine.dialects.equals(java.util.Arrays.asList(0x80000)));}
  finally {systemAuto.onDestroy();}
  Context.de.data.put("androidVoice",false);
  Context.de.data.put("language",AutoLanguage.toPreference(AutoLanguage.INDEX));
  Context.de.data.put("autoBase",0);
  SynthesisRequest.text="你好A你好B你好";
  NativeEngine.controlsList.clear();
  NativeEngine.contexts.clear();
  ReLoqService alternating=new ReLoqService();alternating.onCreate();
  try {speak(alternating,20);
   check(NativeEngine.controlsList.size()==5);
   check(NativeEngine.contexts.equals(java.util.Collections.nCopies(5,true)));
   for(int i=0;i<4;++i)check(NativeEngine.controlsList.get(i)[9]==1);
   check(NativeEngine.controlsList.get(4)[9]==0);
   NativeEngine.contexts.clear();
   SynthesisRequest.text=",";speak(alternating);
   check(NativeEngine.contexts.equals(java.util.Arrays.asList(false))&&NativeEngine.text.equals(","));
   SynthesisRequest.text="\\n";speak(alternating,0);
   check(NativeEngine.contexts.size()==1);}
  finally {alternating.onDestroy();}
  SynthesisRequest.text="你好@世界";
  NativeEngine.dialects.clear();NativeEngine.texts.clear();
  ReLoqService atSymbol=new ReLoqService();atSymbol.onCreate();
  try {speak(atSymbol,12);
   check(NativeEngine.dialects.equals(java.util.Arrays.asList(0x60000,0x10000,0x60000)));
   check(NativeEngine.texts.get(1).trim().equals("at"));
   check(NativeEngine.texts.get(0).contains("你好")&&NativeEngine.texts.get(2).contains("世界"));}
  finally {atSymbol.onDestroy();}
  SynthesisRequest.text="Sample: Reading `@` in automatic language mode converts it to `at` for the English engine.\\n\\nThe package is ready for another test.";
  NativeEngine.dialects.clear();NativeEngine.texts.clear();NativeEngine.controlsList.clear();
  ReLoqService chat=new ReLoqService();chat.onCreate();
  try {
   SynthesisCallback callback=new SynthesisCallback();
   chat.onSynthesizeText(new SynthesisRequest(),callback);
   String spoken=String.join("",NativeEngine.texts);
   check(callback.errors==0&&callback.done==1&&callback.bytes>0);
   check(spoken.indexOf('`')<0&&spoken.indexOf(92)<0&&spoken.endsWith("test."));
   check(spoken.contains("for the English engine.\\n\\nThe package"));
   check(NativeEngine.dialects.size()==1 && NativeEngine.dialects.get(0)==0x10000);
  check(NativeEngine.controlsList.get(0)[9]==0);
  } finally {chat.onDestroy();}
  SynthesisRequest.text="你好"+(char)92+"世界";
  NativeEngine.dialects.clear();NativeEngine.texts.clear();
  ReLoqService slash=new ReLoqService();slash.onCreate();
  try {speak(slash,4);
   check(NativeEngine.dialects.equals(java.util.Arrays.asList(0x60000)));
   check(NativeEngine.texts.get(0).contains("反斜杠"));}
  finally {slash.onDestroy();}
  Context.locked=true;Context.de.data.put("androidVoice",false);Context.de.data.put("language",1);
  Context.de.data.put("smartSymbols",true);Context.de.data.put("volumeGainDb",6);
  SynthesisRequest.text="**";NativeEngine.texts.clear();
  ReLoqService filtered=new ReLoqService();filtered.onCreate();
  try {
   speak(filtered,4);check(NativeEngine.text.equals("**")&&NativeEngine.controls[43]==1);
   SynthesisRequest.text=",,";speak(filtered);check(NativeEngine.text.equals(",,")&&NativeEngine.controls[43]==1);
   SynthesisRequest.text="Hallo,, Welt!!!";speak(filtered);check(NativeEngine.text.equals(SynthesisRequest.text));
   int calls=NativeEngine.synthesized;
   for(String br:new String[]{"\\n","\\r","\\r\\n"," \\n\\t","\\u0085","\\u2028","\\u2029","<speak>\\n</speak>"}) {
    SynthesisRequest.text=br;speak(filtered,0);check(NativeEngine.synthesized==calls);
   }
   for(String single:new String[]{",","!","A"," ","\\t","Erste Zeile\\nZweite Zeile"}) {
    SynthesisRequest.text=single;speak(filtered);check(NativeEngine.text.equals(single));
   }
  }
  finally {filtered.onDestroy();}
  check(Context.diagnostics.data.isEmpty());
  Context.locked=false;
  Context.ce.data.clear();
  Context.ce.data.put("androidVoice",true);
  Context.ce.data.put("rate",2);
  SynthesisRequest.text="PRIVATE TEST TEXT";
  SynthesisRequest.voiceName=null;
  ReLoqService router=new ReLoqService();router.onCreate();
  TtsTrace.begin(router);
  try {
   check(Catalog.find("en_US","").id==0x10000);
   check(Catalog.find("eng-GBR",null).id==0x10001);
   check(Catalog.find("zh-Hant-TW","").id==0x60001);
   check(Catalog.find("en-GB","USA").id==0x10000);
   check(Catalog.find("en-","")==null&&Catalog.find("en-private","")==null);
   check(router.onLoadLanguage("en-GB","","")>=0);
   SynthesisRequest.language="";SynthesisRequest.country="";speak(router);
   check(NativeEngine.dialects.get(NativeEngine.dialects.size()-1)==0x10001);
   SynthesisRequest.language="hi-IN";
   SynthesisCallback unsupported=new SynthesisCallback();
   router.onSynthesizeText(new SynthesisRequest(),unsupported);
   check(unsupported.errors==1&&unsupported.done==1&&unsupported.bytes==0);
   SynthesisRequest.language="eng_USA";speak(router);
   check(NativeEngine.dialects.get(NativeEngine.dialects.size()-1)==0x10000);
   SynthesisRequest.voiceName="de-DE-Reed";speak(router);
   check(NativeEngine.dialects.get(NativeEngine.dialects.size()-1)==0x40000);
   SynthesisRequest.voiceName=null;
   // More than the queue capacity: a disappearing consumer used to
   // strand the worker, preventing every later request from starting.
   NativeEngine.blocks=64;
   SynthesisCallback lost=new SynthesisCallback(){
    public int audioAvailable(byte[] b,int o,int n){throw new IllegalStateException("private exception");}
   };
   router.onSynthesizeText(new SynthesisRequest(),lost);
   check(lost.errors==1&&lost.done==1);
   SynthesisCallback rejected=new SynthesisCallback(){
    public int audioAvailable(byte[] b,int o,int n){return TextToSpeech.ERROR;}
   };
   router.onSynthesizeText(new SynthesisRequest(),rejected);
   check(rejected.done==1);
   SynthesisCallback stop=new SynthesisCallback(){
    public int audioAvailable(byte[] b,int o,int n){router.onStop();return TextToSpeech.ERROR;}
   };
   router.onSynthesizeText(new SynthesisRequest(),stop);
   check(stop.done==1);
   NativeEngine.blocks=1;
   SynthesisCallback failedStart=new SynthesisCallback(){
    public int start(int r,int f,int c){return TextToSpeech.ERROR;}
   };
   router.onSynthesizeText(new SynthesisRequest(),failedStart);
   check(failedStart.done==1&&failedStart.bytes==0);
   router.onTaskRemoved(new Intent("removed"));speak(router);
   String report=TtsTrace.stop(router);
   check(report.contains("REQUEST_EXCEPTION=1")&&report.contains("INVALID_REQUEST=1")&&
         report.contains("AUDIO_ACCEPTED=4")&&report.contains("TASK_REMOVED=1"));
   check(!report.contains("PRIVATE")&&!report.contains("private")&&!report.contains("eng_USA"));
   speak(router);check(report.equals(TtsTrace.stop(router)));
   TtsTrace.begin(router);
   long start=TtsTrace.startTime(router);
   for(int i=0;i<80;i++)TtsTrace.record(Context.diagnostics,TtsTrace.Event.REQUEST,start+i);
   TtsTrace.record(Context.diagnostics,TtsTrace.Event.REQUEST,start+300000);
   check(TtsTrace.stop(router).contains("REQUEST=80")&&Context.diagnostics.data.size()<40);
   TtsTrace.clear(router);check(Context.diagnostics.data.isEmpty());
  } finally {router.onDestroy();}
  ReLoqService rebound=new ReLoqService();rebound.onCreate();
  try {speak(rebound);} finally {rebound.onDestroy();}
  System.out.println("Direct Boot service: locked PCM and active dictionaries, no credential access, unlock, migration, replacement, routing, callback failures, restart and diagnostics passed");
 } }"""
}

def java_tool(java_home,name):
    path=java_home/"bin"/name
    if os.name=="nt" and not path.exists():
        path=path.with_suffix(".exe")
    return path

def main():
    p=argparse.ArgumentParser();p.add_argument("--java-home",type=Path,required=True)
    p.add_argument("--library",type=Path);args=p.parse_args()
    manifest=ET.parse(ROOT/"android/AndroidManifest.xml").getroot()
    a="{http://schemas.android.com/apk/res/android}"
    service=manifest.find("application/service")
    assert service is not None and service.get(a+"name")==".ReLoqService"
    assert service.get(a+"directBootAware")=="true" and service.get(a+"exported")=="true"
    activity=next(node for node in manifest.findall("application/activity")
                  if node.get(a+"name")==".VoiceDataActivity")
    assert activity.get(a+"directBootAware")=="true", "Voice data checks unavailable before unlock"
    assert activity.get(a+"exported")=="true"
    assert {node.get(a+"name") for node in activity.findall("intent-filter/action")}=={
        "android.speech.tts.engine."+action for action in
        ("CHECK_TTS_DATA","GET_SAMPLE_TEXT","INSTALL_TTS_DATA")}
    assert [node.get(a+"name") for node in manifest.findall("uses-permission")]==[
        "android.permission.INTERNET", "android.permission.ACCESS_NETWORK_STATE",
        "android.permission.RECEIVE_BOOT_COMPLETED", "android.permission.POST_NOTIFICATIONS",
        "android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS"]
    for namespace,value in (("android","(type 0x12)0xffffffff"),
                            ("http://schemas.android.com/apk/res/android","true")):
        tree=(f"    E: service (line=9)\n      A: {namespace}:name=\".ReLoqService\"\n"
              f"      A: {namespace}:directBootAware(0x01010505)={value}\n      E: intent-filter (line=10)\n")
        data_tree=(f"    E: activity (line=20)\n      A: {namespace}:name=\".VoiceDataActivity\"\n"
                   f"      A: {namespace}:directBootAware(0x01010505)={value}\n      E: intent-filter (line=21)\n")
        for invalid in (tree, tree+data_tree.replace(value,"false")):
            try:verify_direct_boot_manifest(invalid)
            except ValueError:pass
            else:raise AssertionError("Missing/disabled Direct Boot data entry accepted")
        tree+=data_tree
        verify_direct_boot_manifest(tree)
    try:verify_direct_boot_manifest(tree.replace("=true","=false"))
    except ValueError:pass
    else:raise AssertionError("Disabled Direct Boot unexpectedly accepted")
    with tempfile.TemporaryDirectory() as temporary:
        build=Path(temporary);generate(build/"generated")
        for path,content in STUBS.items():
            target=build/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(content)
        folder=ROOT/"android/java/org/reloq/tts"
        sources=[folder/(name+".java") for name in ("Catalog","VoiceSettings","AutoLanguage","NumberReading","Preferences","BootPreferences",
            "DictionaryData","SpeechDictionary","BootDictionaries","UpgradeReceiver","PcmQueue","VolumeGain","TtsTrace","ReLoqService")]
        sources+=list(build.rglob("*.java"))
        subprocess.run([str(java_tool(args.java_home,"javac")),"-encoding","UTF-8","-d",str(build),*map(str,sources)],check=True)
        try:
            result=subprocess.run([str(java_tool(args.java_home,"java")),"-Djava.io.tmpdir="+str(build),"-cp",str(build),
                "org.reloq.tts.DirectBootTest"],check=True,timeout=30,capture_output=True,text=True)
        except subprocess.CalledProcessError as error:
            print(error.stdout,end="");print(error.stderr,end="");raise
        lines=result.stdout.splitlines();print(lines[-1])
        snapshot=Path(next(line.split("\t",1)[1] for line in lines if line.startswith("BOOT_SNAPSHOT\t")))
        assert build in snapshot.parents and "de" in snapshot.parts
        if args.library:
            sys.path.insert(0,str(ROOT/"nvda"))
            from _reloq_eci_direct import DirectEciEngine
            engine=DirectEciEngine(args.library.resolve(),dialect=0x40000,encoding="utf8",native_voice=True)
            try:
                engine.set_dictionary_path(snapshot)
                def capture(text):
                    chunks=[];assert engine.speak([text],chunks.append,lambda index:None)
                    return b"".join(chunks)
                assert capture("TokenX.")==capture("bei.")
            finally:engine.close()
            print("Copied Direct Boot dictionary: actual native pronunciation matches the enabled entry")

if __name__=="__main__":main()
