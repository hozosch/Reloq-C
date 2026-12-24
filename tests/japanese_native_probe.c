/* Test the same bounded lookup and candidate decoder used by the planner. */
#include <assert.h>
#include <stdio.h>
#include "dictsearch.c"

static void check_limits(void)
{
    struct jp_candidate row;
    const uint8_t invalid[] = {0x20,0,0,0,254,254};
    const uint8_t tagged[] = {0x20,0,0,0,JP_COMPAT_ACCENT+15,0,0};
    const uint8_t single[] = {0x10,0,0,0,JP_COMPAT_ACCENT,0,0};
    const uint8_t nested[] = {0x10,0,0,0,JP_COMPAT_ACCENT,JP_COMPAT_ACCENT,0};
    for (size_t n = 0; n < sizeof tagged; ++n)
        assert(!jp_read_candidate(tagged, tagged+n, &row));
    assert(jp_read_candidate(tagged, tagged+sizeof tagged, &row) == tagged+sizeof tagged);
    assert(row.length == 2 && row.accent == 15);
    assert(!jp_read_candidate(single, single+sizeof single-1, &row));
    assert(jp_read_candidate(single, single+sizeof single, &row) == single+sizeof single);
    assert(row.length == 1 && row.accent == 0);
    assert(!jp_read_candidate(nested, nested+sizeof nested, &row));
    const uint8_t reserved[] = {0x38,0,0,0,0,0};
    const uint8_t separator[] = {255,0,0,0,0};
    const uint8_t bad_pitch[] = {2,16,0,0,0,0,0};
    assert(!jp_read_candidate(separator, separator+sizeof separator, &row));
    assert(!jp_read_candidate(reserved, reserved+sizeof reserved, &row));
    assert(!jp_read_candidate(bad_pitch, bad_pitch+sizeof bad_pitch, &row));
    for (unsigned mask = 0; mask <= 7; ++mask) {
        uint8_t sample[] = {0x20 | mask,0,0,0,0,0};
        unsigned n = 6 - (mask & 1) - ((mask >> 1) & 1) - (mask >> 2);
        for (size_t i = 0; i < n; ++i)
            assert(!jp_read_candidate(sample, sample+i, &row));
    }
    for (unsigned n = 16; n <= JP_MAX_MORAE; ++n) {
        uint8_t compound[] = {((n - 15) << 4) | 8,0,0,0,JP_COMPAT_ACCENT,0,0};
        for (size_t i = 0; i < sizeof compound; ++i)
            assert(!jp_read_candidate(compound, compound+i, &row));
        assert(jp_read_candidate(compound, compound+sizeof compound, &row) ==
               compound+sizeof compound);
        assert(row.length == n);
    }
    const uint8_t short_ext[] = {0,0,0,0,0};
    const uint8_t bad_length[] = {0,0xf0,0,0,0};
    const uint8_t short_inline[] = {3,0,0,0,1,2};
    for (size_t n = 0; n <= sizeof invalid; ++n)
        assert(!jp_read_candidate(invalid, invalid+n, &row));
    assert(!jp_read_candidate(short_ext, short_ext+sizeof short_ext, &row));
    assert(!jp_read_candidate(bad_length, bad_length+sizeof bad_length, &row));
    assert(!jp_read_candidate(short_inline, short_inline+sizeof short_inline, &row));
    const uint8_t *end;
    uint32_t child, span;
    assert(!japanese_word_node(0,0,japanese_words[0].size+1,0,&child,&span,&end));
    assert(!japanese_word_node(0,0x20000,4,0,&child,&span,&end));
    assert(!japanese_word_node(10,0,4,0,&child,&span,&end));
}

int main(void)
{
    int count;
    check_limits();
    for (unsigned key=0; key<=65535; ++key)
        putchar(jp_geminating_stem((uint16_t)key));
    while ((count = getchar()) != EOF) {
        uint8_t text[20];
        if (count < 1 || count > 10 || fread(text,2,count,stdin) != (size_t)count)
            return 1;
        uint32_t offset = 0, span = japanese_words[0].size-1;
        const uint8_t *p = NULL, *end = NULL;
        for (int level = 0; level < count; ++level) {
            uint16_t key = (uint16_t)(256u*text[2*level] + text[2*level+1]);
            p = japanese_word_node(level,offset,span,key,&offset,&span,&end);
            if (!p) break;
        }
        while (p && p < end) {
            struct jp_candidate row;
            unsigned mask = *p & 7;
            int external = *p >= 16;
            int prefix = 4 - (mask & 1) - ((mask >> 1) & 1) - (mask >> 2);
            if (external) {
                if (end-p > prefix && p[prefix] >= JP_COMPAT_ACCENT) external = 2;
                external += mask * 4;
            }
            p = jp_read_candidate(p, end, &row);
            if (!p) return 2;
            putchar(row.length);
            putchar(external);
            putchar(row.accent);
            fwrite(row.attributes, 1, 3, stdout);
            fwrite(row.morae, 1, row.length, stdout);
        }
        putchar(0);
    }
    return ferror(stdin) || ferror(stdout);
}
