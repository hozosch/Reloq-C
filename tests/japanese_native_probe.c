/* Test the same bounded lookup and candidate decoder used by the planner. */
#include <assert.h>
#include <stdio.h>
#include "dictsearch.c"

#ifdef JP_COMPOUND_HEAD
static unsigned boundary(const char *text, unsigned n)
{
    uint32_t offset = 0, span = japanese_words[0].size - 1;
    const uint8_t *end;
    unsigned tag = 0;
    for (unsigned i = 0; i < n; ++i) {
        const uint8_t *p = japanese_word_node(i, offset, span, ju_MakeUshort(text + 2*i),
                                              &offset, &span, &end, &tag);
        if (!p || (i + 1 == n && p == end)) return 0;
    }
    return tag;
}

static void check_boundaries(void)
{
    _Alignas(int32_t) uint8_t in[IC_BYTES] = {0};
    for (int i = 0; i < 4; ++i) IC_KIND_AT(in, i) = KIND_KANJI;
    /* 契約書, including the stand-alone reading of 約書. */
    memcpy(IC_CHAR(in, 0), "\x8c\x5f\x96\xf1\x8f\x91", 6);
    IC_COUNT_AT(in) = 3;
    unsigned tag = boundary(IC_CHAR(in, 1), 2);
    if (tag == JP_COMPOUND_TAIL) {
        assert(boundary(IC_CHAR(in, 0), 2) == JP_COMPOUND_HEAD);
        assert(jp_block_boundary(in, 1, 2, tag));
        assert(!jp_block_boundary(in, 0, 1, tag));
        IC_COUNT_AT(in) = 4;
        assert(!jp_block_boundary(in, 1, 2, tag));
        IC_KIND_AT(in, 3) = KIND_HIRAGANA;
        assert(jp_block_boundary(in, 1, 2, tag));
    }
    /* 小野田市 vs. 野田市 after a prefecture. */
    memcpy(IC_CHAR(in, 0), "\x8f\xac\x96\xec\x93\x63\x8e\x73", 8);
    IC_COUNT_AT(in) = 4;
    IC_KIND_AT(in, 3) = KIND_KANJI;
    unsigned place = boundary(IC_CHAR(in, 1), 3);
    if (place == JP_PLACE_NAME) {
        assert(jp_block_boundary(in, 1, 3, place));
        assert(!jp_block_boundary(in, 0, 2, place));
        memcpy(IC_CHAR(in, 0), "\x8c\xa7", 2);
        assert(!jp_block_boundary(in, 1, 3, place));
    }
    assert(place == JP_PLACE_NAME || tag == JP_COMPOUND_TAIL);
}
#endif

#ifdef JP_ISOLATED_READING
static void check_context_candidates(void)
{
    _Alignas(int32_t) uint8_t in[IC_BYTES] = {0};
    struct jp_candidate row = {0};
    IC_COUNT_AT(in) = 3;
    row.attributes[2] = JP_ISOLATED_READING;
    assert(!jp_context_candidate(in, 0, 0, &row));
    assert(!jp_context_candidate(in, 0, 1, &row));
    assert(!jp_context_candidate(in, 1, 2, &row));
    assert(jp_context_candidate(in, 0, 2, &row) && row.attributes[2] == 0);
    row.attributes[2] = JP_BEFORE_ENDING;
    assert(!jp_context_candidate(in, 0, 2, &row));
    IC_KIND_AT(in, 2) = KIND_KANJI;
    assert(!jp_context_candidate(in, 0, 1, &row));
    IC_KIND_AT(in, 2) = KIND_HIRAGANA;
    memcpy(IC_CHAR(in, 2), "\x82\xf0", 2); /* を in 調べを */
    assert(!jp_context_candidate(in, 0, 1, &row));
    memcpy(IC_CHAR(in, 2), "\x82\xe9", 2); /* る in 調べる */
    assert(jp_context_candidate(in, 0, 1, &row) && row.attributes[2] == 20);
    IC_COUNT_AT(in) = 1;
    row.attributes[2] = JP_ISOLATED_READING;
    assert(jp_context_candidate(in, 0, 0, &row) && row.attributes[2] == 0);
    row.attributes[2] = 126;
    assert(jp_context_candidate(in, 0, 0, &row) && row.attributes[2] == 126);
}
#endif

#ifdef JP_CIVIC
static void check_civic_compounds(void)
{
    _Alignas(int32_t) uint8_t in[IC_BYTES] = {0};
    struct jp_candidate row = {0};
    row.attributes[2] = JP_CIVIC;
    /* Do not take 富山県立 from 富山県立山町. */
    memcpy(IC_CHAR(in, 0), "\x95\x78\x8e\x52\x8c\xa7\x97\xa7\x8e\x52\x92\xac", 12);
    IC_COUNT_AT(in) = 6;
    for (int i = 0; i < 6; ++i) IC_KIND_AT(in, i) = KIND_KANJI;
    assert(!jp_context_candidate(in, 0, 3, &row));
    IC_COUNT_AT(in) = 5;
    assert(!jp_context_candidate(in, 0, 3, &row));
    IC_COUNT_AT(in) = 4;
    assert(jp_context_candidate(in, 0, 3, &row) && row.attributes[2] == 0);
    row.attributes[2] = JP_CIVIC;
    IC_COUNT_AT(in) = 6;
    memcpy(IC_CHAR(in, 4), "\x91\xe5\x8a\x77", 4); /* 大学 */
    assert(jp_context_candidate(in, 0, 3, &row) && row.attributes[2] == 0);
}
#endif

#ifdef JP_QUALIFIED_AREA
static void check_area_prefixes(void)
{
    _Alignas(int32_t) uint8_t in[IC_BYTES] = {0};
    unsigned count = sizeof(jp_area_prefixes) / sizeof(jp_area_prefixes[0]);
    for (unsigned id = 0; id < count; ++id) {
        struct jp_candidate row = {0};
        row.attributes[0] = id / 255;
        row.attributes[1] = id % 255;
        row.attributes[2] = JP_QUALIFIED_AREA;
        int n = jp_area_prefixes[id].chars;
        assert(n > 0 && n <= 10);
        IC_COUNT_AT(in) = n + 4;
        memcpy(IC_CHAR(in, 1), jp_area_prefixes[id].text, 2 * n);
        assert(!jp_context_candidate(in, 0, 2, &row));
        assert(!jp_context_candidate(in, n - 1, n + 1, &row));
        IC_CHAR(in, 1)[0] ^= 1;
        assert(!jp_context_candidate(in, n + 1, n + 3, &row));
        IC_CHAR(in, 1)[0] ^= 1;
        assert(jp_context_candidate(in, n + 1, n + 3, &row));
        assert(!row.attributes[0] && !row.attributes[1] && row.attributes[2] == 126);
    }
    struct jp_candidate invalid = {0};
    invalid.attributes[0] = count / 255;
    invalid.attributes[1] = count % 255;
    invalid.attributes[2] = JP_QUALIFIED_AREA;
    assert(!jp_context_candidate(in, 0, 2, &invalid));
}
#endif

#ifdef JP_NOUN_COMPOUNDS
static void check_compound_nouns(void)
{
    _Alignas(int32_t) uint8_t in[IC_BYTES] = {0};
    uint8_t speech[JP_MAX_MORAE];
    struct jp_candidate row;
    unsigned hira;
    for (int i = 0; i < 5; ++i) IC_KIND_AT(in, i) = KIND_KANJI;
    /* 注射器を. Keep the particle and any explicit longer match intact. */
    memcpy(IC_CHAR(in, 0), "\x92\x8d\x8e\xcb\x8a\xed\x82\xf0", 8);
    IC_KIND_AT(in, 3) = KIND_HIRAGANA;
    IC_COUNT_AT(in) = 4;
    assert(jp_compound_noun(in, 0, 2, &row, speech, &hira) == 3);
    assert(!hira && row.length == 4 && row.accent == 3 && row.morae == speech);
    assert(speech[3] == jp_mora(JP_K, JP_I) && !row.attributes[2]);
    assert(!jp_compound_noun(in, 0, 3, &row, speech, &hira));
    assert(!jp_compound_noun(in, -1, 0, &row, speech, &hira));
    assert(!jp_noun_root(in, 0, 5, 0, &row));
    IC_COUNT_AT(in) = 2;
    assert(!jp_compound_noun(in, 0, 2, &row, speech, &hira));

    /* 風邪薬 has グスリ. The suffix carries the accent. */
    memcpy(IC_CHAR(in, 0), "\x95\x97\x8e\xd7\x96\xf2", 6);
    IC_COUNT_AT(in) = 3;
    assert(jp_compound_noun(in, 0, 2, &row, speech, &hira) == 3);
    assert(!hira && row.length == 5 && row.accent == 3);
    assert(speech[2] == jp_mora(JP_G, JP_U) && speech[4] == jp_mora(JP_R, JP_I));

    /* 宇宙人 and 申立人 take different readings of the same ending. */
    memcpy(IC_CHAR(in, 0), "\x89\x46\x92\x88\x90\x6c", 6);
    assert(jp_compound_noun(in, 0, 2, &row, speech, &hira) == 3);
    assert(row.length == 5 && speech[3] == jp_mora(JP_J, JP_I));
    memcpy(IC_CHAR(in, 0), "\x90\x5c\x97\xa7\x90\x6c", 6);
    assert(jp_compound_noun(in, 0, 2, &row, speech, &hira) == 3);
    assert(row.length >= 2 && speech[row.length-2] == jp_mora(JP_N, JP_I));
    memcpy(IC_CHAR(in, 0), "\x8d\xc5\x8d\x82\x92\x6c", 6);
    assert(!jp_compound_noun(in, 0, 2, &row, speech, &hira));

    /* 明日頃 and 明後日頃 use different, suffix-specific roots. */
    memcpy(IC_CHAR(in, 0), "\x96\xbe\x93\xfa\x8d\xa0", 6);
    assert(jp_compound_noun(in, 0, 2, &row, speech, &hira) == 3);
    assert(row.length == 4 && row.accent == 3 && speech[1] == jp_mora(JP_S, JP_U));
    memcpy(IC_CHAR(in, 0), "\x96\xbe\x8c\xe3\x93\xfa\x8d\xa0", 8);
    IC_KIND_AT(in, 3) = KIND_KANJI;
    IC_COUNT_AT(in) = 4;
    assert(jp_compound_noun(in, 0, 3, &row, speech, &hira) == 4);
    assert(row.length == 6 && row.accent == 5 && speech[2] == YOMI_SOKUON);
    assert(!jp_compound_noun(in, 0, 4, &row, speech, &hira));

    /* 検索中 is in progress. 身体中 means throughout the body. */
    IC_COUNT_AT(in) = 3;
    memcpy(IC_CHAR(in, 0), "\x8c\x9f\x8d\xf5\x92\x86", 6);
    assert(jp_compound_noun(in, 0, 2, &row, speech, &hira) == 3);
    assert(row.length == 6 && !row.accent && speech[4] == jp_mora(JP_CH, JP_U));
    memcpy(IC_CHAR(in, 0), "\x90\x67\x91\xcc\x92\x86", 6);
    assert(jp_compound_noun(in, 0, 2, &row, speech, &hira) == 3);
    assert(row.length == 5 && !row.accent && speech[3] == jp_mora(JP_J, JP_U));

    /* Arrival, mechanics and the front of a garment are not simple joins. */
    memcpy(IC_CHAR(in, 0), "\x93\x96\x93\xfa\x92\x85", 6);
    assert(!jp_compound_noun(in, 0, 2, &row, speech, &hira));
    memcpy(IC_CHAR(in, 0), "\x93\xae\x97\xcd\x8a\x77", 6);
    assert(!jp_compound_noun(in, 0, 2, &row, speech, &hira));
    memcpy(IC_CHAR(in, 0), "\x91\x4f\x90\x67\x8d\xa0", 6);
    assert(!jp_compound_noun(in, 0, 2, &row, speech, &hira));

    /* Keep この先 alone, and release 先 in この先月末の. */
    memcpy(IC_CHAR(in, 0), "\x82\xb1\x82\xcc\x90\xe6\x8c\x8e\x96\x96\x82\xcc", 12);
    IC_KIND_AT(in, 0) = IC_KIND_AT(in, 1) = IC_KIND_AT(in, 5) = KIND_HIRAGANA;
    assert(!jp_noun_modifier(in, 0, &row));
    IC_COUNT_AT(in) = 6;
    assert(jp_noun_modifier(in, 0, &row));
    assert(row.length == 2 && !row.accent && row.attributes[2] == 12);
    memcpy(IC_CHAR(in, 0), "\x82\xc7", 2); /* どの */
    assert(jp_noun_modifier(in, 0, &row) && row.accent == 1);
    memcpy(IC_CHAR(in, 0), "\x82\xb1\x82\xcc\x93\xe0\x93\xfc\x8a\x7a\x82\xcc", 12);
    assert(!jp_noun_modifier(in, 0, &row));
    IC_KIND_AT(in, 0) = IC_KIND_AT(in, 1) = KIND_KANJI;

    /* 洋食器 ends in 食器. Do not lose the doubled consonant. */
    memcpy(IC_CHAR(in, 0), "\x97\x6d\x90\x48\x8a\xed", 6);
    IC_COUNT_AT(in) = 3;
    assert(!jp_compound_noun(in, 0, 2, &row, speech, &hira));
    /* No join in the middle of a kanji sequence. */
    memcpy(IC_CHAR(in, 0), "\x90\x56\x92\x8d\x8e\xcb\x8a\xed", 8);
    IC_COUNT_AT(in) = 4;
    IC_KIND_AT(in, 3) = KIND_KANJI;
    assert(!jp_compound_noun(in, 1, 3, &row, speech, &hira));

    /* お米が keeps the particle. お側 already has its own entry. */
    IC_COUNT_AT(in) = 3;
    IC_KIND_AT(in, 0) = IC_KIND_AT(in, 2) = KIND_HIRAGANA;
    memcpy(IC_CHAR(in, 0), "\x82\xa8\x95\xc4\x82\xaa", 6);
    assert(jp_compound_noun(in, 0, 1, &row, speech, &hira) == 2);
    assert(hira == 1 && row.length == 3 && !row.accent);
    memcpy(IC_CHAR(in, 0), "\x82\xa8\x91\xa4\x82\xaa", 6);
    assert(!jp_compound_noun(in, 0, 2, &row, speech, &hira));

    /* お言いつけ. A verb head can supply the reading but not the noun tag. */
    memcpy(IC_CHAR(in, 0), "\x82\xa8\x8c\xbe\x82\xa2\x82\xc2\x82\xaf", 10);
    IC_COUNT_AT(in) = 5;
    for (int i = 0; i < 5; ++i) IC_KIND_AT(in, i) = i == 1 ? KIND_KANJI : KIND_HIRAGANA;
    assert(jp_compound_noun(in, 0, 1, &row, speech, &hira) == 5);
    assert(hira == 4 && row.length == 5 && !row.attributes[2]);
    assert(speech[1] == jp_mora(JP_VOWEL, JP_I) && speech[2] == speech[1]);
}
#endif

#ifdef JP_VERB_HEAD
static void check_compound_verbs(void)
{
    _Alignas(int32_t) uint8_t in[IC_BYTES] = {0};
    uint8_t speech[JP_MAX_MORAE], head[] = {23, 24};
    unsigned chars = 2, hira = 1;
    struct jp_candidate row = {head, 2, 0, {JP_VERB_CONTINUE, 0, JP_VERB_HEAD}};
    /* 読み続ける. The grammar retains the final る. */
    memcpy(IC_CHAR(in, 0), "\x93\xc7\x82\xdd\x91\xb1\x82\xaf\x82\xe9", 10);
    IC_COUNT_AT(in) = 5;
    IC_KIND_AT(in, 4) = KIND_HIRAGANA;
    assert(!jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    row.attributes[1] = JP_VERB_CONTINUE;
    row.length = JP_MAX_MORAE;
    assert(!jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    row.length = 2;
    memcpy(IC_CHAR(in, 4), "\x82\xf0", 2); /* を */
    assert(!jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    memcpy(IC_CHAR(in, 4), "\x82\xe9", 2);
    assert(jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    assert(chars == 4 && hira == 2 && row.attributes[2] == 20);
    assert(row.length == 5 && row.accent == 5 && row.morae == speech);
    assert(!memcmp(speech, head, sizeof head));
    /* A clipped conditional 読み続けれ consumes the last mora. */
    chars = 2;
    hira = 1;
    row = (struct jp_candidate){head, 2, 0, {JP_VERB_CONTINUE, 0, JP_VERB_HEAD}};
    memcpy(IC_CHAR(in, 4), "\x82\xea", 2);
    IC_COUNT_AT(in) = 3;
    assert(!jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    IC_COUNT_AT(in) = 5;
    assert(jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    assert(chars == 5 && hira == 3 && row.length == 6 && speech[5] == JP_VERB_RE);
    /* 直 must be followed by a valid inflection, e.g. 読み直す. */
    chars = 2;
    hira = 1;
    memcpy(IC_CHAR(in, 2), "\x92\xbc\x82\xb7", 4);
    IC_KIND_AT(in, 3) = KIND_HIRAGANA;
    row = (struct jp_candidate){head, 2, 0, {127, 127, JP_VERB_HEAD}};
    IC_COUNT_AT(in) = 3;
    assert(!jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    IC_COUNT_AT(in) = 4;
    assert(jp_compound_verb(in, 0, &chars, &hira, &row, speech));
    assert(chars == 3 && row.attributes[2] == 21);
}
#endif

#ifdef JP_SCOPED_NAME
static void check_scoped_names(void)
{
    _Alignas(int32_t) uint8_t in[IC_BYTES] = {0};
    struct jp_candidate row = {0};
    row.attributes[1] = 2;
    row.attributes[2] = JP_SCOPED_NAME;
    IC_COUNT_AT(in) = 2;
    assert(!jp_context_candidate(in, 0, 1, &row));
    memcpy(IC_CHAR(in, 2), "\x82\xb3\x82\xf1\x82\xdb", 6); /* さんぽ */
    IC_COUNT_AT(in) = 3;
    assert(!jp_context_candidate(in, 0, 1, &row));
    IC_COUNT_AT(in) = 5;
    assert(!jp_context_candidate(in, 0, 1, &row));
    memcpy(IC_CHAR(in, 4), "\x82\xcd", 2); /* さんは */
    assert(jp_context_candidate(in, 0, 1, &row));
    assert(row.attributes[1] == 0 && row.attributes[2] == 126);
    row.attributes[1] = 1;
    row.attributes[2] = JP_SCOPED_NAME;
    assert(!jp_context_candidate(in, 0, 1, &row));
    IC_COUNT_AT(in) = 2;
    assert(jp_context_candidate(in, 0, 1, &row) && row.attributes[2] == 126);
    row.attributes[2] = JP_AFTER_STEM;
    assert(!jp_context_candidate(in, 0, 1, &row));
    IC_COUNT_AT(in) = 4;
    memcpy(IC_CHAR(in, 0), "\x83\x81\x83\x82\x8f\x91\x82\xab", 8); /* メモ書き */
    assert(jp_context_candidate(in, 2, 3, &row) && row.attributes[2] == 0);
    row.attributes[2] = JP_AFTER_STEM;
    memcpy(IC_CHAR(in, 1), "\x82\xf0", 2); /* を */
    assert(!jp_context_candidate(in, 2, 3, &row));
}
#endif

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
    assert(!japanese_word_node(0,0,japanese_words[0].size+1,0,&child,&span,&end,NULL));
    assert(!japanese_word_node(0,0x20000,4,0,&child,&span,&end,NULL));
    assert(!japanese_word_node(10,0,4,0,&child,&span,&end,NULL));
}

int main(void)
{
    int count;
    check_limits();
#ifdef JP_NOUN_COMPOUNDS
    check_compound_nouns();
#endif
#ifdef JP_VERB_HEAD
    check_compound_verbs();
#endif
#ifdef JP_SCOPED_NAME
    check_scoped_names();
#endif
#ifdef JP_ISOLATED_READING
    check_context_candidates();
#endif
#ifdef JP_CIVIC
    check_civic_compounds();
#endif
#ifdef JP_QUALIFIED_AREA
    check_area_prefixes();
#endif
#ifdef JP_COMPOUND_HEAD
    check_boundaries();
#endif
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
            p = japanese_word_node(level,offset,span,key,&offset,&span,&end,NULL);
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
