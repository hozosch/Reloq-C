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

/* The Mandarin reader adds one word byte and one phone byte for its
   embedded English runs. These are installed after the static adapters. */
extern delta_stmt enus61_vstmtbl[], zhcn61_vstmtbl[];
extern int reloq_zhcn61_bank_init(void);

const delta_language *delta_lang_by_id(int32_t id)
{
    static const delta_language english = {.stmtbl = enus61_vstmtbl};
    if (id != 0x10000)
        abort();
    return &english;
}

static void check_bank_byte(const delta_stmt *entry, int field, int offset)
{
    uint8_t bytes[32];
    const uint8_t sample[] = {1, 2, 3, 4};
    if (entry->nfields != field + 1 || entry->fields[field].kind != DK_UBYTE ||
        entry->field_offset[field] != offset)
        abort();
    memset(bytes, 0xcc, sizeof bytes);
    delta_record_write(entry, field, bytes + 1, sample);
    for (int i = 0; i < (int)sizeof bytes; ++i)
        if (bytes[i] != (i == offset + 1 ? 1 : 0xcc))
            abort();
}

int main(void)
{
#include "check_input.inc"
    const delta_language mandarin = {.stmtbl = zhcn61_vstmtbl};
    const delta_language *previous = delta_lang_set(&mandarin);
    for (int pass = 0; pass < 2; ++pass) {
        if (reloq_zhcn61_bank_init())
            abort();
        check_bank_byte(&zhcn61_vstmtbl[4], 10, 9);
        check_bank_byte(&zhcn61_vstmtbl[2], 14, 11);
    }
    delta_lang_set(previous);
    return 0;
}
