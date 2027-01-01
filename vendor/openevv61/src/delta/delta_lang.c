/* Per-thread language selection and machine ownership. The native
 * registry supplies each built-in language and its public ECI ID. */
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "delta.h"
#include "evv_arena.h"

/* Several workers can request their first language at once. Publish the
 * catalog only after all parent tables and dependent adapters are bound. */
static void bind(void)
{
    static atomic_int state;
    if (atomic_load_explicit(&state, memory_order_acquire) == 2)
        return;
    int expected = 0;
    if (atomic_compare_exchange_strong(&state, &expected, 1)) {
        delta_lang_bind_all();
        atomic_store_explicit(&state, 2, memory_order_release);
    } else {
        while (atomic_load_explicit(&state, memory_order_acquire) != 2) {}
    }
}

/* What this thread is speaking. The reading and the setting are inline in
   the header, since every reach for a table of the language goes through
   them; the header says why, and says which paths set one. */
__thread const delta_language *delta_lang_current = 0;

/* The half that cannot be inline, and it never comes back: every path that
   runs the machine sets a language first, so nothing in force here is a
   language to guess at, it is a path nobody thought about. */
void delta_lang_none(void)
{
    fprintf(stderr, "evv: a table of the language was read with no"
            " language in force\n");
    abort();
}

const delta_language *delta_lang_by_id(int32_t id)
{
    int i;

    bind();
    for (i = 0; delta_languages[i] != 0; i++)
        if (delta_languages[i]->id == id)
            return delta_languages[i];
    return 0;
}

/* ---- a machine and the language that made it ------------------------- */

/* In front of the state rather than inside it. The state is IBM's layout
   from its first byte -- the rules address the globals as offsets from it,
   and the language says how far those run -- so a word of ours anywhere
   inside would land on something. Sixteen bytes so that what follows keeps
   whatever alignment the arena gave the block. */
typedef struct {
    const delta_language *lang;
    void                 *pad;
} delta_head;

delta_state *delta_lang_alloc(const delta_language *l)
{
    delta_head *h;

    if (l == 0 || !l->layout)
        return 0;

    bind();
    h = malloc(sizeof *h + delta_storage_size(l->layout));
    if (h == 0)
        return 0;

    h->lang = l;
    h->pad  = 0;
    return (delta_state *)(h + 1);
}

void delta_lang_free(delta_state *d)
{
    if (d != 0)
        free((delta_head *)d - 1);
}

const delta_language *delta_lang_of(const struct delta_state *d)
{
    return d != 0 ? ((const delta_head *)d)[-1].lang : 0;
}
