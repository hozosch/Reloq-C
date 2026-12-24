package org.reloq.tts;

/** Settings copied for one request; usable in host tests without Android. */
final class VoiceSettings {
    boolean androidRate=true,androidPitch=true,rateBoost=false,tags=false,ignoreSSML=false,abbreviations=true,prediction=false,originalQuestions=false,mellowMode=false;
    boolean readPunctuation;
    int punctuationLevel;
    String customPunctuation="";
    static final int MARK_LIMIT=128;
    static String punctuationText(String value) {
        StringBuilder text=new StringBuilder();
        for(int i=0,n=0;i<value.length()&&n<MARK_LIMIT;) {
            int cp=value.codePointAt(i);i+=Character.charCount(cp);
            if(cp>32 && !(cp>=0xd800 && cp<=0xdfff)) {text.appendCodePoint(cp);++n;}
        }
        return text.toString();
    }
    int volumeGainDb=0;
    private static final int[] BOOST_DB={0,3,6,9,12,16};
    static int gainPosition(int db) {
        for(int i=BOOST_DB.length-1;i>0;--i)if(db>=BOOST_DB[i])return i;
        return 0;
    }
    static int gainAt(int position) {
        return BOOST_DB[bounded(position,0,BOOST_DB.length-1)];
    }
    static int gainDb(int db) { return gainAt(gainPosition(db)); }

    int pitchDeclination=100;
    int numberMode=0,digitThreshold=5;
    boolean wordSegmentation=false,camelCase=false;
    boolean smartSymbols=false,smartEmoji=false,readEmoji=true;
    // ECI order, from RELOQ_ECI_PAUSE_PERIOD through RELOQ_ECI_PAUSE_OTHER.
    static final int NATIVE_PAUSE=0xffff;
    final int[] pauseMs=new int[10];
    // Durations from the native rules at speed 50. Leave untouched
    // positions on the original engine path when saving other settings.
    static int[] pauseDefaults(int dialect) {
        switch(dialect) {
        case 0x60000: return new int[]{500,500,500,500,300,250,25,25,300,500};
        case 0x80000: return new int[]{700,300,300,700,300,300,300,300,300,300};
        case 0xa0000: return new int[]{600,600,600,600,110,250,110,110,110,600};
        case 0x120000: return new int[]{400,400,400,400,150,400,150,150,150,400};
        default: return new int[]{400,400,400,400,150,250,150,150,150,400};
        }
    }
    int pauseValue(int index,int[] defaults) {
        return pauseMs[index]==NATIVE_PAUSE?defaults[index]:pauseMs[index];
    }
    void setPauseValue(int index,int value,int[] defaults) {
        if(value!=pauseMs[index])pauseMs[index]=value==defaults[index]?NATIVE_PAUSE:value;
    }
    static int pauseDuration(int ms) {
        return ms>=0 && ms<=5000 ? ms : NATIVE_PAUSE;
    }
    int acousticClockMask=defaultClockMask();
    boolean pitchHertzMode=false,speedWpmMode=true;
    boolean eqEnabled=false;
    int eqPreset=0,eqLow=0,eqMid=0,eqHigh=0;
    static final int[][] EQ_PRESETS={{0,0,0},{4,0,-1},{-1,0,4},{0,-1,-4}};
    static final int[] EQ_FILTER_FREQUENCIES={125,500,1200,3000,6000};
    final int[][] eqFilters=new int[5][4];
    int manualWpm=190,manualSpeed=55,manualPitch,pitchHertz=150,gender,head,pitch,inflection,roughness,breathiness,volume;
    int rate=1,pauses=0;

    VoiceSettings(int profile) {
        java.util.Arrays.fill(pauseMs,NATIVE_PAUSE);
        int[] p=Catalog.PARAMETERS[Catalog.profile(null,profile)];
        gender=p[0];head=p[1];pitch=p[2];manualPitch=p[2];inflection=p[3];
        roughness=p[4];breathiness=p[5];volume=p[6];
        for(int i=0;i<eqFilters.length;++i){eqFilters[i][1]=EQ_FILTER_FREQUENCIES[i];eqFilters[i][3]=100;}
    }
    static int bounded(int value,int low,int high) { return Math.max(low,Math.min(high,value)); }
    static int clockBit(int dialect) {
        for(int i=0;i<Catalog.LANGUAGES.length;++i)if(Catalog.LANGUAGES[i].id==dialect)return 1<<i;
        return 0;
    }
    static int defaultClockMask() {return clockBit(0x20000)|clockBit(0x120000)|clockBit(0x130000)|clockBit(0x140000);}
    boolean originalClock(int dialect) {return (acousticClockMask&clockBit(dialect))!=0;}
    void setOriginalClock(int dialect,boolean enabled) {
        int bit=clockBit(dialect);acousticClockMask=enabled?acousticClockMask|bit:acousticClockMask&~bit;
    }
    static double timeScale(int speed) {
        speed=bounded(speed,40,250);
        for(int i=1;i<RateCurve.SPEEDS.length;++i) if(speed<=RateCurve.SPEEDS[i]) {
            double t=(double)(speed-RateCurve.SPEEDS[i-1])/(RateCurve.SPEEDS[i]-RateCurve.SPEEDS[i-1]);
            return Math.exp(Math.log(RateCurve.TIMES[i-1])*(1-t)+Math.log(RateCurve.TIMES[i])*t);
        }
        return RateCurve.TIMES[RateCurve.TIMES.length-1];
    }
    static int androidSpeed(int percent) {
        return targetSpeed(Math.max(1,percent)/100.0);
    }
    static int targetSpeed(double ratio) {
        double wanted=timeScale(55)/ratio;
        int low=40,high=250;
        while(low<high) { int mid=(low+high)/2;if(timeScale(mid)>wanted)low=mid+1;else high=mid; }
        if(low>40 && Math.abs(Math.log(timeScale(low-1)/wanted))<Math.abs(Math.log(timeScale(low)/wanted)))--low;
        return low;
    }
    static double pitchHz(int value) { return 35.11023877+4.889761232*Math.pow(2,.06306456*value); }
    static int androidPitch(int base,int percent) {
        // TalkBack uses 80% for formatting, 95% for links and 120% for
        // deletion and scroll position. Reed maps to 58, 59, 65 and 78.
        // Interpolate on the ECI scale up to the original octave limits.
        if(percent<=50 || percent>=200)return scaledPitch(base,percent);
        if(percent==100)return base;
        if(percent<100) {
            int low=Math.max(0,base-7),link=Math.max(0,base-6);
            if(percent<80) {
                int half=scaledPitch(base,50);
                return half+Math.round((low-half)*(percent-50)/30f);
            }
            if(percent<=95)return low+Math.round((link-low)*(percent-80)/15f);
            return link+Math.round((base-link)*(percent-95)/5f);
        }
        int raised=Math.min(100,base+13);
        if(percent<=120)return base+Math.round((raised-base)*(percent-100)/20f);
        return raised+Math.round((scaledPitch(base,200)-raised)*(percent-120)/80f);
    }
    private static int scaledPitch(int base,int percent) {
        double desired=pitchHz(base)*Math.max(1,percent)/100;
        if(desired<=pitchHz(0))return 0;
        return bounded((int)Math.round(Math.log((desired-35.11023877)/4.889761232)/Math.log(2)/.06306456),0,100);
    }
    int[] controls(int requestedRate,int requestedPitch) {
        return controls(requestedRate,requestedPitch,0);
    }
    int[] controls(int requestedRate,int requestedPitch,int dialect) {
        double ratio=Math.max(1,requestedRate)/100.0;
        int speed=androidRate?targetSpeed(ratio*(rateBoost?1.6:1)):bounded(manualSpeed,0,250);
        int preset=bounded(eqPreset,0,4);
        int[] eq=!eqEnabled?EQ_PRESETS[0]:preset==4?new int[]{bounded(eqLow,-12,12),bounded(eqMid,-12,12),bounded(eqHigh,-12,12)}:EQ_PRESETS[preset];
        int[] base=new int[]{bounded(gender,0,1),bounded(head,0,100),
            androidPitch?androidPitch(pitch,requestedPitch):
                pitchHertzMode?1000+bounded(pitchHertz,1,24000):bounded(manualPitch,0,100),
            bounded(inflection,0,100),bounded(roughness,0,100),bounded(breathiness,0,100),
            bounded(volume,0,100),speed,Catalog.RATE_IDS[bounded(rate,0,6)],bounded(pauses,0,3),tags?1:0,abbreviations?0:1,prediction?1:0,originalQuestions?1:0,mellowMode?1:0,
            !androidRate&&speedWpmMode?bounded(manualWpm,1,6000):0,
            eq[0]+12,eq[1]+12,eq[2]+12};
        int punctuation=readPunctuation?1+bounded(punctuationLevel,0,4):0;
        String marks=punctuation==5?punctuationText(customPunctuation):"";
        int tail=punctuation==5?Math.min(MARK_LIMIT,marks.codePointCount(0,marks.length())+1):0;
        int[] result=java.util.Arrays.copyOf(base,base.length+4*eqFilters.length+9+pauseMs.length+tail);
        for(int i=0;i<eqFilters.length;++i){int[] f=eqFilters[i];int offset=base.length+4*i;
            result[offset]=eqEnabled&&f[0]!=0?1:0;result[offset+1]=bounded(f[1],1,24000);
            result[offset+2]=bounded(f[2],-12,12)+12;result[offset+3]=bounded(f[3],10,400);}
        int extras=base.length+4*eqFilters.length;
        result[extras]=clockBit(dialect)==0?2:originalClock(dialect)?1:0;
        result[extras+1]=wordSegmentation?1:0;result[extras+2]=camelCase?1:0;
        result[extras+3]=bounded(pitchDeclination,0,100);
        result[extras+4]=(smartSymbols?1:0)|(smartEmoji?2:0);
        // Mandarin automatic reading has additional local counters, dates and phone groups.
        result[extras+5]=(dialect>>16)==6 && numberMode==2 ? 0 : bounded(numberMode,0,2);
        result[extras+6]=bounded(digitThreshold,1,20);
        result[extras+7]=readEmoji?1:0;
        for(int i=0;i<pauseMs.length;++i)result[extras+8+i]=pauseDuration(pauseMs[i]);
        int cursor=extras+8+pauseMs.length;
        result[cursor++]=punctuation;
        for(int i=0;i<marks.length();) {
            int cp=marks.codePointAt(i);i+=Character.charCount(cp);
            result[cursor++]=cp;
        }
        return result;
    }
}
