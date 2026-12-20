package org.reloq.tts;

import android.content.Context;
import android.content.SharedPreferences;

/** Opt-in test build diagnostics. Only fixed event codes, counts and relative times. */
final class TtsTrace {
    enum Event {
        SERVICE_CREATED, SERVICE_DESTROYED, TASK_REMOVED, SETTINGS_OPENED, SETTINGS_CLOSED,
        UNSUPPORTED_LOCALE, UNKNOWN_VOICE, REQUEST, PREVIOUS_LANGUAGE, INVALID_REQUEST,
        STARTED, START_REJECTED, DICTIONARIES_READY, AUDIO_ACCEPTED, EMPTY, AUDIO_REJECTED,
        STOP, SYNTHESIS_ERROR, REQUEST_EXCEPTION, CALLBACK_EXCEPTION, DONE_REJECTED
    }
    private static final String FILE="tts-diagnostic-94";
    static final int WINDOW=300;
    private static final int LIMIT=32;
    private static volatile boolean inactive;
    private TtsTrace() {}

    private static SharedPreferences file(Context c) {
        return c.getSharedPreferences(FILE,Context.MODE_PRIVATE);
    }
    static synchronized void begin(Context c) {
        file(c).edit().clear().putLong("start",System.currentTimeMillis()).apply();
        inactive=false;
    }
    static synchronized void clear(Context c) {
        inactive=true;
        file(c).edit().clear().apply();
    }
    static void note(Context c,Event event) {
        if(inactive)return;
        try {
            if(BootPreferences.unlocked(c))record(file(c),event,System.currentTimeMillis());
        } catch(RuntimeException ignored) {
            // Diagnostics must never stop speech.
        }
    }
    static synchronized void record(SharedPreferences p,Event event,long now) {
        long start=p.getLong("start",0);
        if(start==0||p.getBoolean("stopped",false)||now<start||now-start>=WINDOW*1000L) {
            inactive=true;
            return;
        }
        int n=p.getInt("count",0);
        p.edit().putInt(event.name(),p.getInt(event.name(),0)+1)
            .putString("e"+(n%LIMIT),((now-start)/1000)+"s "+event.name())
            .putInt("count",n+1).apply();
    }
    static synchronized long startTime(Context c) {return file(c).getLong("start",0);}
    static synchronized String stop(Context c) {
        inactive=true;
        SharedPreferences p=file(c);
        if(p.getLong("start",0)==0)return "";
        p.edit().putBoolean("stopped",true).apply();
        StringBuilder text=new StringBuilder("ReLoq 2.6.3-dev94");
        for(Event e:Event.values()) {
            int value=p.getInt(e.name(),0);
            if(value>0||e==Event.REQUEST||e==Event.AUDIO_ACCEPTED)
                text.append('\n').append(e.name()).append('=').append(value);
        }
        int count=p.getInt("count",0);
        text.append("\nRecent events");
        for(int i=Math.max(0,count-LIMIT);i<count;++i)
            text.append('\n').append(p.getString("e"+(i%LIMIT),""));
        return text.toString();
    }
}
