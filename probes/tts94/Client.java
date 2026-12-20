package org.reloq.probe;

import android.app.Activity;
import android.os.Bundle;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;
import android.util.Log;
import java.io.File;
import java.io.FileInputStream;
import java.util.Locale;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

/** Separate Android UID and signing identity. No access to ReLoq internals. */
public class Client extends Activity {
    private static final String TAG="ReLoqProbe";
    private final LinkedBlockingQueue<String> results=new LinkedBlockingQueue<>();
    private TextToSpeech tts;

    private void connect() throws Exception {
        LinkedBlockingQueue<Integer> init=new LinkedBlockingQueue<>();
        runOnUiThread(() -> tts=new TextToSpeech(this,init::offer,"org.reloq.tts"));
        if(!Integer.valueOf(TextToSpeech.SUCCESS).equals(init.poll(45,TimeUnit.SECONDS)))
            throw new AssertionError("Engine initialization");
        tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            public void onStart(String id) {}
            public void onDone(String id) {results.offer(id);}
            public void onError(String id) {results.offer("error "+id);}
        });
        // Verify the actual engine, including fallback by Android.
        boolean found=false;
        for(Voice v:tts.getVoices())if("en-US-Reed".equals(v.getName()))found=true;
        if(!found)throw new AssertionError("Missing ReLoq voice");
    }

    private void check(String id,Locale locale) throws Exception {
        if(tts.setLanguage(locale)<0)throw new AssertionError("Locale "+locale);
        File file=new File(getFilesDir(),id+".wav");
        if(tts.synthesizeToFile("Hello, this is a speech test.",new Bundle(),file,id)!=TextToSpeech.SUCCESS)
            throw new AssertionError("Submission "+id);
        String result=results.poll(30,TimeUnit.SECONDS);
        if(!id.equals(result))throw new AssertionError(id+" result "+result);
        int nonzero=0;
        try(FileInputStream in=new FileInputStream(file)) {
            byte[] buf=new byte[4096];
            if(in.skip(44)!=44)throw new AssertionError("Short header");
            int n;
            while((n=in.read(buf))>0)for(int i=0;i<n;++i)if(buf[i]!=0)++nonzero;
        }
        if(nonzero<512)throw new AssertionError("Silent output "+id);
        Log.i(TAG,id+" bytes="+file.length()+" nonzero="+nonzero);
        file.delete();
    }

    private void run() {
        try {
            connect();
            check("cold",Locale.US);
            check("regional",new Locale("en","IN"));
            tts.speak("Word ".repeat(400),TextToSpeech.QUEUE_FLUSH,null,"cancel");
            Thread.sleep(100);
            tts.stop();
            Thread.sleep(200);
            results.clear();
            check("afterStop",Locale.UK);
            Log.i(TAG,"READY");
            File resume=new File(getFilesDir(),"resume");
            for(int i=0;i<120&&!resume.exists();i++)Thread.sleep(1000);
            if(!resume.exists())throw new AssertionError("Missing resume signal");
            check("sameConnection",Locale.US);
            tts.shutdown();
            Thread.sleep(1000);
            connect();
            check("newConnection",Locale.GERMANY);
            Log.i(TAG,"PASSED");
        } catch(Throwable t) {Log.e(TAG,"FAILED",t);}
        finally {if(tts!=null)tts.shutdown();}
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if(state==null)new Thread(this::run).start();
    }
}
