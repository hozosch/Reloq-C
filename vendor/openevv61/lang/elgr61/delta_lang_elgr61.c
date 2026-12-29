/* Greek owns a language identity and state. The Castilian acoustic rules and
 * immutable tables are shared; character names are replaced inside its native
 * text analysis, rather than added to the caller's input. */
#include "delta_lang.h"
extern delta_language delta_lang_eses61;
delta_language delta_lang_elgr61;
void delta_lang_bind_elgr61(void)
{
    delta_lang_elgr61=delta_lang_eses61;
    delta_lang_elgr61.tag="elgr61";
    delta_lang_elgr61.name="Greek";
}
