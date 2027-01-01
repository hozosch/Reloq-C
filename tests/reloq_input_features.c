/* Exercise the native writer and initialization path with real dialect tables. */
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "delta.h"

__thread const delta_language *delta_lang_current;
void delta_lang_none(void) { abort(); }

static void record(const uint8_t *bytes, size_t count)
{
    if (fwrite(bytes, 1, count, stdout) != count)
        abort();
}

static void probe(delta_stmt *table, void (*bind)(void), unsigned count)
{
    const delta_language language = {.stmtbl = table};
    const delta_language *previous = delta_lang_set(&language);
    uint8_t data[128];
    const uint8_t sample[] = {0x17, 0x4a, 0xb5, 0xe9};
    bind();
    for (unsigned stream = 0; stream < count; ++stream) {
        const delta_stmt *entry = &table[stream];
        if ((unsigned)entry->length > sizeof data - 2)
            abort();
        for (int field = 0; field < entry->nfields; ++field) {
            /* Unaligned storage with a canary on either end. */
            memset(data, 0xcc, sizeof data);
            delta_record_write(entry, field, data + 1, sample);
            record(data, entry->length + 2);
        }
        if (!entry->variants)
            continue;
        if ((entry->variant_index != NULL) != (stream == 1) ||
            entry->fields[0].kind != DK_UBYTE)
            abort();
        for (int i = 0; i < (stream == 1 ? 256 : entry->fields[0].nvalues); ++i) {
            uint8_t id = (uint8_t)i;
            memset(data, 0xcc, sizeof data);
            vinitflds(NULL, (uint8_t)stream, data + 1, &id);
            record(data, entry->length + 2);
        }
    }
    delta_lang_set(previous);
}

#define CHECK(tag, count) do {                       \
    extern delta_stmt tag##_vstmtbl[];                \
    extern void tag##_viasizes(void);                 \
    probe(tag##_vstmtbl, tag##_viasizes, count);      \
} while (0)

int main(void)
{
#include "check_input.inc"
    return 0;
}
