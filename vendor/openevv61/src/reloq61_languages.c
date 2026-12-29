/* One catalog for language binding, enumeration and voice initialization.
 * IDs come from ReLoq's public API. The internal section spelling is used
 * only by callers of the old language iterator. Bind parents before the
 * adapters that share their analysis state. */
#include "delta_lang.h"
#include "reloq61_catalog.h"
#include "reloq_eci.h"

#define LOCALES(X) \
    X(enus61, ENGLISH,          "[1.0]") \
    X(dede61, GERMAN,           "[4.0]") \
    X(ptbr,   PORTUGUESE_BRAZIL,"[7.0]") \
    X(fifi,   FINNISH,          "[9.0]") \
    X(engb61, ENGLISH_BRITAIN,  "[1.1]") \
    X(eses61, SPANISH_SPAIN,    "[2.0]") \
    X(esmx61, SPANISH_MEXICO,   "[2.1]") \
    X(frfr61, FRENCH_FRANCE,    "[3.0]") \
    X(frca61, FRENCH_CANADA,    "[3.1]") \
    X(itit61, ITALIAN,          "[5.0]") \
    X(jajp61, JAPANESE,         "[8.0]") \
    X(kokr61, KOREAN,           "[10.0]") \
    X(zhcn61, CHINESE_CHINA,    "[6.0]") \
    X(zhtw61, CHINESE_TAIWAN,   "[6.1]") \
    X(elgr61, GREEK,            "[18.0]") \
    X(anar61, ARAGONESE,        "[19.0]") \
    X(caes61, CATALAN,          "[20.0]")

#define DECLARE(tag,code,section) \
    extern delta_language delta_lang_##tag; \
    void delta_lang_bind_##tag(void);
LOCALES(DECLARE)
#undef DECLARE

#define MODULE(tag,code,section) &delta_lang_##tag,
const delta_language *const delta_languages[] = { LOCALES(MODULE) 0 };
#undef MODULE

#define LOCALE(tag,code,section) { RELOQ_ECI_##code, section },
const struct reloq61_locale reloq61_locales[] = { LOCALES(LOCALE) {0,0} };
#undef LOCALE

void delta_lang_bind_all(void)
{
#define BIND(tag,code,section) \
    delta_lang_bind_##tag(); \
    delta_lang_##tag.id=RELOQ_ECI_##code; \
    delta_lang_##tag.library_name="ReLoq " #tag;
    LOCALES(BIND)
#undef BIND
}

int reloq61_language_supported(int language)
{
    for(const struct reloq61_locale *p=reloq61_locales;p->id;++p)
        if(p->id==language)return 1;
    return 0;
}
