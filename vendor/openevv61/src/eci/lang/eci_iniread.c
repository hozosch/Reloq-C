/* Compatibility iterator for the provider's language list. There is no
 * settings file or assembled text buffer. Each reader has its own cursor.
 * The section names are immutable because callers keep earlier results
 * while walking the rest of the list. */
#include "eci_synththread.h"
#include "evv_abi.h"
#include "eci_engine.h"
#include "delta_lang.h"
#include "reloq61_catalog.h"

THIS IniFileReader *ini_ctor(IniFileReader *r)
{
    /* Ensure the adapters are bound before consumers access their IDs. */
    (void)delta_lang_by_id(reloq61_locales[0].id);
    r->text=0;
    r->room=r->unused_08=r->at=r->size=0;
    while(reloq61_locales[r->size].id)++r->size;
    return r;
}

THIS void ini_dtor(IniFileReader *r)
{
    r->size=0;
}

THIS const char *ini_getNextSection(IniFileReader *r)
{
    if(r->at<0||r->at>=r->size)return 0;
    return reloq61_locales[r->at++].section;
}

THIS const char *ini_getFirstSection(IniFileReader *r)
{
    r->at=0;
    return ini_getNextSection(r);
}

/* No optional external engines, concatenative datasets, callback flags
 * or visual mouth-shape records are registered by ReLoq. Voice controls
 * and phonetic text are supplied directly by the native interfaces. */
THIS char *ini_getString(IniFileReader *r,const char *section,const char *key)
{
    (void)r;(void)section;(void)key;
    return 0;
}

ALIAS("??0IniFileReader@@QAE@XZ", "ini_ctor");
ALIAS("??1IniFileReader@@QAE@XZ", "ini_dtor");
ALIAS("?getFirstSection@IniFileReader@@QAEPBDXZ", "ini_getFirstSection");
ALIAS("?getNextSection@IniFileReader@@QAEPBDXZ", "ini_getNextSection");
ALIAS("?getString@IniFileReader@@QAEPBDPBD0@Z", "ini_getString");
