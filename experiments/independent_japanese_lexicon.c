/* Portable, bounds-checked reader for the experimental NAIST-JDIC index. */
#include "independent_japanese_lexicon.h"
#include <string.h>

enum { HEADER_SIZE = 68, INDEX_SIZE = 12, RECORD_SIZE = 56, VERSION = 1 };
static const uint8_t magic[8] = {'R','J','P','D','I','C','T','1'};

static uint32_t read32(const uint8_t *p)
{
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
           ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static const char *pool_string(const ReloqJapaneseLexicon *dict,
                               uint32_t offset, size_t *length)
{
    size_t available = dict->size - dict->pool_offset;
    const uint8_t *start, *end;
    if (offset >= available) return NULL;
    start = dict->bytes + dict->pool_offset + offset;
    end = memchr(start, 0, available - offset);
    if (!end) return NULL;
    if (length) *length = (size_t)(end - start);
    return (const char *)start;
}

static int order(const char *a, size_t an, const char *b, size_t bn)
{
    size_t common = an < bn ? an : bn;
    int result = memcmp(a, b, common);
    if (result) return result;
    return an < bn ? -1 : an > bn ? 1 : 0;
}

int reloq_jp_lexicon_init(ReloqJapaneseLexicon *dict, const void *input, size_t size)
{
    ReloqJapaneseLexicon d;
    const uint8_t *bytes = input;
    uint64_t records_offset, pool_offset;
    uint32_t expected_first = 0;
    const char *previous = NULL;
    size_t previous_len = 0;
    if (!dict) return 0;
    memset(dict, 0, sizeof *dict);
    if (!bytes || size < HEADER_SIZE || size > UINT32_MAX ||
        memcmp(bytes, magic, sizeof magic) || read32(bytes + 8) != VERSION)
        return 0;
    d.bytes = bytes;
    d.size = size;
    d.keys = read32(bytes + 12);
    d.records = read32(bytes + 16);
    d.index_offset = read32(bytes + 20);
    d.record_offset = read32(bytes + 24);
    d.pool_offset = read32(bytes + 28);
    records_offset = (uint64_t)HEADER_SIZE + (uint64_t)d.keys * INDEX_SIZE;
    pool_offset = records_offset + (uint64_t)d.records * RECORD_SIZE;
    if (d.index_offset != HEADER_SIZE || records_offset != d.record_offset ||
        pool_offset != d.pool_offset || pool_offset >= size || read32(bytes + 32) != size ||
        bytes[d.pool_offset] != 0 || bytes[size - 1] != 0)
        return 0;
    for (uint32_t i = 0; i < d.keys; ++i) {
        const uint8_t *item = bytes + d.index_offset + (size_t)i * INDEX_SIZE;
        uint32_t first = read32(item + 4), count = read32(item + 8);
        size_t length = 0;
        const char *current = pool_string(&d, read32(item), &length);
        if (!current || !length || !count || first != expected_first ||
            count > d.records - expected_first ||
            (previous && order(previous, previous_len, current, length) >= 0))
            return 0;
        expected_first += count;
        previous = current;
        previous_len = length;
    }
    if (expected_first != d.records) return 0;
    for (uint32_t i = 0; i < d.records; ++i) {
        const uint8_t *entry = bytes + d.record_offset + (size_t)i * RECORD_SIZE;
        for (unsigned j = 0; j < RELOQ_JP_LEXICON_FIELDS; ++j)
            if (!pool_string(&d, read32(entry + 4*j), NULL)) return 0;
    }
    *dict = d;
    return 1;
}

int reloq_jp_lexicon_find(const ReloqJapaneseLexicon *d, const char *key,
                          size_t length, ReloqJapaneseLexiconRange *range)
{
    uint32_t low = 0, high;
    if (!d || !d->bytes || !key || !length || !range) return 0;
    high = d->keys;
    while (low < high) {
        uint32_t mid = low + (high - low) / 2;
        const uint8_t *item = d->bytes + d->index_offset + (size_t)mid * INDEX_SIZE;
        size_t stored_len = 0;
        const char *stored = pool_string(d, read32(item), &stored_len);
        int cmp;
        if (!stored) return 0;
        cmp = order(key, length, stored, stored_len);
        if (cmp > 0) low = mid + 1;
        else if (cmp < 0) high = mid;
        else {
            range->first = read32(item + 4);
            range->count = read32(item + 8);
            return 1;
        }
    }
    return 0;
}

int reloq_jp_lexicon_row(const ReloqJapaneseLexicon *d,
                         ReloqJapaneseLexiconRange range, uint32_t position,
                         ReloqJapaneseLexiconRow *row)
{
    const uint8_t *entry;
    if (!d || !d->bytes || !row || position >= range.count ||
        range.first > d->records || range.count > d->records - range.first)
        return 0;
    entry = d->bytes + d->record_offset + (size_t)(range.first + position) * RECORD_SIZE;
    for (unsigned i = 0; i < RELOQ_JP_LEXICON_FIELDS; ++i) {
        row->field[i] = pool_string(d, read32(entry + 4*i), NULL);
        if (!row->field[i]) return 0;
    }
    return 1;
}

size_t reloq_jp_lexicon_max_key_bytes(const ReloqJapaneseLexicon *d)
{
    size_t maximum = 0;
    if (!d || !d->bytes) return 0;
    for (uint32_t i = 0; i < d->keys; ++i) {
        const uint8_t *item = d->bytes + d->index_offset + (size_t)i * INDEX_SIZE;
        size_t length = 0;
        if (!pool_string(d, read32(item), &length)) return 0;
        if (length > maximum) maximum = length;
    }
    return maximum;
}
