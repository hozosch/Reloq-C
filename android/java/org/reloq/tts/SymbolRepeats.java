package org.reloq.tts;

/** Optional count announcements for consecutive identical symbols/emoji. */
final class SymbolRepeats {
    interface Names {
        boolean isEmoji(int cp);
        boolean isDefaultEmoji(int cp);
        String symbolName(int cp,int dialect);
    }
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
    // Make this decision once for the entire request, before inserting any
    // spoken labels or routing different scripts to their language engines.
    private static boolean symbolsOnly(String text) {
        for(int at=0;at<text.length();) {
            int cp=text.codePointAt(at),end=unitEnd(text,at);
            if(!Character.isWhitespace(cp)&&!Character.isSpaceChar(cp)&&!symbol(cp)
                &&!(cp>='0'&&cp<='9'&&text.charAt(end-1)=='\u20e3'))return false;
            at=end;
        }
        return true;
    }

    // Having a Unicode name does not mean the voice says it in prose.
    // In particular, keep pauses, quotes, dashes, brackets and silent
    // decorations in the native grammar, including non-ASCII punctuation.
    private static boolean namedInText(int cp,int dialect) {
        switch(dialect>>16) {
        case 8: return "$&*+/=@".indexOf(cp)>=0;
        case 10: return "#$%&*+/=@_~".indexOf(cp)>=0;
        case 6: case 0x12:
            if(cp=='<'||cp=='>')return true;
            break;
        }
        return "#$%&*+/=@\\^_|~".indexOf(cp)>=0 || Character.getType(cp)==Character.CURRENCY_SYMBOL;
    }

    static String prepare(String text,int dialect,boolean symbols,boolean emoji,Names names) {
        if(text==null||text.isEmpty()||(!symbols&&!emoji))return text;
        boolean standalone=symbolsOnly(text);
        StringBuilder out=new StringBuilder(text.length());
        for(int at=0;at<text.length();) {
            if(text.charAt(at)=='`') {
                // Dictionary phonemes and explicit spelling are opaque.
                if(text.startsWith("`[",at)) {
                    int close=text.indexOf(']',at+2);
                    if(close<0)return out.append(text,at,text.length()).toString();
                    out.append(text,at,close+1);at=close+1;continue;
                }
                if(text.startsWith("`ts1",at)||text.startsWith("`ts2",at)) {
                    int close=text.indexOf("`ts0",at+4);
                    if(close<0)return out.append(text,at,text.length()).toString();
                    out.append(text,at,close+4);at=close+4;continue;
                }
            }
            int cp=text.codePointAt(at),end=unitEnd(text,at);
            String unit=text.substring(at,end);
            if(cp<128&&!symbol(cp)&&unit.indexOf('\u20e3')<0){out.append(unit);at=end;continue;}
            int count=1,next=end;
            while(next<text.length()) {
                int probe=next;
                while(probe<text.length()&&(text.charAt(probe)==' '||text.charAt(probe)=='\t'))++probe;
                if(probe>=text.length()||!text.startsWith(unit,probe)||unitEnd(text,probe)!=probe+unit.length())break;
                ++count;next=probe+unit.length();
            }
            if(count<2){out.append(unit);at=end;continue;}
            boolean keycap=unit.indexOf('\u20e3')>=0;
            boolean textStyle=unit.indexOf('\ufe0e')>=0;
            boolean isEmoji=keycap||(!textStyle&&cp>127&&names.isEmoji(cp));
            boolean presented=isEmoji&&(keycap||unit.indexOf('\ufe0f')>=0||
                unit.indexOf('\u200d')>=0||names.isDefaultEmoji(cp));
            String label=null;
            if(isEmoji&&!presented&&Character.getType(cp)==Character.OTHER_PUNCTUATION)
                isEmoji=false;
            if(isEmoji) {
                if(emoji&&presented)label=unit;
                else if(emoji&&standalone)label=names.symbolName(cp,dialect);
            } else if(symbols&&symbol(cp)&&(standalone||namedInText(cp,dialect))) {
                // Keep URI scheme delimiters for the downstream URL reader.
                if(!(cp=='/'&&at>0&&text.charAt(at-1)==':'))label=names.symbolName(cp,dialect);
            }
            if(label==null||label.isEmpty())out.append(text,at,next);
            else out.append(' ').append(count).append(' ').append(label).append(' ');
            at=next;
        }
        return out.toString();
    }
}
