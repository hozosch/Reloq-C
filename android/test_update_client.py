"""Exercise Android release selection with the real client and host JSON stubs."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
STUBS = {
    'org/json/JSONException.java': '''package org.json; public class JSONException extends Exception {}''',
    'org/json/JSONObject.java': '''package org.json; import java.util.*; public class JSONObject {
      private final Map<String,Object> values=new HashMap<>();
      public JSONObject put(String name,Object value){values.put(name,value);return this;}
      public boolean isNull(String name){return !values.containsKey(name)||values.get(name)==null;}
      public boolean optBoolean(String name){return Boolean.TRUE.equals(values.get(name));}
      public String optString(String name){return optString(name,"");}
      public String optString(String name,String fallback){Object value=values.get(name);return value==null?fallback:value.toString();}
      public long optLong(String name){Object value=values.get(name);return value instanceof Number?((Number)value).longValue():0;}
      public JSONArray optJSONArray(String name){Object value=values.get(name);return value instanceof JSONArray?(JSONArray)value:null;} }''',
    'org/json/JSONArray.java': '''package org.json; import java.util.*; public class JSONArray {
      private final List<JSONObject> values=new ArrayList<>();public JSONArray(){}
      public JSONArray(String text) throws JSONException {throw new JSONException();}
      public JSONArray put(JSONObject value){values.add(value);return this;}public int length(){return values.size();}
      public JSONObject getJSONObject(int index) throws JSONException {return values.get(index);} }''',
    'org/reloq/tts/BuildData.java': '''package org.reloq.tts; final class BuildData {static final String PACKAGE_ARCH="arm64";}''',
    'org/reloq/tts/ClientTest.java': '''package org.reloq.tts; import org.json.*;
      public class ClientTest {
        static JSONObject release(String version,String body,boolean draft,boolean pre) {
          String name="reloq-c-android-arm64-"+version+".apk";
          JSONObject asset=new JSONObject().put("name",name).put("browser_download_url",
            "https://github.com/hozosch/Reloq-C/releases/download/v"+version+"/"+name)
            .put("size",1234).put("digest","sha256:"+"a".repeat(64));
          return new JSONObject().put("draft",draft).put("prerelease",pre).put("body",body)
            .put("assets",new JSONArray().put(asset));
        }
        public static void main(String[] args) throws Exception {
          String marker="<!-- ReLoq-C build:1700000001 -->";
          JSONArray feed=new JSONArray().put(release("1.4.0","# ReLoq C 1.4.0\\nLatest.\\n"+marker,false,false))
            .put(release("1.3.2","Earlier.",false,false)).put(release("1.3.1","Installed.",false,false))
            .put(release("1.5.0","Draft.",true,false)).put(release("1.6.0","Preview.",false,true));
          UpdateData.Package best=UpdateClient.select(feed,11030001,0,"arm64");
          if(best==null||!best.version.equals("1.4.0")||!best.releaseNotes.contains("Latest.")||
             !best.releaseNotes.contains("Earlier.")||best.releaseNotes.contains("Installed.")||
             best.releaseNotes.contains("Draft.")||best.releaseNotes.contains("Preview.")||
             best.releaseNotes.contains("ReLoq-C build:"))throw new AssertionError("Release selection");
          if(UpdateClient.select(feed,11030001,0,"x86_64")!=null)throw new AssertionError("Wrong architecture");
          UpdateData.Package empty=UpdateClient.select(new JSONArray().put(release("1.4.0",null,false,false)),11030001,0,"arm64");
          if(empty==null||!empty.releaseNotes.isEmpty())throw new AssertionError("Missing notes");
          System.out.println("Android update client: release ordering, history, missing notes and architecture passed");
        }
      }''',
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--java-home', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='reloq-update-client-') as tmp:
        root = Path(tmp)
        for path, content in STUBS.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding='utf8')
        actual = ROOT / 'android/java/org/reloq/tts'
        sources = list(root.rglob('*.java')) + [actual / 'UpdateData.java', actual / 'UpdateClient.java']
        subprocess.run([str(args.java_home / 'bin/javac'), '-encoding', 'UTF-8', '-d', str(root),
                        *map(str, sources)], check=True)
        subprocess.run([str(args.java_home / 'bin/java'), '-cp', str(root), 'org.reloq.tts.ClientTest'],
                       check=True, timeout=30)


if __name__ == '__main__':
    main()
