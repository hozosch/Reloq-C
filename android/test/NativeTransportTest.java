package org.reloq.tts;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.*;

/** Exercise the real JNI bridge/core in RAM on a host JVM. */
public final class NativeTransportTest {
    private static final ExecutorService worker=Executors.newSingleThreadExecutor();
    private static long context;
    private static String dictionary;
    private static String render(int dialect,int profile,String text) throws Exception {
        return render(dialect,new VoiceSettings(profile),text);
    }
    private static String render(int dialect,VoiceSettings settings,String text) throws Exception {
        return render(dialect,settings,text,100);
    }
    private static String render(int dialect,VoiceSettings settings,String text,int pitch) throws Exception {
        PcmQueue queue=new PcmQueue(4);
        int[] controls=settings.controls(100,pitch,dialect);
        Future<?> producer=worker.submit(() -> {
            boolean ok=NativeEngine.synthesize(context,dialect,controls,
                text.getBytes(StandardCharsets.UTF_8),queue);
            queue.finish(ok);
        });
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        byte[] block;int bytes=0;
        while((block=queue.read())!=null) { digest.update(block);bytes+=block.length; }
        producer.get(10,TimeUnit.SECONDS);
        if(bytes==0 || queue.hasFailed()) throw new AssertionError("Empty or failed JNI output: "+dialect);
        StringBuilder hash=new StringBuilder();for(byte b:digest.digest()) hash.append(String.format("%02x",b&255));
        StringBuilder parameters=new StringBuilder();for(int n:controls){if(parameters.length()!=0)parameters.append(',');parameters.append(n);}
        System.out.println(dialect+"\t"+parameters+"\t"+bytes+"\t"+hash+"\t"+(dictionary==null?"-":dictionary)+"\t"+text);
        return bytes+":"+hash;
    }
    private static void dictionary(String path) throws Exception {
        worker.submit(() -> NativeEngine.dictionary(context,path)).get(10,TimeUnit.SECONDS);dictionary=path;
    }
    private static int bytesFor(String text,boolean split) throws Exception {
        PcmQueue queue=new PcmQueue(4);
        int[] controls=new VoiceSettings(0).controls(100,100,0x40000);
        Future<?> producer=worker.submit(() -> queue.finish(NativeEngine.synthesize(
            context,0x40000,controls,text.getBytes(StandardCharsets.UTF_8),queue,false,split)));
        int bytes=0;
        byte[] block;
        while((block=queue.read())!=null)bytes+=block.length;
        producer.get(10,TimeUnit.SECONDS);
        if(queue.hasFailed())throw new AssertionError("Failed single-character synthesis");
        return bytes;
    }
    private static void checkMobileFeedback() throws Exception {
        VoiceSettings marks=new VoiceSettings(0);
        String sentence="Hallo! Test @ Ende.";
        String originalPunctuation=render(0x40000,marks,sentence);
        marks.readPunctuation=true;marks.punctuationLevel=4;marks.customPunctuation="!@";
        String both=render(0x40000,marks,sentence);
        marks.customPunctuation="!";
        if(both.equals(render(0x40000,marks,sentence)))throw new AssertionError("Custom mark was not cleared");
        marks.readPunctuation=false;
        if(!originalPunctuation.equals(render(0x40000,marks,sentence)))throw new AssertionError("Punctuation off changed");
        VoiceSettings system=new VoiceSettings(0),manual=new VoiceSettings(0);
        manual.androidPitch=false;
        String sample="Eins von zehn.";
        for(int[] pair:new int[][]{{80,58},{95,59},{100,65},{120,78}}) {
            manual.manualPitch=pair[1];
            if(!render(0x40000,system,sample,pair[0]).equals(render(0x40000,manual,sample)))
                throw new AssertionError("Reed pitch at "+pair[0]+"%");
        }
        system.readEmoji=false;system.smartEmoji=true;
        if(!render(0x40000,system,"Hallo😀😀Welt").equals(render(0x40000,system,"Hallo Welt")))
            throw new AssertionError("Disabled emoji should preserve word boundaries");
        system.pauses=3;system.rate=2; // 16 kHz, mono 16-bit PCM
        String automatic=render(0x40000,system,"Eins, zwei. Drei!");
        system.pauses=0;
        if(!automatic.equals(render(0x40000,system,"Eins, zwei. Drei!")))
            throw new AssertionError("All automatic pauses must match Never");
        system.pauses=3;
        // System 100% uses ECI 55. The native duration clock at that
        // speed is 92%, while 50 is the reference for millisecond fields.
        for(int[] example:new int[][]{{55,4600},{50,5000},{95,2050}}) {
            system.androidRate=example[0]==55;
            system.speedWpmMode=false;
            system.manualSpeed=example[0];
            system.pauseMs[4]=0;
            int original=Integer.parseInt(render(0x40000,system,"Eins, zwei.").split(":")[0]);
            system.pauseMs[4]=5000;
            int extended=Integer.parseInt(render(0x40000,system,"Eins, zwei.").split(":")[0]);
            if(extended-original!=example[1]*32)throw new AssertionError("Custom comma duration");
        }
        system.androidRate=true;
        if(!render(0x10000,system,"(555) 555-5555").equals(render(0x10000,system,"555-555-5555")))
            throw new AssertionError("Leading area code");
    }
    private static void checkSymbols() throws Exception {
        VoiceSettings count=new VoiceSettings(0);
        count.numberMode=1;
        if(!render(0x40000,count,"12345").equals(render(0x40000,0,"1 2 3 4 5")) ||
           !render(0x40000,count,"12.345,67 €").equals(render(0x40000,0,"12.345,67 €")))
            throw new AssertionError("Digit threshold or currency");
        count.numberMode=2;
        if(!render(0x40000,count,"Bestellnummer 123456").equals(render(0x40000,0,"Bestellnummer 1 2 3 4 5 6")))
            throw new AssertionError("Automatic identifier");
        count.numberMode=0;
        count.smartSymbols=true;
        if(!render(0x40000,count,",,").equals(render(0x40000,0,"2 Komma"))||
           !render(0x10000,count,"!!!").equals(render(0x10000,0,"3 exclamation mark")))
            throw new AssertionError("Wrong standalone symbol label");
        count.smartEmoji=true;
        for(String sample:new String[]{"😀","👩🏽‍💻","🇩🇪","1️⃣"}) {
            if(!render(0x10000,count,sample+sample).equals(render(0x10000,0,"2 "+sample)))
                throw new AssertionError("Wrong emoji count: "+sample);
        }
        for(String sentence:new String[]{"Hallo,, Welt!!!","Wie bitte???","Ja... Nein!","Text — — Ende.","Test !!Test","Test...Test"})
            if(!render(0x40000,count,sentence).equals(render(0x40000,0,sentence)))
                throw new AssertionError("Unexpected prosody change: "+sentence);
        if(render(0x40000,count,"Test!!Test").equals(render(0x40000,0,"Test!!Test"))||
           render(0x40000,count,"Test (,,) Test").equals(render(0x40000,0,"Test (,,) Test")))
            throw new AssertionError("Spoken marks were not counted");
        for(String text:new String[]{",","\n","⚭"}) {
            if(bytesFor(text,false)==0||bytesFor(text,true)!=0||bytesFor(text,false)==0)
                throw new AssertionError("Single-character context leaked: "+text);
        }
        if(bytesFor("😀",true)==0)throw new AssertionError("Missing embedded emoji");
    }
    public static void main(String[] arguments) throws Exception {
        try {
            context=worker.submit(() -> NativeEngine.create()).get(10,TimeUnit.SECONDS);
            if(context==0) throw new AssertionError("Context creation failed");
            checkSymbols();
            checkMobileFeedback();
            String call="Incoming voice call from <say-as interpret-as='telephone'>Rahul Tomar</say-as>";
            if(!NativeEngine.filterSSML(call).equals("Incoming voice call from Rahul Tomar") ||
               !NativeEngine.filterSSML("<speak>☎️ 東京 😀</speak>").equals("☎️ 東京 😀") ||
               !NativeEngine.filterSSML("<break/>").isEmpty() ||
               !NativeEngine.filterSSML("a < b && c > d").equals("a < b && c > d"))
                throw new AssertionError("Literal SSML filter");
            for(Catalog.Language language:Catalog.LANGUAGES) render(language.id,0,language.sample);
            for(Catalog.Language language:Catalog.LANGUAGES)for(int rate:new int[]{1,6}) {
                VoiceSettings emoji=new VoiceSettings(0);emoji.rate=rate;
                render(language.id,emoji,"😀 👩🏽‍💻 🇩🇪 1️⃣");
            }
            for(int profile=0;profile<8;++profile) render(0x10000,profile,"This is Eloquence and NVDA, with 504 and 4004.");
            for(int dialect:new int[]{0x60000,0x60001,0xa0000,0x80000})
                render(dialect,0,"Müller café naïve. 📞");
            PcmQueue cancelled=new PcmQueue(1);
            StringBuilder longText=new StringBuilder();
            for(int i=0;i<80;++i) longText.append("This is a long speech test with numbers 504 and 4004. ");
            Future<Boolean> producer=worker.submit(() -> NativeEngine.synthesize(context,0x10000,
                Catalog.controls(0,100,100,1,0),longText.toString().getBytes(StandardCharsets.UTF_8),cancelled));
            if(cancelled.read()==null) throw new AssertionError("Missing pre-cancel output");
            // An old request's delayed stop must not cancel a newer queue.
            NativeEngine.stop(context,new PcmQueue(1));
            for(int i=0;i<4;++i)
                if(cancelled.read()==null) throw new AssertionError("Stale stop cancelled current output");
            cancelled.cancel();NativeEngine.stop(context,cancelled);
            if(producer.get(5,TimeUnit.SECONDS)) throw new AssertionError("Cancelled output succeeded");
            render(0x10000,0,"Speech after cancellation.");
            VoiceSettings pitchOption=new VoiceSettings(0);
            String pitchText="A longer sentence with several different words continues to its natural end.";
            String ordinaryPitch=render(0x10000,pitchOption,pitchText);
            pitchOption.pitchDeclination=4;
            String smoothPitch=render(0x10000,pitchOption,pitchText);
            pitchOption.pitchDeclination=100;
            if(ordinaryPitch.equals(smoothPitch)||!ordinaryPitch.equals(render(0x10000,pitchOption,pitchText)))
                throw new AssertionError("Pitch decline option was not applied and restored");
            VoiceSettings custom=new VoiceSettings(0);
            custom.androidRate=false;custom.speedWpmMode=true;custom.manualWpm=280;custom.androidPitch=false;custom.manualPitch=43;
            custom.inflection=65;custom.volume=80;custom.head=22;custom.gender=1;custom.roughness=12;custom.breathiness=60;
            custom.rate=6;custom.pauses=2;custom.tags=true;
            render(0x10000,custom,"This is `vb70 a test `vb43 with 504 and 4004.");
            render(0x40000,custom,"Dies ist eine Sprachprobe mit Eloquence.");
            render(0x10000,0,"Defaults after customized speech.");
            VoiceSettings hertz=new VoiceSettings(0);hertz.androidPitch=false;hertz.pitchHertzMode=true;
            hertz.pitchHertz=151;hertz.inflection=0;hertz.rate=3;
            render(0x40000,hertz,"Hallo Welt.");render(0x10000,hertz,"Hello world.");
            hertz.pitchHertz=302;render(0x40000,hertz,"Hallo Welt.");
            hertz.pitchHertzMode=false;hertz.manualPitch=65;render(0x40000,hertz,"Hallo Welt.");
            custom.abbreviations=false;custom.prediction=true;
            render(0x10000,custom,"Dr. Smith works at St. James with Mrs. Jones.");
            render(0x40000,custom,"Der Doktor sagt dass wir heute mit dem Zug nach Berlin fahren.");
            VoiceSettings question=new VoiceSettings(0);question.originalQuestions=true;
            render(0x10000,question,"What would you like to do?");
            render(0x40000,question,"Was möchtest du machen?");
            VoiceSettings mellow=new VoiceSettings(0);mellow.rate=6;mellow.mellowMode=true;
            render(0x40000,mellow,"Eine weiche Stimme zum Vergleichen.");
            VoiceSettings timing=new VoiceSettings(0);timing.setOriginalClock(0x10000,true);timing.rate=6;
            render(0x10000,timing,"adictive drums");render(0x40000,timing,"Die Stimme klingt ruhig.");
            timing.setOriginalClock(0x10000,false);render(0x10000,timing,"adictive drums");
            render(0x20000,timing,"Esta es una prueba.");
            render(0x120000,timing,"Αυτή είναι μια δοκιμή.");
            for(int dialect:new int[]{0x10000,0x10001}) {
                VoiceSettings names=new VoiceSettings(0);
                String text="Jayson and Peterson live in Tilton. Coleman meets Petersen.";
                String normal=render(dialect,names,text);
                names.wordSegmentation=true;names.camelCase=true;
                if(!normal.equals(render(dialect,names,text)))
                    throw new AssertionError("Name pronunciation changed in Android JNI: "+dialect);
            }
            VoiceSettings eq=new VoiceSettings(0);eq.eqEnabled=true;eq.eqPreset=1;
            eq.eqFilters[0]=new int[]{1,777,6,50};eq.eqFilters[1]=new int[]{1,3000,-4,150};
            render(0x40000,eq,"Eine Stimme mit Equalizer.");render(0x10000,eq,"Equalizer test.");
            eq.eqEnabled=false;render(0x40000,eq,"Eine Stimme mit Equalizer.");
            dictionary(arguments[0]);render(0x10000,0,"This is cancellationtoken.");
            render(0x40000,0,"Ich bin TokenX dir.");
            render(0x130000,0,"Esta ye TokenX.");
            render(0x140000,0,"La lluna i TokenX.");
            dictionary(arguments[1]);render(0x10000,0,"This is cancellationtoken.");
            render(0x130000,0,"Esta ye TokenX.");
            render(0x140000,0,"La lluna i TokenX.");
            dictionary(null);render(0x10000,0,"This is cancellationtoken.");
        } finally {
            worker.submit(() -> NativeEngine.destroy(context)).get(10,TimeUnit.SECONDS);
            worker.shutdown();
        }
    }
}
