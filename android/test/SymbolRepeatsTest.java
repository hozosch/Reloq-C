package org.reloq.tts;

public final class SymbolRepeatsTest {
    private static final SymbolRepeats.Names NAMES=new SymbolRepeats.Names() {
        public boolean isEmoji(int cp){return cp>=0x1f000;}
        public String symbolName(int cp,int dialect){return cp=='*'?"Stern":cp=='!'?"Ausrufezeichen":null;}
    };
    private static String prepare(String text,boolean symbols,boolean emoji) {
        return SymbolRepeats.prepare(text,0x40000,symbols,emoji,NAMES).trim().replaceAll(" +"," ");
    }
    private static void same(String actual,String expected) {
        if(!actual.equals(expected))throw new AssertionError(actual+" != "+expected);
    }
    public static void main(String[] args) {
        same(prepare("**",true,false),"2 mal Stern");
        same(prepare("! ! !",true,false),"3 mal Ausrufezeichen");
        same(prepare("😀😀",false,true),"2 mal 😀");
        same(prepare("👩🏽‍💻👩🏽‍💻",false,true),"2 mal 👩🏽‍💻");
        same(prepare("🇩🇪🇩🇪",false,true),"2 mal 🇩🇪");
        same(prepare("1️⃣1️⃣",false,true),"2 mal 1️⃣");
        same(prepare("👩🏽‍💻👩🏻‍💻",false,true),"👩🏽‍💻👩🏻‍💻");
        same(prepare("aa 11 ** 😀😀",false,false),"aa 11 ** 😀😀");
        same(prepare("aa 11 ** 😀😀",true,false),"aa 11 2 mal Stern 😀😀");
        same(prepare("??",true,false),"??");
        same(prepare("`[.1a!!] !!",true,false),"`[.1a!!] 2 mal Ausrufezeichen");
        System.out.println("SymbolRepeats: symbol/emoji and grapheme cases passed");
    }
}
