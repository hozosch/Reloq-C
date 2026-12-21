package org.reloq.tts;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.os.Build;
import android.widget.Toast;
import java.util.Locale;

/** Temporary UI for the issue 94 candidate. No automatic sharing. */
final class TtsTraceDialog {
    private static final boolean DE="de".equals(Locale.getDefault().getLanguage());
    private static String label(String en,String de) {return DE?de:en;}
    static String title() {return label("Speech diagnostics","Sprachdiagnose");}

    static void show(Activity a) {
        new AlertDialog.Builder(a).setTitle(title())
            .setMessage(label("Record speech service events for up to five minutes. No text or audio is stored. Starting replaces the previous local report. Nothing is sent automatically.",
                "Bis zu fünf Minuten lang Ereignisse des Sprachdienstes erfassen. Texte und Audio werden nicht gespeichert. Start ersetzt den letzten lokalen Bericht. Es wird nichts automatisch gesendet."))
            .setPositiveButton(label("Start","Starten"),(d,w)->{
                TtsTrace.begin(a);
                Toast.makeText(a,label("Recording for five minutes","Aufzeichnung für fünf Minuten gestartet"),Toast.LENGTH_LONG).show();
            })
            .setNeutralButton(label("Stop and show report","Anhalten und Bericht anzeigen"),(d,w)->report(a))
            .setNegativeButton(label("Delete report","Bericht löschen"),(d,w)->{
                TtsTrace.clear(a);
                Toast.makeText(a,label("Report deleted","Bericht gelöscht"),Toast.LENGTH_SHORT).show();
            }).show();
    }

    private static void report(Activity a) {
        String data=TtsTrace.stop(a);
        if(data.isEmpty()) {
            Toast.makeText(a,label("No report available","Kein Bericht vorhanden"),Toast.LENGTH_LONG).show();
            return;
        }
        String report=data+"\nAPI="+Build.VERSION.SDK_INT+
            (Build.VERSION.SDK_INT>=30?ExitReasons.read(a,TtsTrace.startTime(a)):"");
        new AlertDialog.Builder(a).setTitle(title()).setMessage(report)
            .setPositiveButton(label("Copy report","Bericht kopieren"),(d,w)->{
                ClipboardManager clipboard=a.getSystemService(ClipboardManager.class);
                if(clipboard!=null)clipboard.setPrimaryClip(ClipData.newPlainText(title(),report));
            }).setNegativeButton(android.R.string.cancel,null).show();
    }

    private static final class ExitReasons {
        static String read(Activity a,long start) {
            try {
                ActivityManager manager=a.getSystemService(ActivityManager.class);
                if(manager==null)return "";
                StringBuilder result=new StringBuilder();
                for(android.app.ApplicationExitInfo info:manager.getHistoricalProcessExitReasons(a.getPackageName(),0,5)) {
                    long elapsed=info.getTimestamp()-start;
                    if(elapsed>=0&&elapsed<TtsTrace.WINDOW*1000L)
                        result.append("\nPROCESS_EXIT ").append(elapsed/1000).append("s reason=").append(info.getReason());
                }
                return result.toString();
            } catch(RuntimeException ignored) {return "\nExit history unavailable";}
        }
    }
}
