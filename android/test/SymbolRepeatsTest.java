package org.reloq.tts;

public final class SymbolRepeatsTest {
    private static final SymbolRepeats.Names NAMES=new SymbolRepeats.Names() {
        public boolean isEmoji(int cp){return cp>=0x1f000||cp==0x2764||cp==0x203c;}
        public boolean isDefaultEmoji(int cp){return cp>=0x1f000;}
        public String symbolName(int cp,int dialect){
            if(cp=='*')return "Stern";
            if(cp=='!')return dialect==0x10000?"exclamation mark":"Ausrufezeichen";
            if(cp==',')return "Komma";
            if(cp==0x2606)return null;
            return "Zeichen";
        }
    };
    private static String prepare(String text,boolean symbols,boolean emoji) {
        return SymbolRepeats.prepare(text,0x40000,symbols,emoji,NAMES).trim().replaceAll(" +"," ");
    }
    private static void same(String actual,String expected) {
        if(!actual.equals(expected))throw new AssertionError(actual+" != "+expected);
    }
    public static void main(String[] args) {
        same(prepare("**",true,false),"2 Stern");
        same(prepare("! ! !",true,false),"3 Ausrufezeichen");
        same(prepare("😀😀",false,true),"2 😀");
        same(prepare("👩🏽‍💻👩🏽‍💻",false,true),"2 👩🏽‍💻");
        same(prepare("🇩🇪🇩🇪",false,true),"2 🇩🇪");
        same(prepare("1️⃣1️⃣",false,true),"2 1️⃣");
        same(prepare("👩🏽‍💻👩🏻‍💻",false,true),"👩🏽‍💻👩🏻‍💻");
        same(prepare("aa 11 ** 😀😀",false,false),"aa 11 ** 😀😀");
        same(prepare("aa 11 ** 😀😀",true,false),"aa 11 2 Stern 😀😀");
        same(prepare(",,",true,false),"2 Komma");
        same(prepare("   , ,  ",true,false),"2 Komma");
        same(prepare(",, !!!",true,false),"2 Komma 3 Ausrufezeichen");
        same(prepare("☆☆",true,false),"☆☆");
        same(prepare("Wirklich??? Ja!!!",true,true),"Wirklich??? Ja!!!");
        same(prepare("Hallo **, Test... 😀😀!",true,true),"Hallo 2 Stern , Test... 2 😀 !");
        same(prepare("!!! Achtung",true,true),"!!! Achtung");
        same(prepare("Text,, weiter",true,true),"Text,, weiter");
        same(prepare("42!!!",true,true),"42!!!");
        same(prepare("Text ‼‼",true,true),"Text ‼‼");
        same(prepare("Text ❤️❤️",true,true),"Text 2 ❤️");
        same(prepare("Text ❤︎❤︎",true,true),"Text ❤︎❤︎");
        same(prepare("1️⃣1️⃣ !!!",true,true),"2 1️⃣ 3 Ausrufezeichen");
        same(prepare("https://example.org",true,true),"https://example.org");
        same(prepare("`ts2 ** 😀😀 `ts0 Test",true,true),"`ts2 ** 😀😀 `ts0 Test");
        same(SymbolRepeats.prepare("!!!",0x10000,true,false,NAMES).trim(),"3 exclamation mark");
        for(Catalog.Language language:Catalog.LANGUAGES) {
            same(SymbolRepeats.prepare("😀😀",language.id,false,true,NAMES).trim(),"2 😀");
            for(String mark:new String[]{",",".","!","?",":",";","。","、","？","！","，","：","；",
                "…","—","–","-","(",")","[","]","“","”","'","•","‼","؛","؟"}) {
                String sentence="Text "+mark+mark+"  "+mark+" Text";
                same(SymbolRepeats.prepare(sentence,language.id,true,true,NAMES),sentence);
            }
        }
        same(prepare("`[.1a!!] !!",true,false),"`[.1a!!] !!");
        System.out.println("SymbolRepeats: symbol/emoji and grapheme cases passed");
    }
}
