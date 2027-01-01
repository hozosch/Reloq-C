/* Mandarin tone groups and Korean particle combinations. Input is the
 * grammar's complete character span. Uppercase Korean symbols distinguish
 * sounds and the Mandarin digits are part of the reading. */
#ifndef RELOQ61_CJK_WORDS_H
#define RELOQ61_CJK_WORDS_H

#include <wchar.h>
#include "reloq_eci.h"

static inline int cjk_word_request(int language, int slot)
{
    if (language == RELOQ_ECI_CHINESE_CHINA || language == RELOQ_ECI_CHINESE_TAIWAN)
        return slot >= 0 && slot <= 6;
    if (language != RELOQ_ECI_KOREAN) return 0;
    return (slot >= 12 && slot <= 21) || (slot >= 37 && slot <= 39) ||
           (slot >= 43 && slot <= 45);
}

static inline int cjk_in(const wchar_t *s, size_t n, const wchar_t *forms)
{
    if (!n) return 0;
    while (*forms) {
        size_t k = wcscspn(forms, L" ");
        if (n == k && !wmemcmp(s, forms, n)) return 1;
        forms += k;
        if (*forms) ++forms;
    }
    return 0;
}

static inline int cjk_pair(const wchar_t *s, size_t n, const wchar_t *first, const wchar_t *last)
{
    /* A boundary can be ambiguous. Only accept a complete combination. */
    while (*last) {
        size_t k = wcscspn(last, L" ");
        if (k < n && !wmemcmp(s+n-k, last, k) && cjk_in(s, n-k, first)) return 1;
        last += k;
        if (*last) ++last;
    }
    return 0;
}

static inline int cjk_repeat(const wchar_t *s, size_t n, const wchar_t *forms)
{
    return n && !(n%2) && !wmemcmp(s, s+n/2, n/2) && cjk_in(s, n/2, forms);
}

static inline int mandarin_word(int slot, const wchar_t *s, size_t n)
{
    switch (slot) {
    /* Three legacy tests have just one common literal. Keeping this
     * boundary prevents unknown input from becoming an acronym. */
    case 0: case 1: case 3: return !wcscmp(s, L"america");
    case 2:
        if (n < 2 || n > 4) return 0;
        if (*s == L'u') return cjk_in(s+1, n-1, L"k n s sa saf sc v c cla ps aw");
        if (*s == L'i') return cjk_in(s+1, n-1, L"bm cu d rs ud v");
        return cjk_in(s, n, L"ama aol asa byu ceo cia cod dod dui dwi gop gre hiv mia mit nih oed pow twa");
    case 4: /* first accent of a reduplicated modifier */
        return cjk_repeat(s, n, L"duan3 man4 qiao1 qing1");
    case 5: /* middle accent, including the two shorter accepted spans */
        if (cjk_pair(s, n, L"you3xie1", L"ren2 shi4")) return 1;
        return cjk_in(s, n, L"ji suan4ji1 fei1ji1chang3 da3zhi4ji1 chao1sheng1bo1 "
                      L"qian2shui3ting3 zi4xing2che1 tu2shu1guan3 can1kao3shu1 jing1zhuang1ben3 "
                      L"zhan3lan3hui4 yi4shu2jia1 yiu2di4yuan2 nuu3gao1yin1 mai3mai4ren2 "
                      L"nong2chan3pin3 hua1sheng1mi3 zhi1ma2jiang4 zha2jiang4mian4 dou4fu4pi2 "
                      L"gong4he2guo2 qin2liu2gan3 zhi3lao3hu3 ge2zi3bu4 la3ma2jiao4 dan1ji4dao4 bo1li2si1");
    case 6: /* third tone followed by a neutral syllable */
        if (n < 4 || s[n-1] != L'0') return 0;
        return cjk_pair(s, n-1, L"da3", L"da sao shou") ||
               cjk_pair(s, n-1, L"na3 zui3", L"li") ||
               cjk_in(s, n-1, L"bao3bao xiang3xiang yang3yang ba3shou fa3zi huan3xing "
                              L"lao3hu mu3zhi xiao3jie zhang3zai");
    default: return 0;
    }
}

/* Topic forms use UN after consonants. Vowel endings admit nUN,
 * often with contracted N. The emphatic khEnyENG construction has
 * a smaller set of bases and its own contraction restrictions. */
static inline int ko_topic(const wchar_t *s, size_t n, int emphatic)
{
    if (emphatic) {
        if (cjk_in(s, n, L"iyamaLro yamaLro maLko ppuN")) return 1;
        if (n < 8 || wmemcmp(s+n-8, L"khEnyENG", 8)) return 0;
        n -= 8;
        if (!n || cjk_in(s, n, L"UN nUN kkerokkaciN")) return 1;
        return cjk_pair(s, n, L"UrossE ekesEputhE haNthesEkkaci kwa macE", L"nUN") ||
               cjk_pair(s, n, L"e eke ekekkaci ekekkaciro ekeputhE ekero ekesE ekesEkkaci "
                       L"ekkaci esE esEpaKKe esEputhE haNthe haNthekkaci haNthekkaciro "
                       L"haNtheputhE haNthero haNthesE haNthesEputhE kaTHi kkaci kkaciro "
                       L"kke kkekkaci kkekkaciro kkeputhE kkero maLko maNUro pota puthE "
                       L"ro rokkaci roputhE rosE rossE Uro Urokkaci UroputhE UrosE", L"N nUN");
    }
    if (cjk_in(s, n, L"UN nUN maNUN paKKeN paKKenUN ULraNG macEnUN kwanUN kkerokkacipaKKeN"))
        return 1;
    if (cjk_pair(s,n,L"esEkkaci ira ra",L"N") ||
        cjk_pair(s,n,L"eketa eta haNtheta kwa",L"maNUN") ||
        cjk_pair(s,n,L"ekesEchErEM esELraNG esEchErEM esEmaNkhUM haNthesEchErEM iraNG "
                     L"puthELraNG raNG", L"UN") ||
        cjk_pair(s,n,L"chErEM maNkhUM",L"UN maNUN")) return 1;
    return cjk_pair(s,n,L"chiko ekkaciro irako kaTHi kkacie kkerokkaci kkesE maLko maNUro "
                        L"maNUrosE rako sE", L"N nUN") ||
           cjk_pair(s,n,L"UroputhE UrossE e eke ekeputhE ekesEputhE esEputhE haNthe haNtheputhE "
                        L"haNthesEputhE kke kkeputhE pota puthE roputhE rossE wa", L"N nUN maNUN") ||
           cjk_pair(s,n,L"Urokkaci ekekkaci ekerokkaci ekesEkkaci ekkaci haNthekkaci "
                        L"haNtherokkaci haNthesEkkaci kkekkaci rokkaci", L"N nUN paKKeN paKKenUN") ||
           cjk_pair(s,n,L"Uro UrosE ekekkaciro ekero ekesE esE haNthekkaciro haNthero "
                        L"haNthesE kkaci kkaciro kkekkaciro kkero ro rosE", L"N nUN maNUN paKKeN paKKenUN");
}

/* The same alternatives, focus particles and inclusive endings can
 * follow different case particles. Keep exceptions local to each base. */
static inline int ko_auxiliary(const wchar_t *s, size_t n)
{
    if (cjk_in(s,n,L"LraNG NtUL iNtUL mata yo ekkaciroputhE sEputhE "
                   L"maNUrokkaci esEkkaci kkerokkaci ekkaci kkaci puthE "
                   L"cocha cochato maN maNirato macE macEto na nama paKKe rato to ya")) return 1;
    const wchar_t *limit=L"Urokkaci ekekkaci ekerokkaci ekesEkkaci haNthekkaci "
                         L"haNtherokkaci haNthesEkkaci kkekkaci rokkaci";
    const wchar_t *from=L"ekeputhE esEputhE haNtheputhE kkeputhE";
    if (cjk_in(s,n,limit) || cjk_in(s,n,from) ||
        cjk_in(s,n,L"UroputhE roputhE ekesEputhE haNthesEputhE")) return 1;
    if (cjk_pair(s,n,limit,L"na nama paKKe rato to") ||
        cjk_pair(s,n,from,L"maN maNirato na nama rato tUN tUNci to") ||
        cjk_pair(s,n,L"ekesEputhE haNthesEputhE puthE",L"maN na nama rato tUN tUNci to") ||
        cjk_pair(s,n,L"UroputhE roputhE",L"cocha cochato maN maNirato na nama rato tUN tUNci to")) return 1;
    if (cjk_pair(s,n,L"ro Uro kkaci",L"maN maNirato na nama paKKe rato tUN tUNci to") ||
        cjk_pair(s,n,L"ro Uro",L"macE macEto") ||
        cjk_pair(s,n,L"rosE UrosE",L"cocha cochato maN na paKKe rato tUN tUNci to") ||
        cjk_pair(s,n,L"rossE UrossE",L"cocha cochato maN maNirato macE macEto na nama rato to")) return 1;
    if (cjk_pair(s,n,L"eke haNthe kke ekesE haNthesE esE",
                 L"cocha cochato maN maNirato macE macEto na nama rato tUN tUNci to") ||
        cjk_pair(s,n,L"ekesE haNthesE esE",L"paKKe") ||
        cjk_pair(s,n,L"kkaciro",L"cocha cochato maN maNirato macE macEto na nama paKKe tUN tUNci to") ||
        cjk_pair(s,n,L"ekero haNthero kkero",L"cocha cochato maN macE macEto na nama paKKe tUN tUNci to") ||
        cjk_pair(s,n,L"ekekkaciro kkekkaciro haNthekkaciro",L"maN macE macEto na paKKe tUN tUNci to") ||
        cjk_pair(s,n,L"ekekkaciro kkekkaciro",L"nama") ||
        cjk_pair(s,n,L"ekkaciro",L"maN macE nama paKKe tUN tUNci to")) return 1;
    return cjk_pair(s,n,L"chErEM",L"maN maNirato to") ||
           cjk_pair(s,n,L"e",L"cocha maN macE macEto na nama rato to ya") ||
           cjk_pair(s,n,L"ekesEchErEM esEchErEM haNthesEchErEM kaTHi wa",L"maN to") ||
           cjk_pair(s,n,L"eketa haNtheta iraya raya",L"maN") ||
           cjk_pair(s,n,L"ekkaci",L"paKKe rato to") ||
           cjk_pair(s,n,L"emaN esEmaNkhUM maNUrosE maN paKKe",L"to") ||
           cjk_pair(s,n,L"i",L"na nama rato ya") ||
           cjk_pair(s,n,L"ira ra puthE esE",L"ya") ||
           cjk_pair(s,n,L"kkemacE kkerococha kkeromacE maLko macE",L"rato") ||
           cjk_pair(s,n,L"kkerokkaci",L"na nama to") ||
           cjk_pair(s,n,L"kkesE",L"na nama rato to") ||
           cjk_pair(s,n,L"kwa",L"maN rato to") ||
           cjk_pair(s,n,L"maNUro",L"na nama paKKe to") ||
           cjk_pair(s,n,L"maNi",L"na nama tUN tUNci") ||
           cjk_pair(s,n,L"maNkhUM",L"cocha cochato maN to") ||
           cjk_pair(s,n,L"maNkhUMi",L"na") ||
           cjk_pair(s,n,L"pota",L"maN maNirato rato to ya") ||
           cjk_pair(s,n,L"sE",L"cocha maN na nama to ya");
}

static inline int ko_case(int slot, const wchar_t *s, size_t n)
{
    switch (slot) {
    case 15: /* genitive */
        if (!n || s[n-1]!=L'I') return 0;
        return n==1 || cjk_in(s,n-1,L"e ekekkaci ekekkaciro ekero ekesE ekesEkkaci ekesEputhE "
                       L"ekkaci ekkaciro ero esE esEputhE Uro Urokkaci UroputhE UrosE haNthekkaci "
                       L"haNthekkaciro haNthero haNthesE haNthesEkkaci haNthesEputhE kkaci kkaciro "
                       L"kkekkaci kkero kwa mata maN maNUro maNkhUM puthE ro rokkaci roputhE rosE wa");
    case 16: /* accusative */
        return cjk_in(s,n,L"UL rUL") || cjk_pair(s,n,L"kkaci puthE",L"rUL") ||
               cjk_pair(s,n,L"maN maNkhUMmaN",L"UL");
    case 17: /* nominative */
        return cjk_in(s,n,L"i ira irasE ka kkeoPsE kkesE maNi naka ra rasE") ||
               cjk_pair(s,n,L"esEputhE Uro Urokkaci UrosE kkaci puthE rokkaci rosE",L"ka");
    case 18: /* adverbial */
        return cjk_in(s,n,L"e eke ekero ekkaciro ero esE esEmaNkhUM iraNG chiko chikosE chErEM hako "
                      L"haNthe haNthero kaTHi kkacie kkaciro kke kkekkaciro kkero kwa manUN mattana "
                      L"maNUro maNchi maNkhUM poko pota raNG sE sEchErEM ta taka tErE wa ro Uro") ||
               cjk_pair(s,n,L"eke haNthe",L"kkaciro sE sEchErEM") ||
               cjk_pair(s,n,L"e",L"sEchErEM") ||
               cjk_pair(s,n,L"e eke haNthe ro Uro",L"ta taka") ||
               cjk_pair(s,n,L"ro Uro",L"pota puthEpota sE ssE ssEpota");
    case 19: return cjk_in(s,n,L"a ya yE siyE iyE isiyE");
    case 20: return cjk_in(s,n,L"kwa wa na ina") ||
                    cjk_pair(s,n,L"ekesE UroputhE UrosE UrossE haNthesE roputhE rossE",L"wa") ||
                    !wcscmp(s,L"esEna");
    case 21: return !wcscmp(s,L"rako") || !wcscmp(s,L"irako");
    default: return 0;
    }
}

static inline int cjk_word_matches(int language, int slot, const wchar_t *s)
{
    size_t n=wcslen(s);
    if (!n || n>24 || !cjk_word_request(language,slot)) return 0;
    if (language!=RELOQ_ECI_KOREAN) return mandarin_word(slot,s,n);
    switch (slot) {
    case 12: return cjk_in(s,n,L"a aya E Eya ci ke kekkUM kinUN kiN ko toroK toroKkhUM");
    case 13: case 44: return ko_topic(s,n,slot==44);
    case 14: return ko_auxiliary(s,n);
    case 37: case 38: { /* paired post-vowel and post-coda variants */
        int coda=slot==38;
        if (cjk_in(s,n,coda?L"Uro UL":L"ro rUL")) return 1;
        if (coda && s[0]!=L'i') return 0;
        return cjk_in(s+coda,n-coda,L"na nama ra rako rasE raya raNG siyE yamaLro yE");
    }
    case 39: return cjk_in(s,n,L"maN ra sE ta taka to ya") ||
                    cjk_pair(s,n,L"sE",L"I N kEna maN maNi na nUN puthE puthEnUN puthEto "
                           L"rato to tUN tUNci tUNka ya yamaN yamaNi") ||
                    cjk_pair(s,n,L"ya",L"ci cimaN maN maNi");
    case 43: return cjk_in(s,n,L"UM M ki raki taki caki") ||
                    cjk_pair(s,n,L"U sE",L"raki") || cjk_pair(s,n,L"nUN N",L"taki");
    case 45: return cjk_in(s,n,L"Eti ELma ENce muE muES mwE mwES nuku nwi") ||
                    cjk_repeat(s,n,L"Eti ENce muES mwE nuku");
    default: return ko_case(slot,s,n);
    }
}
#endif
