package org.reloq.tts;

/** Optional count announcements for consecutive identical symbols/emoji. */
final class SymbolRepeats {
    interface Names { boolean isEmoji(int cp); String symbolName(int cp,int dialect); }
    private SymbolRepeats() {}
    private static boolean regional(int cp){return cp>=0x1f1e6&&cp<=0x1f1ff;}
    private static boolean extend(int cp) {
        int type=Character.getType(cp);
        return cp==0xfe0e||cp==0xfe0f||cp==0x20e3||
            (cp>=0x1f3fb&&cp<=0x1f3ff)||(cp>=0xe0020&&cp<=0xe007f)||
            type==Character.NON_SPACING_MARK||type==Character.COMBINING_SPACING_MARK;
    }
    private static int unitEnd(String text,int at) {
        int cp=text.codePointAt(at),end=at+Character.charCount(cp);
        if(regional(cp)&&end<text.length()&&regional(text.codePointAt(end)))
            end+=Character.charCount(text.codePointAt(end));
        while(end<text.length()) {
            int next=text.codePointAt(end);
            if(extend(next)){end+=Character.charCount(next);continue;}
            if(next==0x200d) {
                int joined=end+1;
                if(joined>=text.length())break;
                end=joined+Character.charCount(text.codePointAt(joined));continue;
            }
            break;
        }
        return end;
    }
    private static boolean symbol(int cp) {
        if(cp=='`'||Character.isLetterOrDigit(cp)||Character.isWhitespace(cp))return false;
        int kind=Character.getType(cp);
        return kind==Character.MATH_SYMBOL||kind==Character.CURRENCY_SYMBOL||
            kind==Character.MODIFIER_SYMBOL||kind==Character.OTHER_SYMBOL||
            kind==Character.CONNECTOR_PUNCTUATION||kind==Character.DASH_PUNCTUATION||
            kind==Character.START_PUNCTUATION||kind==Character.END_PUNCTUATION||
            kind==Character.INITIAL_QUOTE_PUNCTUATION||kind==Character.FINAL_QUOTE_PUNCTUATION||
            kind==Character.OTHER_PUNCTUATION;
    }
    private static String times(int dialect) {
        switch(dialect>>16) {
        case 4:return "mal";
        case 2:case 0x13:return "veces";
        case 3:return "fois";
        case 5:return "volte";
        case 6:return "次";
        case 7:return "vezes";
        case 8:return "回";
        case 9:return "kertaa";
        case 10:return "번";
        case 0x12:return "φορές";
        default:return "times";
        }
    }
    static String prepare(String text,int dialect,boolean symbols,boolean emoji,Names names) {
        if(text==null||text.isEmpty()||(!symbols&&!emoji))return text;
        StringBuilder out=new StringBuilder(text.length());
        for(int at=0;at<text.length();) {
            // Phonetic annotations are opaque: their punctuation is not text.
            if(text.charAt(at)=='`'&&at+1<text.length()&&text.charAt(at+1)=='[') {
                int close=text.indexOf(']',at+2);
                if(close>=0) {out.append(text,at,close+1);at=close+1;continue;}
            }
            int cp=text.codePointAt(at),end=unitEnd(text,at);
            String unit=text.substring(at,end);
            boolean keycap=unit.indexOf('\u20e3')>=0;
            boolean isEmoji=keycap||(cp>127&&names.isEmoji(cp));
            boolean enabled=isEmoji?emoji:symbols&&symbol(cp);
            if(!enabled){out.append(unit);at=end;continue;}
            int count=1,next=end;
            while(next<text.length()) {
                int probe=next;
                while(probe<text.length()&&(text.charAt(probe)==' '||text.charAt(probe)=='\t'))++probe;
                if(probe>=text.length()||!text.startsWith(unit,probe)||unitEnd(text,probe)!=probe+unit.length())break;
                ++count;next=probe+unit.length();
            }
            if(count<2){out.append(unit);at=end;continue;}
            String label=isEmoji?unit:names.symbolName(cp,dialect);
            if(label==null||label.isEmpty()){out.append(unit);at=end;continue;}
            out.append(' ').append(count).append(' ').append(times(dialect)).append(' ').append(label).append(' ');
            at=next;
        }
        return out.toString();
    }
}
