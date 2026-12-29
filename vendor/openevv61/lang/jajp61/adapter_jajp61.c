/* Japanese adapter storage. Keep the provider's existing stream names
 * and record layout. Japanese uses the native spelling rule and lexical
 * planner so there are no per-machine lookup sets or action arrays. */
#include <stdlib.h>
#include "delta.h"
#include "delta_rules_c.h"

/* The streams the language can open by name, and the
   dictionary it looks its words up in. */
static const char *const lfnames[] = {
    "pgmin",
    "pgmout",
    "cmdin",
    "cmdout",
    "prompt",
    "prmout",
    "wordsin",
    "cmdfile",
    "sprout",
    "consprout",
    "execfile",
    "errorout",
};

static const char dictfile[] = "jpn.ddl";

void jajp61_set_dict_new(delta_state *d) { d->set_store = EVV_REF(0); }
void jajp61_set_dict_delete(delta_state *d) { (void)d; }
void jajp61_act_dict_new(delta_state *d) { d->act_store = EVV_REF(0); }
void jajp61_act_dict_delete(delta_state *d) { (void)d; }

void jajp61_link_new(delta_state *d)
{
    d->fence_room = 49;

    d->fence_chars = EVV_REF(malloc(9));
    d->fence_chars_base = d->fence_chars;
    if (d->fence_chars == 0) { delta_delete(d); return; }
    d->fence_index = EVV_REF(malloc(9));
    d->fence_index_base = d->fence_index;
    if (d->fence_index == 0) { delta_delete(d); return; }
    d->fence_marks = EVV_REF(malloc(10));
    d->fence_marks_base = d->fence_marks;
    if (d->fence_marks == 0) { delta_delete(d); return; }

    d->nstmts = 9;
    d->lang_a = 1;
    d->lang_b = 2;
    d->lfnames = EVV_REF(delta_low_copy(lfnames, sizeof lfnames));
    d->nlfnames = 12;
    d->dictfile = EVV_REF(delta_low_copy(dictfile, sizeof dictfile));
    d->nsets = d->nactions = 0;
    d->sets = d->act_table = EVV_REF(0);
}

void jajp61_link_delete(delta_state *d)
{
    if (d == 0)
        return;
    free(EVV_AT(uint8_t *, d->fence_index_base));
    d->fence_index_base = EVV_REF(0);
    free(EVV_AT(uint8_t *, d->fence_chars_base));
    d->fence_chars_base = EVV_REF(0);
    free(EVV_AT(uint8_t *, d->fence_marks_base));
    d->fence_marks_base = EVV_REF(0);
}
