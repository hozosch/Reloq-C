/* Research-only lookup of independently sourced Japanese dictionary rows.
 * It is not connected to the speech engine. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_LEXICON_H
#define RELOQ_INDEPENDENT_JAPANESE_LEXICON_H

#include <stddef.h>
#include <stdint.h>

enum { RELOQ_JP_LEXICON_FIELDS = 14 };

typedef struct {
    const uint8_t *bytes;
    size_t size;
    uint32_t keys, records, index_offset, record_offset, pool_offset;
} ReloqJapaneseLexicon;

typedef struct { uint32_t first, count; } ReloqJapaneseLexiconRange;

/* Columns 1..14 of the source CSV. Surface spelling is the lookup key.
 * Fields include left/right connection IDs, cost, four POS fields,
 * inflection type and form, base form, reading, pronunciation, accent and
 * accent-connection information, in that order. Strings point into bytes. */
typedef struct { const char *field[RELOQ_JP_LEXICON_FIELDS]; } ReloqJapaneseLexiconRow;

/* Validates the full index and every string offset. The caller owns the
 * unchanged byte buffer for the entire lifetime of this read-only view. */
int reloq_jp_lexicon_init(ReloqJapaneseLexicon *dict, const void *bytes, size_t size);

/* Exact UTF-8 byte match: 1 found, 0 absent or invalid arguments. All source
 * variants remain in the returned range; no normalization or selection is
 * performed. The API is immutable and may be used by concurrent readers. */
int reloq_jp_lexicon_find(const ReloqJapaneseLexicon *dict, const char *key,
                          size_t length, ReloqJapaneseLexiconRange *range);
int reloq_jp_lexicon_row(const ReloqJapaneseLexicon *dict,
                         ReloqJapaneseLexiconRange range, uint32_t position,
                         ReloqJapaneseLexiconRow *row);
/* Longest UTF-8 surface key, for bounding prefix searches. */
size_t reloq_jp_lexicon_max_key_bytes(const ReloqJapaneseLexicon *dict);

#endif
