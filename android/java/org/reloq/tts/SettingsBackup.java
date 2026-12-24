package org.reloq.tts;

import java.io.*;
import java.util.*;

/** Portable voice/output settings only; dictionary files and URI grants are separate. */
final class SettingsBackup {
    private static final Set<String> BOOLS=new HashSet<>(Arrays.asList(
        "androidVoice","androidRate","androidPitch","rateBoost","speedWpmMode",
        "abbreviations","prediction","originalQuestions","reducedPitchDeclination",
        "mellowMode","originalAcousticClock","eqEnabled","tags","ignoreSSML","wordSegmentation",
        "camelCase","volumeGain","smartSymbols","readPunctuation","readEmoji","nativePauseDefaults","smartEmoji","automaticUpdates"));
    private static final Set<String> INTS=new HashSet<>(Arrays.asList(
        "language","autoBase","profile","numberMode","numberDigitThreshold","punctuationLevel","volumeGainDb",
        "manualWpm","manualSpeed","rate","pauses","eqPreset","eqLow","eqMid","eqHigh",
        "acousticClockMask","pitchDeclination"));
    private SettingsBackup() {}
    static int type(String key) {
        if(key.equals("customPunctuation"))return 3;
        if(BOOLS.contains(key))return 1;
        if(INTS.contains(key)||key.matches("pauseMs\\.[0-9]"))return 2;
        if(key.matches("eqFilter\\.[0-4]\\.enabled")||key.matches("voice\\.[0-7]\\.pitchHertzMode"))return 1;
        if(key.matches("eqFilter\\.[0-4]\\.(frequency|gain|width)")||
           key.matches("voice\\.[0-7]\\.(pitch|pitchHertz|gender|head|inflection|roughness|breathiness|volume)"))return 2;
        return 0;
    }
    static void write(Map<String,?> values,OutputStream output) throws IOException {
        Properties file=new Properties();file.setProperty("format","reloq-settings-1");
        for(Map.Entry<String,?> entry:values.entrySet()) {
            int kind=type(entry.getKey());Object value=entry.getValue();
            if((kind==1&&value instanceof Boolean)||(kind==2&&value instanceof Integer)||(kind==3&&value instanceof String))
                file.setProperty("setting."+entry.getKey(),value.toString());
        }
        file.store(output,"ReLoq C settings; dictionary files are not included");
    }
    static Map<String,Object> read(InputStream input) throws IOException {
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] buffer=new byte[4096];int n;
        while((n=input.read(buffer))!=-1) {
            if(bytes.size()+n>65536)throw new IOException("Settings file is too large");
            bytes.write(buffer,0,n);
        }
        Properties file=new Properties();
        try{file.load(new ByteArrayInputStream(bytes.toByteArray()));}
        catch(IllegalArgumentException error){throw new IOException("Invalid settings",error);}
        if(!"reloq-settings-1".equals(file.getProperty("format")))throw new IOException("Unknown settings format");
        Map<String,Object> result=new HashMap<>();
        for(String property:file.stringPropertyNames()) {
            if(!property.startsWith("setting."))continue;
            String key=property.substring(8),value=file.getProperty(property);int kind=type(key);
            if(kind==0)continue;
            if(kind==3) {
                result.put(key,VoiceSettings.punctuationText(value));
            } else if(kind==1) {
                if(!value.equals("true")&&!value.equals("false"))throw new IOException("Invalid boolean");
                result.put(key,Boolean.valueOf(value));
            } else {
                try{result.put(key,Integer.valueOf(value));}
                catch(NumberFormatException error){throw new IOException("Invalid integer",error);}
            }
        }
        if(result.isEmpty())throw new IOException("No supported settings");
        return result;
    }
}
