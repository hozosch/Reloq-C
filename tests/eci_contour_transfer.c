/* Exercise the public ECI interface without an NVDA or Python adapter. */
#include "reloq_eci.h"
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <stdio.h>
#include <string.h>
struct wave {
    short buf[1024], pcm[220000];
    size_t n,cut;
};
static struct wave a,b,c;
static int ECICALL emit(ECIHand e, int type, int param, void *ptr) {
    (void)e;
    struct wave *w=ptr;
    if(type==eciWaveformBuffer) {
        assert(param>=0 && param<=1024 && w->n+param<=220000);
        memcpy(w->pcm+w->n,w->buf,(size_t)param*sizeof(short));
        w->n+=param;
    } else if(type==eciIndexReply && param==1)w->cut=w->n;
    return eciDataProcessed;
}
static void speak(ECIHand e,struct wave *w,const char *prefix,const char *first,const char *second) {
    w->n=w->cut=0;
    eciRegisterCallback(e,emit,w);
    assert(eciSetOutputBuffer(e,1024,w->buf));
    if(*prefix)assert(eciAddText(e,prefix));
    assert(eciAddText(e,first));
    if(second) {
        assert(eciInsertIndex(e,1));
        assert(eciAddTextUtf8(e,second,strlen(second),0));
    }
    assert(eciSynthesize(e));
    assert(eciSynchronize(e));
    assert(w->n && (!second || (w->cut && w->cut<w->n)));
}
static void run(ECIHand e,struct wave *w,const char *prefix) {
    speak(e,w,prefix,"Wollen wir heute ","ins Kino gehen?");
    assert(eciGetParam(e,eciLanguageDialect)==RELOQ_ECI_GERMAN);
}
/* Estimate the period on a voiced 48 ms window at 16 kHz. Compare
 * normalized autocorrelation over the test voice's pitch range. */
static int period(const struct wave *w,int before_end_ms)
{
    size_t offset=(size_t)before_end_ms*16;
    assert(offset>=384&&w->n>=offset+384);
    size_t center=w->n-offset;
    const short *x=w->pcm+center-384;
    double best=0;
    int period_samples=0;
    for(int lag=90;lag<=190;++lag) {
        double product=0,power=0;
        for(int i=lag;i<768;++i) {
            double u=x[i],v=x[i-lag];
            product+=u*v;
            power+=u*u+v*v;
        }
        if(power&&2*product>best*power) {
            best=2*product/power;
            period_samples=lag;
        }
    }
    assert(best>0.3);
    return period_samples;
}

static ECIHand test_voice(int dialect,int pitch)
{
    ECIHand e=eciNewEx(dialect);
    assert(e);
    assert(eciSetParam(e,RELOQ_ECI_VOICE_MODE,RELOQ_ECI_VOICE_GENERIC)>=0);
    assert(eciSetParam(e,RELOQ_ECI_PROCESS_TAGS,1)>=0);
    assert(eciSetParam(e,eciSampleRate,3)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,50)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_PITCH,pitch)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,30)>=0);
    return e;
}

static void check_question(const char *first,const char *last,int early_ms,int late_ms)
{
    ECIHand e=test_voice(RELOQ_ECI_ENGLISH,65);
    speak(e,&a,"",first,last);
    speak(e,&b,"`vfc4 ",first,last);
    assert(eciGetParam(e,eciLanguageDialect)==RELOQ_ECI_ENGLISH);
    assert(a.n==b.n&&a.cut==b.cut&&memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
    int start=period(&b,early_ms),end=period(&b,late_ms);
    int native_rise=period(&a,early_ms)-period(&a,late_ms);
    /* Both planners use a rise here. Allow the German slope to differ
     * while requiring at least half the native change before closure. */
    assert(native_rise>0&&2*(start-end)>=native_rise);
    printf("%s%s Period in samples %d to %d\n",first,last,start,end);
    eciDelete(e);
}

static void check_finnish_timing(ECIHand german)
{
    ECIHand finnish=test_voice(RELOQ_ECI_FINNISH,70);
    assert(eciSetParam(german,RELOQ_ECI_NATIVE_PITCH,70)>=0);
    /* Two identical preceding beats, then vary the onset and coda.
     * Offsets from the end differ because each voice keeps its own
     * phone lengths. Sample the same part of the last vowel in both
     * voices, near the start for a/ta and near the middle otherwise. */
    static const struct { const char *last;int fi,de; } cases[]={
        {"`[.1a].",516,643},{"`[.1ta].",489,649},{"`[.1an].",553,654},
        {"`[.1man].",547,652},{"`[.1mas].",578,694}
    };
    const char *first="`[.1ma] `[.1ma] ";
    for(size_t i=0;i<sizeof cases/sizeof cases[0];++i) {
        speak(finnish,&a,"`vfc0 ",first,cases[i].last);
        speak(finnish,&b,"`vfc9 ",first,cases[i].last);
        assert(a.n==b.n&&a.cut==b.cut&&!memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
        speak(german,&b,"`vfc4 ",first,cases[i].last);
        speak(german,&c,"`vfc9 ",first,cases[i].last);
        assert(b.n==c.n&&b.cut==c.cut&&memcmp(b.pcm,c.pcm,c.n*sizeof *c.pcm));
        int native=period(&a,cases[i].fi),transferred=period(&c,cases[i].de);
        assert(native-transferred<8&&transferred-native<8);
        printf("Finnish %s periods in samples %d and %d\n",cases[i].last,native,transferred);
    }
    /* Compare the voiced transition between two open syllables. Put
     * the pair first inside the phrase and then at its last accent.
     * A match at the vowel center alone misses a premature fall here. */
    static const struct { const char *head,*tail;int fi,de; } joins[]={
        {"`[.1ma.0ma] ","`[.1ta.0ta] `[.1ma.0man].",946,1226},
        {"`[.1ta.0ma.0man] ","`[.1ma] `[.1ta.0ta].",587,704}
    };
    for(size_t i=0;i<sizeof joins/sizeof joins[0];++i) {
        speak(finnish,&a,"`vfc0 ",joins[i].head,joins[i].tail);
        speak(german,&b,"`vfc4 ",joins[i].head,joins[i].tail);
        speak(german,&c,"`vfc9 ",joins[i].head,joins[i].tail);
        assert(b.n==c.n&&b.cut==c.cut);
        int native=period(&a,joins[i].fi),transferred=period(&c,joins[i].de);
        printf("Finnish syllable join, periods in samples %d and %d\n",native,transferred);
        assert(native-transferred<5&&transferred-native<5);
    }
    eciDelete(finnish);
    /* The fall in "ist" should progress through the vowel. A step
     * either side of the midpoint misses one of the two changes. */
    assert(eciSetParam(german,RELOQ_ECI_NATIVE_PITCH,65)>=0);
    speak(german,&c,"`vfc9 ","Kannst du mir sagen, ","wie sp\xc3\xa4t es ist?");
    int start=period(&c,708),middle=period(&c,668),end=period(&c,633);
    assert(start+10<middle&&middle+10<end);
    printf("Finnish fall in German, periods in samples %d, %d, %d\n",start,middle,end);
}

static void check_us_contour(ECIHand e)
{
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,50)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_PITCH,65)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,30)>=0);
    speak(e,&a,"`vfc1 ","Guten ","Morgen,");
    speak(e,&b,"`vfc1 ","Guten ","Morgen...");
    speak(e,&c,"`vfc1 ","Guten ","Morgen\xe2\x80\xa6");
    assert(a.n==b.n&&b.n==c.n&&a.cut==b.cut&&b.cut==c.cut);
    assert(!memcmp(b.pcm,c.pcm,c.n*sizeof *c.pcm));
    /* A longer period means a lower pitch. The comma falls through
     * the final voiced syllable, the ellipsis levels off and rises. */
    int comma=period(&a,181),dots=period(&b,181);
    assert(comma>period(&a,271)&&dots<period(&b,271)&&comma-dots>10);
    /* The test vowel has to carry the high target, not the article
     * before it or the silent closure of the initial t. */
    speak(e,&a,"`vfc0 ","Das ist ein ","Test.");
    speak(e,&b,"`vfc1 ","Das ist ein ","Test.");
    assert(a.n==b.n&&a.cut==b.cut);
    int article=period(&b,934),noun=period(&b,694);
    assert(article-noun>7);
    /* Both words have a stressed vowel, but only "gleich" gets a
     * prenuclear accent. Assigning every word the same strength
     * makes the verb as prominent as the adverb. */
    speak(e,&b,"`vfc1 ","Der Zug nach Hamburg ","f\xc3\xa4hrt gleich ab.");
    int verb=period(&b,1256),adverb=period(&b,896);
    assert(verb-adverb>8);
    printf("US contour periods: comma %d, ellipsis %d, article %d, noun %d, verb %d, adverb %d.\n",
           comma,dots,article,noun,verb,adverb);
}

static void check_german_contour(ECIHand german)
{
    ECIHand english=test_voice(RELOQ_ECI_ENGLISH,70);
    assert(eciSetParam(german,RELOQ_ECI_NATIVE_PITCH,70)>=0);
    /* Sample the same phase of the voiced movement in each language.
     * The l of "plan" follows a closure, while the other probes sample
     * the fall or rise across a vowel and n. The two voices apportion
     * that interval differently between the vowel and the nasal. */
    static const struct { const char *last;int de,en; } cases[]={
        {"`[.1pin].",545,603},{"`[.1man]?",513,584},
        {"`[.1plan].",735,861},{"`[.1bran].",542,612}
    };
    const char *first="`[.1ma] `[.1ma] ";
    for(size_t i=0;i<sizeof cases/sizeof cases[0];++i) {
        speak(german,&a,"`vfc0 ",first,cases[i].last);
        speak(english,&b,"`vfc0 ",first,cases[i].last);
        speak(english,&c,"`vfc4 ",first,cases[i].last);
        assert(b.n==c.n&&b.cut==c.cut);
        int native=period(&a,cases[i].de),transferred=period(&c,cases[i].en);
        printf("German %s periods in samples %d and %d\n",cases[i].last,native,transferred);
        assert(native-transferred<7&&transferred-native<7);
    }
    eciDelete(english);
}

static void compare_periods(const struct wave *native,const struct wave *transfer,int ms)
{
    int x=period(native,(int)(native->n/16)-ms);
    int y=period(transfer,(int)(transfer->n/16)-ms);
    printf("At %d ms, periods in samples %d and %d\n",ms,x,y);
    assert(x-y<7&&y-x<7);
}

static void check_acoustic_timing(void)
{
    ECIHand english=test_voice(RELOQ_ECI_ENGLISH,65);
    ECIHand german=test_voice(RELOQ_ECI_GERMAN,65);
    /* Both planners give isolated numbers the same nuclear fall.
     * Sample it before the voiced fricative in five and on the nasal
     * in fuenf. A transfer to the last voiced frame runs late in both. */
    speak(english,&a,"","5",NULL);
    speak(english,&b,"`vfc4 ","5",NULL);
    assert(a.n==b.n);
    compare_periods(&a,&b,210);
    compare_periods(&a,&b,310);
    speak(german,&a,"","5",NULL);
    speak(german,&b,"`vfc1 ","5",NULL);
    assert(a.n==b.n);
    compare_periods(&a,&b,180);
    compare_periods(&a,&b,240);
    /* Keep a naturally fast fall on a shorter vowel, too. */
    speak(english,&a,"`vfc0 ","6",NULL);
    speak(english,&b,"`vfc4 ","6",NULL);
    assert(a.n==b.n);
    compare_periods(&a,&b,215);
    eciDelete(english);
    eciDelete(german);
}

static void check_sentence_timing(void)
{
    ECIHand e=test_voice(RELOQ_ECI_ENGLISH,65);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,50)>=0);
    /* Increasing inflection makes the German excursion wider. It
     * should still rise through the l before falling on the vowel.
     * Sample the same final word after a closure and after a vowel. */
    static const char *heads[]={"Desktop ","I read the "};
    for(size_t i=0;i<sizeof heads/sizeof heads[0];++i) {
        speak(e,&a,"`vfc0 ",heads[i],"list");
        speak(e,&b,"`vfc4 ",heads[i],"list");
        assert(a.n==b.n&&a.cut==b.cut&&memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
        int onset=period(&b,811),vowel=period(&b,766);
        printf("%slist, periods in samples %d and %d\n",heads[i],onset,vowel);
        assert(onset>vowel+6);
    }
    /* The final rise on checked is already very short after the
     * affricate. A weaker preceding word should not be necessary to
     * keep the high target at the beginning of the voiced part. */
    speak(e,&a,"`vfc4 ","It is ","checked.");
    speak(e,&b,"`vfc4 ","Checkbox ","checked");
    speak(e,&c,"`vfc4 ","The box is ","checked.");
    int weak=period(&a,749),label=period(&b,749),sentence=period(&c,749);
    printf("Final checked, periods in samples %d, %d, %d\n",weak,label,sentence);
    assert(weak-label<4&&label-weak<4);
    assert(weak-sentence<4&&sentence-weak<4);
    eciDelete(e);
}

static void check_word_rise(void)
{
    ECIHand e=test_voice(RELOQ_ECI_ENGLISH,65);
    /* Reed at NVDA rate 38 (ECI 82), pitch 65 and inflection 47.
     * Sample the l and the vowel. The wider rise still needs room
     * after the consonant and must keep the German accent height. */
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,82)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,47)>=0);
    speak(e,&a,"`vfc0 ","Desktop ","list");
    speak(e,&b,"`vfc4 ","Desktop ","list");
    assert(a.n==b.n&&a.cut==b.cut);
    int consonant=period(&b,440),vowel=period(&b,410);
    printf("Desktop list at speed 82 and inflection 47, periods %d, %d\n",
           consonant,vowel);
    assert(consonant>vowel+24&&period(&a,410)>vowel+5);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,50)>=0);

    /* The l starts during the p release. The borrowed rise should
     * stay shallow at first and reach the vowel before falling.
     * An early peak and a rise stretched back into the release
     * both put too much of the movement in the first interval. */
    static const int inflections[]={46,47,48,50};
    for(size_t i=0;i<sizeof inflections/sizeof inflections[0];++i) {
        assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,inflections[i])>=0);
        speak(e,&a,"`vfc0 ","Desktop ","list");
        speak(e,&b,"`vfc4 ","Desktop ","list");
        assert(a.n==b.n&&a.cut==b.cut);
        int start=period(&b,855),onset=period(&b,825),peak=period(&b,780);
        printf("Desktop list at inflection %d, periods %d, %d, %d\n",
               inflections[i],start,onset,peak);
        assert(start>=onset&&onset>peak+15&&2*(start-onset)<onset-peak);
        assert(period(&a,780)>peak+5);
    }

    /* With another word following, the short vowel of list has to
     * carry the turn before the final consonants. */
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,30)>=0);
    speak(e,&a,"`vfc0 ","Desktop ","list item");
    speak(e,&b,"`vfc4 ","Desktop ","list item");
    assert(a.n==b.n&&a.cut==b.cut);
    int early=period(&b,1040),middle=period(&b,1000),high=period(&b,965);
    printf("Medial list periods %d, %d, %d\n",early,middle,high);
    assert(early>middle+5&&high>middle+2);

    /* The unvoiced f must leave part of the rise for the vowel. */
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,50)>=0);
    speak(e,&a,"`vfc0 ","1 of ","5");
    speak(e,&b,"`vfc4 ","1 of ","5");
    assert(a.n==b.n&&a.cut==b.cut);
    early=period(&b,878);high=period(&b,838);
    printf("One of five onset periods %d and %d\n",early,high);
    assert(early>high+3);
    eciDelete(e);
}

static void check_mandarin_english(void)
{
    ECIHand e=test_voice(RELOQ_ECI_ENGLISH,65);
    speak(e,&a,"","The time ","is five.");
    for(int taiwan=0;taiwan<=1;++taiwan) {
        int id=taiwan?RELOQ_ECI_CHINESE_TAIWAN:RELOQ_ECI_CHINESE_CHINA;
        ECIHand mandarin=test_voice(id,65);
        /* Use English words in the actual Mandarin voice as a reference.
         * A digit in that voice would select a lexical Mandarin tone. */
        speak(mandarin,&b,"","The time is five.",NULL);
        speak(e,&c,taiwan?"`vfc6.1 ":"`vfc6 ","The time ","is five.");
        assert(eciGetParam(e,eciLanguageDialect)==RELOQ_ECI_ENGLISH);
        assert(eciGetParam(e,RELOQ_ECI_F0_CONTOUR)==id);
        assert(a.n==c.n&&a.cut==c.cut&&memcmp(a.pcm,c.pcm,c.n*sizeof *c.pcm));
        compare_periods(&b,&c,50);
        compare_periods(&b,&c,335);
        compare_periods(&b,&c,545);
        speak(mandarin,&b,"","five",NULL);
        speak(e,&c,"","5",NULL);
        compare_periods(&b,&c,200);
        compare_periods(&b,&c,320);
        eciDelete(mandarin);
    }
    speak(e,&c,"`vfc0 ","The time ","is five.");
    assert(c.n==a.n&&c.cut==a.cut&&!memcmp(a.pcm,c.pcm,c.n*sizeof *c.pcm));
    eciDelete(e);
}

static void check_mandarin_declination(void)
{
    ECIHand e=test_voice(RELOQ_ECI_ENGLISH,65);
    /* "end" resumes voicing after the final closure. Compare the entire
     * waveform, including that release, and the index before the word. */
    assert(eciSetParam(e,RELOQ_ECI_PITCH_DECLINATION,0)>=0);
    speak(e,&a,"","The ","end.");
    for(int taiwan=0;taiwan<=1;++taiwan) {
        assert(eciSetParam(e,RELOQ_ECI_PITCH_DECLINATION,100)>=0);
        speak(e,&b,taiwan?"`vfc6.1 ":"`vfc6 ","The ","end.");
        assert(a.n==b.n&&a.cut==b.cut&&memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
        for(int limit=4;limit>=0;limit-=4) {
            assert(eciSetParam(e,RELOQ_ECI_PITCH_DECLINATION,limit)>=0);
            speak(e,&c,"","The ","end.");
            assert(eciGetParam(e,RELOQ_ECI_PITCH_DECLINATION)==limit);
            assert(c.n==b.n&&c.cut==b.cut&&!memcmp(b.pcm,c.pcm,b.n*sizeof *b.pcm));
        }
        speak(e,&c,"`vfc0 ","The ","end.");
        assert(c.n==a.n&&c.cut==a.cut&&!memcmp(a.pcm,c.pcm,a.n*sizeof *a.pcm));
    }
    assert(eciSetParam(e,RELOQ_ECI_PITCH_DECLINATION,100)>=0);
    speak(e,&c,"","The ","end.");
    assert(c.n==a.n&&c.cut==a.cut&&memcmp(a.pcm,c.pcm,a.n*sizeof *a.pcm));
    eciDelete(e);
}

static void check_voiced_attack(void)
{
    ECIHand e=test_voice(RELOQ_ECI_ENGLISH,65);
    speak(e,&a,"","Did you ","read it?");
    speak(e,&b,"`vfc2 ","Did you ","read it?");
    assert(a.n==b.n&&a.cut==b.cut);
    /* The voice resumes before the planned start of "it". The Spanish
     * rise should continue into the vowel after that initial attack. */
    int start=period(&b,636),middle=period(&b,616),end=period(&b,586);
    printf("Spanish rise in English, periods in samples %d, %d, %d\n",start,middle,end);
    assert(start>middle+6&&middle>end+5);
    eciDelete(e);
}

static void check_french_in_spanish(void)
{
    const int dialects[]={RELOQ_ECI_SPANISH_SPAIN,RELOQ_ECI_SPANISH_MEXICO};
    const char *french[]={"`vfc3 ","`vfc3.1 "};
    for(unsigned i=0;i<2;++i) {
        ECIHand e=test_voice(dialects[i],65);
        speak(e,&a,"","La ","casa.");
        for(unsigned j=0;j<2;++j) {
            speak(e,&b,french[j],"La ","casa.");
            assert(eciGetParam(e,eciLanguageDialect)==dialects[i]);
            assert(a.n==b.n && a.cut && a.cut==b.cut);
            /* The penultimate vowel should still be high. The French
             * fall belongs on the final vowel of the accent group. */
            int ca=period(&b,(int)(b.n/16)-250);
            int sa=period(&b,(int)(b.n/16)-405);
            assert(ca+20<sa);
            speak(e,&c,"`vfc0 ","La ","casa.");
            assert(c.n==a.n && c.cut==a.cut && !memcmp(c.pcm,a.pcm,c.n*sizeof *a.pcm));
        }
        /* In a longer phrase the same word should rise before the
         * final group. A stress shift alone leaves this turn missing.
         * Use the two voiced vowels, clear of the intervening s. */
        speak(e,&a,"`vfc0 ","La ","casa de mi madre.");
        speak(e,&b,"`vfc3 ","La ","casa de mi madre.");
        assert(a.n==b.n&&a.cut&&a.cut==b.cut);
        int ca=period(&b,(int)(b.n/16)-250);
        int sa=period(&b,(int)(b.n/16)-405);
        printf("French prenuclear rise in Spanish %u, periods %d to %d\n",i,ca,sa);
        assert(ca>sa+12);

        /* The two close rises in "pequeña casa" should have a
         * weaker first peak. Measure the final vowels of both words. */
        speak(e,&a,"`vfc0 ","La ","pequeña casa azul.");
        speak(e,&b,"`vfc3 ","La ","pequeña casa azul.");
        assert(a.n==b.n&&a.cut==b.cut);
        int first=period(&b,(int)(b.n/16)-575);
        int second=period(&b,(int)(b.n/16)-(i?875:900));
        printf("French group in Spanish %u, periods %d to %d\n",i,first,second);
        assert(first>second+5);
        /* In a longer phrase the later rise on -ble should still be
         * present, below the first one on -vo. Keep both word times. */
        assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,82)>=0);
        assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,47)>=0);
        speak(e,&a,"`vfc0 ","El archivo ","está disponible en la carpeta.");
        for(unsigned j=0;j<2;++j) {
            speak(e,&b,french[j],"El archivo ","está disponible en la carpeta.");
            assert(a.n==b.n&&a.cut==b.cut);
            int ms=(int)(b.n/16);
            int vo=period(&b,ms-(i?240:246));
            int ni=period(&b,ms-(i?602:613));
            int ble=period(&b,ms-(i?698:706));
            assert(vo+10<ble&&ble+2<ni);
        }
        eciDelete(e);
    }
}

static void check_french_weak_word(void)
{
    ECIHand e=test_voice(RELOQ_ECI_ITALIAN,65);
    const char *french[]={"`vfc3 ","`vfc3.1 "};
    /* A weak polysyllable ("mia") used to invalidate the entire
     * phrase, silently restoring the native Italian pitch. */
    speak(e,&a,"","La ","casa di mia madre.");
    for(unsigned i=0;i<2;++i) {
        speak(e,&b,french[i],"La ","casa di mia madre.");
        assert(a.n==b.n&&a.cut==b.cut);
        assert(memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
    }
    speak(e,&c,"`vfc0 ","La ","casa di mia madre.");
    assert(c.n==a.n&&c.cut==a.cut&&!memcmp(c.pcm,a.pcm,c.n*sizeof *a.pcm));
    eciDelete(e);
}

static void check_group_endings(void)
{
    ECIHand e=test_voice(RELOQ_ECI_GERMAN,65);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,82)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,47)>=0);
    /* In Portuguese, rise from the accented "geht" through both
     * post-nuclear pronouns. A higher pitch has a shorter period. */
    speak(e,&a,"","Wie ","geht es dir?");
    speak(e,&b,"`vfc7 ","Wie ","geht es dir?");
    assert(a.n==b.n&&a.cut==b.cut);
    int ms=(int)(b.n/16);
    int geht=period(&b,ms-145),es=period(&b,ms-245),dir=period(&b,ms-390);
    printf("Portuguese question in German, periods %d %d %d\n",geht,es,dir);
    assert(geht>es+10&&es>dir+10);

    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,30)>=0);
    speak(e,&a,"`vfc0 ","Gib ","es ihm.");
    const char *french[]={"`vfc3 ","`vfc3.1 "};
    for(unsigned i=0;i<2;++i) {
        speak(e,&b,french[i],"Gib ","es ihm.");
        assert(a.n==b.n&&a.cut==b.cut);
        ms=(int)(b.n/16);
        /* French saves the fall for the last syllable of the group. */
        assert(period(&b,ms-70)+20<period(&b,ms-290));
    }
    eciDelete(e);

    const int dialects[]={RELOQ_ECI_FRENCH_FRANCE,RELOQ_ECI_FRENCH_CANADA};
    for(unsigned i=0;i<2;++i) {
        e=test_voice(dialects[i],65);
        assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,82)>=0);
        speak(e,&a,"","Bonjour (Marie) ","est là.");
        speak(e,&b,"`vfc2 ","Bonjour (Marie) ","est là.");
        speak(e,&c,"`vfc2 ","Bonjour (Marie ?) ","est là.");
        assert(a.n==b.n&&a.cut==b.cut);
        /* The closing parenthesis must keep the Spanish closing tone.
         * An actual question inside the aside must still rise. */
        int t=i?625:615;
        int close=period(&b,(int)(b.n/16)-t);
        int question=period(&c,(int)(c.n/16)-t);
        printf("French aside in Spanish %u, periods %d %d\n",i,close,question);
        assert(close>question+20);
        eciDelete(e);
    }
}

/* An unaccented phrase ending can contain a locally stressed
 * vowel. Keep a plain prompt distinct from an actual exclamation. */
static void check_prompt_accents(void)
{
    ECIHand e=test_voice(RELOQ_ECI_GERMAN,65);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,82)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,47)>=0);
    const char *before="W\344hlen Sie einen ";
    const char *contours[]={"`vfc7 ","`vfc3 "};
    for(unsigned i=0;i<2;++i) {
        speak(e,&a,contours[i],before,"Vorgang aus");
        speak(e,&b,contours[i],before,"Vorgang aus.");
        speak(e,&c,contours[i],before,"Vorgang aus!");
        assert(a.n==b.n&&b.n==c.n&&a.cut==b.cut&&b.cut==c.cut);
        assert(!memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
        assert(memcmp(a.pcm,c.pcm,a.n*sizeof *a.pcm));
        if(!i) {
            /* The Portuguese statement falls on the first syllable
             * of "Vorgang". Only the exclamation peaks there. */
            int t=(int)(a.n/16)-596;
            int normal=period(&a,t),emphatic=period(&c,t);
            printf("Portuguese prompt on Vor, periods %d %d\n",normal,emphatic);
            assert(normal>emphatic+15);
        }
    }
    eciDelete(e);

    e=test_voice(RELOQ_ECI_SPANISH_SPAIN,65);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_SPEED,82)>=0);
    assert(eciSetParam(e,RELOQ_ECI_NATIVE_INFLECTION,47)>=0);
    speak(e,&a,"","Seleccione una ","operación.");
    speak(e,&b,"`vfc3 ","Seleccione una ","operación.");
    assert(a.n==b.n&&a.cut==b.cut);
    /* After the rise on "Seleccione", the French contour should
     * already be descending on the penultimate syllable of "operación". */
    int ms=(int)(b.n/16);
    int first=period(&b,ms-56),last=period(&b,ms-516);
    printf("French accent group in Spanish, periods %d %d\n",first,last);
    assert(last>first+10);
    eciDelete(e);
}

int main(void) {
    ECIHand e=test_voice(RELOQ_ECI_GERMAN,65);
    run(e,&a,"");
    run(e,&b,"`vfc1.1 ");
    assert(eciGetParam(e,RELOQ_ECI_F0_CONTOUR)==RELOQ_ECI_ENGLISH_BRITAIN);
    assert(b.n==a.n && a.cut==b.cut && memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
    run(e,&c,"");
    assert(c.n==b.n && c.cut==b.cut && !memcmp(c.pcm,b.pcm,c.n*sizeof *c.pcm));
    run(e,&c,"`vfc0 ");
    assert(c.n==a.n && c.cut==a.cut && !memcmp(c.pcm,a.pcm,c.n*sizeof *c.pcm));
    assert(eciSetParam(e,RELOQ_ECI_F0_CONTOUR,RELOQ_ECI_ENGLISH_BRITAIN)==0);
    run(e,&c,"");
    assert(c.n==b.n && c.cut==b.cut && !memcmp(c.pcm,b.pcm,c.n*sizeof *c.pcm));
    assert(eciSetParam(e,RELOQ_ECI_F0_CONTOUR,0x60002)<0);
    printf("German speech with British English contour, index at %zu of %zu samples. Native ECI passed.\n",a.cut,a.n);
    check_us_contour(e);
    check_finnish_timing(e);
    check_german_contour(e);
    eciDelete(e);
    /* Finish the rise while the vowel in "book" is still voiced.
     * Keep "read" as the main accent when "it" follows. */
    check_question("Would you like to read this ","book?",690,590);
    check_question("Did you ","read it?",710,590);
    check_voiced_attack();
    check_acoustic_timing();
    check_sentence_timing();
    check_word_rise();
    check_mandarin_english();
    check_mandarin_declination();
    check_french_in_spanish();
    check_french_weak_word();
    check_group_endings();
    check_prompt_accents();
    return 0;
}
