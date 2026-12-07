package org.reloq.tts;

import java.io.*;
import java.util.*;

public final class SettingsBackupTest {
    private static void require(boolean value,String what){if(!value)throw new AssertionError(what);}
    public static void main(String[] args) throws Exception {
        Map<String,Object> before=new HashMap<>();
        before.put("volumeGainDb",6);before.put("numberDigitThreshold",13);before.put("smartEmoji",true);
        before.put("voice.7.head",32);before.put("eqFilter.3.gain",-4);
        before.put("dictionarySources","private URI");before.put("dictionarySnapshot","/old/path");
        ByteArrayOutputStream data=new ByteArrayOutputStream();SettingsBackup.write(before,data);
        Map<String,Object> after=SettingsBackup.read(new ByteArrayInputStream(data.toByteArray()));
        require(after.size()==5&&after.get("volumeGainDb").equals(6)&&after.get("voice.7.head").equals(32),"round trip");
        require(!after.containsKey("dictionarySources")&&!after.containsKey("dictionarySnapshot"),"no device-specific paths");
        for(String invalid:new String[]{"format=bad\n","format=reloq-settings-1\n",
                "format=reloq-settings-1\nsetting.volumeGainDb=not-a-number\n",
                "format=reloq-settings-1\nsetting.smartEmoji=maybe\n"}) {
            try{SettingsBackup.read(new ByteArrayInputStream(invalid.getBytes("UTF-8")));throw new AssertionError("accepted invalid data");}
            catch(IOException expected){}
        }
        try{SettingsBackup.read(new ByteArrayInputStream(new byte[65537]));throw new AssertionError("accepted oversized data");}
        catch(IOException expected){}
        System.out.println("SettingsBackup: validation, portable fields and round trip passed");
    }
}
