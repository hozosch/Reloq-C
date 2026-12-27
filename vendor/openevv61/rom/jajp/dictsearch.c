/* Japanese candidate search. The active Japanese lexical path is
 * japanese_word_candidates. The previous normal, kana, single-kanji and
 * single-kanji kana dictionaries and their access paths have been removed.
 * Latin input uses spelling rules, CMUdict, Katakana readings and
 * case-sensitive prefixes. */
#include <string.h>
#include "jprom.h"
#include "reloq_japanese_counter.h"
#include "reloq_japanese_encoding.h"
#include "reloq_japanese_numerals.h"
#include "reloq_english_ow.inc"
#include "reloq_japanese_mora.h"
#include "reloq_japanese_latin.h"
#include "reloq_japanese_english.h"
#include "dictsearch.h"
#include "reloq_japanese_function_index.h"
#include "reloq_japanese_lookup.h"
#include "txtanal.h"
#include "japanese_words.inc"
#include "reloq_japanese_naist.inc"

/* Reaching a field. The block is bytes and these say how to read one, at the
   offsets rom/jajp/dictsearch.h works out. */
#define DS_AT(d, off)      ((uint8_t *)(d) + (off))
#define DS_B(d, off)       (*(uint8_t *)DS_AT(d, off))
#define DS_W(d, off)       (*(int16_t *)DS_AT(d, off))
#define DS_L(d, off)       (*(int32_t *)DS_AT(d, off))
#define DS_P(d, off)       (*(void **)DS_AT(d, off))

/* DS_INPUTCHAR is a four-byte-aligned member on 64-bit hosts. */
static inline uint8_t *search_input(const void *d)
{
    uint8_t *input;
    memcpy(&input, (const uint8_t *)d + DS_INPUTCHAR, sizeof input);
    return input;
}
#define DS_INPUT(d)        search_input(d)
#define DS_OWNER_OF(d)     ((uint8_t *)DS_P(d, DS_OWNER_AT))

#define DS_ENTRY_AT(d, i)  DS_AT(d, DS_ENTRY + (i) * DS_ENTRY_SIZE)

/* And into a candidate entry, which is the same thirty-two bytes whether it
   lives in the array or on the caller's stack. */
#define DE_B(e, off)       (*((uint8_t *)(e) + (off)))
#define DE_W(e, off)       (*(int16_t *)((uint8_t *)(e) + (off)))
#define DE_U(e, off)       (*(uint16_t *)((uint8_t *)(e) + (off)))
#define DE_L(e, off)       (*(int32_t *)((uint8_t *)(e) + (off)))

/* And into the input reader, whose own file will name these properly. */
#define IC_CHAR(in, i)     ((char *)((in) + IC_TEXT + (i) * 2))
#define IC_KIND_AT(in, i)  (*(int32_t *)((in) + IC_KIND + (i) * 4))
#define IC_OFFSET_AT(in, i) (*(int16_t *)((in) + IC_OFFSET + (i) * 2))
#define IC_MARK_AT(in, i)  (*(int32_t *)((in) + IC_MARK + (i) * 4))
#define IC_COUNT_AT(in)    (*(int16_t *)((in) + IC_COUNT))
#define IC_LENGTH_AT(in)   (*(int16_t *)((in) + IC_LENGTH))

/* And the one character that is neither a letter nor a kana but belongs to an
   English word all the same. It sits in the Roman-numeral range, which is why
   the walk over letters has to name it rather than test a class. */
static const char ENG_ROMAN_MARK[] = "\xfa\x56";

/* What a candidate entry can hold itself before the reading has to go into
   the owner's long-word store. */
#define KANA_INLINE     9

/* The second byte of the first hiragana and of the first katakana, which is
   what a kana's yomi index is measured from. */
#define HIRAGANA_BASE   0x9f
#define KATAKANA_BASE   0x40

/* The code that stands for a doubled consonant, which is what a small tsu
   becomes when there is nothing for it to double. */
#define YOMI_SOKUON     0xfd

/* A Japanese word is found by its written characters. Each level contains
   sorted character records and the next level's bounded range. Reading data
   is immutable. Latin words use a separate generated index. */
static const uint8_t *japanese_word_node(unsigned level,uint32_t offset,
    uint32_t span,uint16_t key,uint32_t *child,uint32_t *child_span,
    const uint8_t **limit, unsigned *tag)
{
#ifndef JP_COMPOUND_HEAD
    (void)tag;
#endif
    if(level>=10||span<2)return NULL;
    const struct jp_word_bank *bank=japanese_words+level;
    if(!bank->data||offset>bank->size||span>bank->size-offset)return NULL;
    /* The two CP932 lead-byte ranges fit into six bits. Check the
       actual two-byte key as well, so invalid aliases cannot match. */
    if (!level) {
        unsigned bucket = key & 0x3fff;
        uint32_t first = jp_root_starts[bucket], end = jp_root_starts[bucket+1];
        if (offset || first >= end || end > span) return NULL;
        offset = first;
        span = end - first;
    }
    const uint8_t *data=bank->data+offset;
    size_t low=0,high=span-1;
    while(low<high) {
        size_t mid=level ? low+(high-low)/2 : 0,node=mid;
        while(node&&data[node]!=255)--node;
        if(data[node]!=255||node+3>=span)return NULL;
        unsigned here=(unsigned)data[node+1]*256+data[node+2];
        if(here==key) {
            size_t at=node+3;unsigned counts=data[at++];
#ifdef JP_COMPOUND_HEAD
            if (tag) *tag = counts & 0x88;
            counts &= 0x77;
#endif
            unsigned a=counts>>4,b=counts&15;
            if(a>4||b>4||at+a+b>span)return NULL;
            *child=0;*child_span=0;
            while(a--)*child=(*child<<7)+data[at++];
            while(b--)*child_span=(*child_span<<7)+data[at++];
            const uint8_t *next = memchr(data+at, 255, span-at);
            *limit = next ? next : data+span;
            return data+at;
        }
        if(!level)return NULL;
        if(here>key)high=node;
        else {
            size_t next=mid;
            while(next<span&&data[next]!=255)++next;
            if(next<=low||next>=span)return NULL;
            low=next;
        }
    }
    return NULL;
}

/* Each node contains a bounded list of candidates.
 * Headers 1..15 store an inline length and are followed by an accent.
 * Bit 3 adds 15 to an external length for long compounds.
 * External records use N in the high nibble and a 3-bit mask indicating
 * which of the planner fields come from the source profile. Explicit
 * fields precede an optional pitch override and the base-255 reference. */
struct jp_candidate {
    const uint8_t *morae;
    unsigned length, accent;
    uint8_t attributes[3];
};

static const uint8_t *jp_read_candidate(const uint8_t *p, const uint8_t *end,
                                       struct jp_candidate *out)
{
    if (end - p < 3) return NULL;
    unsigned header = *p++;
    unsigned n = header >> 4;
    if (!n) {
        unsigned detail = *p++;
        n = header;
        if (!n || detail > 15 || n > TA_LONGWORD_SIZE ||
            (size_t)(end - p) < 3 + n) return NULL;
        out->accent = detail & 15;
        memcpy(out->attributes, p, 3);
        out->length = n;
        out->morae = p + 3;
        return p + 3 + n;
    }
    if (header & 8) n += 15;
    if (n > JP_MAX_MORAE || n > TA_LONGWORD_SIZE) return NULL;
    unsigned mask = header & 7;
    const uint8_t *explicit_fields = p;
    unsigned count = 3 - (mask & 1) - ((mask >> 1) & 1) - (mask >> 2);
    if ((size_t)(end - p) < count + 2) return NULL;
    p += count;
    unsigned index = *p++, accent = 255;
    if (index >= JP_COMPAT_ACCENT) {
        accent = index - JP_COMPAT_ACCENT;
        if (accent > 15 || end - p < 2) return NULL;
        index = *p++;
        if (index >= JP_COMPAT_ACCENT) return NULL;
    }
    if (*p == 255) return NULL;
    index = index * 255 + *p++;
    const struct jp_word_bank *table = &jp_naist[n];
    unsigned offset = index * (n + 1);
    if (offset + n + 1 > table->size) return NULL;
    unsigned profile = table->data[offset] * 4u;
    if (profile + 4 > jp_traits[n].size) return NULL;
    const uint8_t *fields = jp_traits[n].data + profile;
    for (unsigned i = 0; i < 3; ++i) {
        unsigned value = (mask & (1u << i)) ? fields[i] : *explicit_fields++;
        if (value == 255) return NULL;
        out->attributes[i] = (uint8_t)value;
    }
    out->accent = accent == 255 ? fields[3] : accent;
    if (out->accent > n && out->accent > 15) return NULL;
    out->length = n;
    out->morae = table->data + offset + 1;
    return p;
}

/* A lone kanji followed by って may be the stem of a verb taking
 * the geminated te-form. Look for an eligible inflection among all
 * analyses of the written character, even if this path chose a noun.
 * The root lookup is indexed by the two input bytes. */
int jp_geminating_stem(uint16_t key)
{
    if (key < 0x889f || (key > 0x9ffc && key < 0xe040) || key > 0xeaa4) return 0;
    uint32_t child, span;
    const uint8_t *end;
    const uint8_t *p=japanese_word_node(0,0,japanese_words[0].size-1,key,&child,&span,&end,NULL);
    while (p && p<end) {
        struct jp_candidate row;
        p=jp_read_candidate(p,end,&row);
        if (!p) return 0;
        switch (row.attributes[2]) {
        case 7: case 8: case 26: /* godan R, W, T */
        case 30: case 32: case 37: case 46: case 52: case 57: case 73:
            /* Mixed inflections and ambiguous roots. Six compatibility
             * exceptions retain the independent particle analysis. */
            switch (reloq_jp_sjis_pair_to_unicode((uint8_t)(key>>8),(uint8_t)key)) {
            case u'痺': case u'護': case u'起': case u'還': case u'重': case u'騙':
                return 0;
            }
            return 1;
        }
    }
    return 0;
}

static int japanese_add_candidate(void *d, int slot, int16_t at, unsigned chars,
                                  unsigned hira, const struct jp_candidate *candidate)
{
    if (slot < 0 || slot >= DS_ENTRY_N) return 0;
    unsigned len = candidate->length;
    if (len > KANA_INLINE && DS_OWNER_OF(d)[TA_LONGWORDS] >= TA_LONGWORD_N) return 0;
    const uint8_t *in = DS_INPUT(d);
    uint8_t *e = DS_ENTRY_AT(d, slot);
    DE_W(e, DE_ACCENT) = (int16_t)candidate->accent;
    DE_B(e, DE_KANALEN) = (uint8_t)len;
    DE_B(e, DE_CHARS) = (uint8_t)chars;
    DE_B(e, DE_HIRAGANA) = (uint8_t)hira;
    DE_B(e, DE_ATTR) = candidate->attributes[0];
    DE_B(e, DE_ATTR2) = candidate->attributes[1];
    DE_B(e, DE_POS) = candidate->attributes[2];
    if (len > KANA_INLINE)
        ds_SetLongWord(d, (int16_t)len, e, (uint8_t *)candidate->morae);
    else
        memcpy(e + DE_KANA, candidate->morae, len);
    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
    DE_L(e, DE_COST) = 0;
    if (len == hira && len < 4 && !DE_B(e, DE_POS)) DE_B(e, DE_ATTR2) |= 0x41;
    return 1;
}

/* Family names whose readings do not follow from the individual kanji.
 * Offer the complete spelling to the normal planner, preserving source
 * characters and positions. The kana mark follows the accented mora. */
static int japanese_family_name(void *d, int slot, int16_t at)
{
    const uint8_t *in = DS_INPUT(d);
    int available = IC_COUNT_AT(in) - at;
    if (slot < 0 || slot >= DS_ENTRY_N || available < 3 || IC_KIND_AT(in, at) != KIND_KANJI)
        return 0;
    const uint8_t *key = (const uint8_t *)IC_CHAR(in, at);
    uint16_t first = reloq_jp_sjis_pair_to_unicode(key[0], key[1]);
    if (first != u'月' && first != u'小') return 0;
    uint16_t middle = reloq_jp_sjis_pair_to_unicode(key[2], key[3]);
    uint16_t last = reloq_jp_sjis_pair_to_unicode(key[4], key[5]);
    const uint16_t *kana;
    if (first == u'月' && middle == u'見' && last == u'里') {
        kana = u"ヤマ’ナシ";
    } else if (first == u'小' && middle == u'鳥' && last == u'遊') {
        /* Keep the verb 遊ぶ and its inflections, including 遊び. */
        if (available > 3) {
            switch (reloq_jp_sjis_pair_to_unicode(key[6], key[7])) {
            case u'ば': case u'び': case u'ぶ': case u'べ': case u'ぼ': case u'ん':
            case u'園': case u'具': case u'戯':
                return 0;
            }
        }
        kana = u"タカ’ナシ";
    } else {
        return 0;
    }

    uint8_t reading[KANA_INLINE];
    int16_t accent;
    int len = jp_loan_katakana(kana, reading, KANA_INLINE, &accent);
    if (!len) return 0;
    struct jp_candidate name = {reading, (unsigned)len, (unsigned)accent, {0x40, 0, 126}};
    return japanese_add_candidate(d, slot, at, 3, 0, &name);
}

#ifdef JP_COMPOUND_HEAD
/* The standalone dictionary can offer a new two-kanji noun BC inside
   an established AB + suffix C (契約 + 書). Reject only that terminal.
   The search can still extend BC to a longer word. */
static int jp_overlaps_head(uint16_t first, uint16_t middle)
{
    uint32_t offset, span;
    const uint8_t *end;
    unsigned tag;
    if (!japanese_word_node(0, 0, japanese_words[0].size - 1, first,
                            &offset, &span, &end, NULL) || !span) return 0;
    const uint8_t *p = japanese_word_node(1, offset, span, middle, &offset, &span, &end, &tag);
    return p && p < end && tag == JP_COMPOUND_HEAD;
}

static int jp_block_boundary(const uint8_t *in, int at, int last, unsigned tag)
{
    if ((tag != JP_COMPOUND_TAIL && tag != JP_PLACE_NAME) || at < 1 ||
        IC_KIND_AT(in, at - 1) != KIND_KANJI) return 0;
    uint16_t prev = ju_MakeUshort(IC_CHAR(in, at - 1));
    if (tag == JP_PLACE_NAME) {
        /* Do not extract a shorter town from 小野田市. Allow addresses
           following 都 道 府 県 市 区 郡 町 村. */
        switch (prev) {
        case 0x9373: case 0x93b9: case 0x957b: case 0x8ca7: case 0x8e73:
        case 0x8be6: case 0x8c53: case 0x92ac: case 0x91ba:
            return 0;
        default:
            return 1;
        }
    }
    return last == at + 1 && IC_KIND_AT(in, at) == KIND_KANJI &&
           IC_KIND_AT(in, last) == KIND_KANJI &&
           (last + 1 == IC_COUNT_AT(in) || IC_KIND_AT(in, last + 1) != KIND_KANJI) &&
           jp_overlaps_head(prev, ju_MakeUshort(IC_CHAR(in, at)));
}
#endif

#ifdef JP_ISOLATED_READING
static int jp_ichidan_ending(uint16_t c)
{
    switch (c) {
    case u'る': case u'ま': case u'な': case u'た': case u'て': case u'よ':
    case u'ず': case u'さ': case u'ら': case u'ろ': case u'れ': case u'ぬ':
        return 1;
    default: return 0;
    }
}
#endif

#ifdef JP_VERB_HEAD
/* A continuative such as 読み is usable here only with a matching second
   verb. Form a single entry while preserving the original input offsets.
   The caller owns the temporary morae until japanese_add_candidate copies them. */
static int jp_compound_verb(const uint8_t *in, unsigned start, unsigned *chars,
                            unsigned *hira, struct jp_candidate *row,
                            uint8_t *speech)
{
    int count = IC_COUNT_AT(in);
    if (count <= 0 || start >= (unsigned)count || *chars > 10) return 0;
    unsigned end = (unsigned)count, at = start + *chars;
    if (at >= end) return 0;
    for (unsigned i = 0; i < sizeof jp_verb_tails / sizeof *jp_verb_tails; ++i) {
        const struct jp_verb_tail *tail = jp_verb_tails + i;
        unsigned after = at + tail->chars;
        if (after > end ||
            memcmp(IC_CHAR(in, at), tail->text, 2 * tail->chars)) continue;
        uint16_t next = 0;
        if (after < end && IC_KIND_AT(in, after) == KIND_HIRAGANA) {
            const uint8_t *s = (const uint8_t *)IC_CHAR(in, after);
            next = reloq_jp_sjis_pair_to_unicode(s[0], s[1]);
        }
        /* The godan stem alone can be an unrelated kanji, e.g. 直. */
        if (tail->pos == 21 && !(next >= u'さ' && next <= u'そ' && (next - u'さ') % 2 == 0))
            continue;
        if (tail->pos == 7 && !(next >= u'ら' && next <= u'ろ') && next != u'っ')
            continue;
        unsigned conditional = start == 0 && tail->pos == 20 && next == u'れ' && after + 1 == end;
        unsigned clipped = start == 0 && (after + conditional == end ||
            (tail->pos == 21 && next == u'せ' && after + 1 == end));
        /* Only the reviewed clipped forms consume a final れ.
           An imperative in せ needs the complete verb's permission. */
        int bare = clipped && ((tail->pos == 20 && !conditional) ||
                     tail->bit == JP_VERB_CONTINUE ||
                     (tail->bit == JP_VERB_BEGIN && tail->hira == tail->chars));
        if (conditional && !bare) continue;
        if (!(row->attributes[bare ? 0 : 1] & tail->bit)) continue;
        if (tail->pos == 20 && !clipped && !(after < end && jp_ichidan_ending(next))) continue;
        unsigned n = row->length + tail->length + conditional;
        if (n > JP_MAX_MORAE || after - start + conditional > 10) continue;
        memcpy(speech, row->morae, row->length);
        memcpy(speech + row->length, tail->morae, tail->length);
        if (conditional) speech[n - 1] = JP_VERB_RE;
        *chars += tail->chars + conditional;
        *hira += tail->hira + conditional;
        unsigned accent = n;
        if (!clipped && tail->hira < tail->chars) {
            if (tail->bit == JP_VERB_CONTINUE && row->accent) accent = row->length + 1;
            if (tail->bit == JP_VERB_BEGIN) accent = 0;
        }
        *row = (struct jp_candidate){speech, n, accent, {0x58, 0, tail->pos}};
        return 1;
    }
    return 0;
}
#endif

#ifdef JP_ISOLATED_READING
/* These markers exist only in the independently generated trial. Interpret
   each candidate separately, so a restricted reading can never obscure
   another entry or interrupt the search for a longer spelling. */
static int jp_context_candidate(const uint8_t *in, int at, int last, struct jp_candidate *row)
{
#ifdef JP_CIVIC
    if (row->attributes[2] == JP_CIVIC) {
        /* Keep 立 in a following place such as 立川. Permit an institutional
           compound before an explicit school, university or library. */
        if (last + 1 < IC_COUNT_AT(in) && IC_KIND_AT(in, last + 1) == KIND_KANJI) {
            const uint8_t *s = (const uint8_t *)IC_CHAR(in, last);
            if (reloq_jp_sjis_pair_to_unicode(s[0], s[1]) != u'立' ||
                last + 2 >= IC_COUNT_AT(in)) return 0;
            uint16_t first = reloq_jp_sjis_pair_to_unicode(s[2], s[3]);
            uint16_t second = reloq_jp_sjis_pair_to_unicode(s[4], s[5]);
            if (!((first == u'大' || first == u'小' || first == u'中') && second == u'学') &&
                !(first == u'高' && (second == u'校' || second == u'等')) &&
                !(first == u'図' && second == u'書')) return 0;
        }
        row->attributes[2] = 0;
    }
#endif
#ifdef JP_QUALIFIED_AREA
    if (row->attributes[2] == JP_QUALIFIED_AREA) {
        /* Only the adjacent prefecture or district can select this reading.
           The prefix stays a separate word with its own pitch. */
        unsigned id = row->attributes[0] * 255u + row->attributes[1];
        if (id >= sizeof(jp_area_prefixes) / sizeof(jp_area_prefixes[0])) return 0;
        int n = jp_area_prefixes[id].chars;
        if (!n || n > at || (size_t)n * 2 > sizeof(jp_area_prefixes[id].text) ||
            memcmp(IC_CHAR(in, at - n), jp_area_prefixes[id].text, (size_t)n * 2)) return 0;
        row->attributes[0] = row->attributes[1] = 0;
        row->attributes[2] = 126;
    }
#endif
#ifdef JP_AFTER_STEM
    if (row->attributes[2] == JP_AFTER_STEM) {
        if (!at) return 0;
        /* Preserve the voiced suffix in メモ書き and お触れ書き.
           The independent verb follows a particle or the prefix お. */
        const uint8_t *prev = (const uint8_t *)IC_CHAR(in, at - 1);
        switch (reloq_jp_sjis_pair_to_unicode(prev[0], prev[1])) {
        case u'お': case u'が': case u'を': case u'は': case u'も':
        case u'に': case u'と': case u'で': return 0;
        case u'ら':
            if (at >= 2 && reloq_jp_sjis_pair_to_unicode(prev[-2], prev[-1]) == u'か') return 0;
            break;
        }
        row->attributes[2] = 0;
    }
#endif
#ifdef JP_SCOPED_NAME
    if (row->attributes[2] == JP_SCOPED_NAME) {
        /* Bit 0 allows a name alone, bit 1 a surname before さん.
           Reject a shorter name inside a longer one and words like さんぽ. */
        int remaining = IC_COUNT_AT(in) - last - 1;
        if (at && IC_KIND_AT(in, at - 1) == KIND_KANJI) return 0;
        if (remaining == 0) {
            if (at || !(row->attributes[1] & 1)) return 0;
        } else {
            if (!(row->attributes[1] & 2) || remaining < 2) return 0;
            const uint8_t *s = (const uint8_t *)IC_CHAR(in, last + 1);
            if (reloq_jp_sjis_pair_to_unicode(s[0], s[1]) != u'さ' ||
                reloq_jp_sjis_pair_to_unicode(s[2], s[3]) != u'ん') return 0;
            if (remaining > 2) {
                switch (reloq_jp_sjis_pair_to_unicode(s[4], s[5])) {
                case u'は': case u'の': case u'を': case u'に': case u'も':
                case u'が': case u'と': case u'へ': case u'で': break;
                default: return 0;
                }
            }
        }
        row->attributes[1] = 0;
        row->attributes[2] = 126;
    }
#endif
    if (row->attributes[2] == JP_ISOLATED_READING) {
        if (at || last + 1 != IC_COUNT_AT(in)) return 0;
        row->attributes[2] = 0;
    } else if (row->attributes[2] == JP_BEFORE_ENDING) {
        if (last + 1 >= IC_COUNT_AT(in) || IC_KIND_AT(in, last + 1) != KIND_HIRAGANA) return 0;
        const uint8_t *next = (const uint8_t *)IC_CHAR(in, last + 1);
        if (!jp_ichidan_ending(reloq_jp_sjis_pair_to_unicode(next[0], next[1]))) return 0;
        row->attributes[2] = 20;
    }
    return 1;
}
#endif

#ifdef JP_NOUN_COMPOUNDS
#include "japanese_compound_nouns.h"
#endif

static int16_t japanese_word_candidates(void *d,int16_t base,int16_t at)
{
    uint8_t *in=DS_INPUT(d);int16_t written=0,hira=0;
#ifdef JP_NOUN_COMPOUNDS
    int known = 0;
    struct jp_candidate modifier;
    int adnominal = jp_noun_modifier(in, at, &modifier);
    if (adnominal) written = japanese_add_candidate(d, base, at, 2, 2, &modifier);
#endif
    uint32_t offset=0,span=japanese_words[0].size-1;
    for(unsigned level=0;level<10&&at+(int)level<IC_COUNT_AT(in)&&span;++level) {
        int16_t last=(int16_t)(at+level);
        uint16_t key=ju_MakeUshort(IC_CHAR(in,last));
        const uint8_t *limit;
        unsigned tag = 0;
        const uint8_t *p=japanese_word_node(level,offset,span,key,&offset,&span,&limit,&tag);
        if(!p)break;
#ifdef JP_NOUN_COMPOUNDS
        if (p < limit) known = last + 1;
        if (adnominal && level == 2) continue;
#endif
        hira+=IC_KIND_AT(in,last)==KIND_HIRAGANA;
        if(last+1<IC_COUNT_AT(in)) {
            int16_t y=ds_GetYoonIndex(d,IC_CHAR(in,last+1));
            if((y>=0&&y<8)||(y>=10&&y<18))continue;
            int32_t kind=IC_KIND_AT(in,last),next=IC_KIND_AT(in,last+1);
            if((kind==KIND_KATAKANA||kind==KIND_CHOON)&&next==KIND_CHOON)continue;
        }
#ifdef JP_COMPOUND_HEAD
        if (p < limit && jp_block_boundary(in, at, last, tag)) continue;
#endif
        while (p < limit) {
            if(base+written>=DS_ENTRY_N)return written;
            struct jp_candidate candidate;
            p = jp_read_candidate(p, limit, &candidate);
            if (!p) break;
#ifdef JP_VERB_HEAD
            if (candidate.attributes[2] == JP_VERB_HEAD) {
                uint8_t speech[JP_MAX_MORAE];
                unsigned length = level + 1, kana = hira;
                if (jp_compound_verb(in, at, &length, &kana, &candidate, speech))
                    written += japanese_add_candidate(d, base + written, at, length, kana, &candidate);
                continue;
            }
#endif
#ifdef JP_ISOLATED_READING
            if (!jp_context_candidate(in, at, last, &candidate)) continue;
#endif
            written += japanese_add_candidate(d, base + written, at, level + 1, hira, &candidate);
        }
    }
#ifdef JP_NOUN_COMPOUNDS
    if (known < IC_COUNT_AT(in) && base + written < DS_ENTRY_N) {
        uint8_t speech[JP_MAX_MORAE];
        struct jp_candidate compound;
        unsigned kana;
        int length = jp_compound_noun(in, at, known, &compound, speech, &kana);
        if (length)
            written += japanese_add_candidate(d, base + written, at, length, kana, &compound);
    }
#endif
    written += japanese_family_name(d, base + written, at);
    if(!written&&IC_KIND_AT(in,at)==KIND_KANJI)return ds_ErrorDummy(d,base,at);
    return written;
}

/* ---- the leaves ------------------------------------------------------ */

/* Whether a code stands for a sound rather than for a kana.
 *
 * The codes are read as a row and a column, over eight and the remainder.
 * Everything in row 0x1e is one -- that is the row CheckCnvChoon writes a
 * doubled vowel into -- and so are two of row 0x1f. */
int32_t ds_IsOnin(uint8_t code)
{
    if (code / 8 == 0x1e)
        return 1;
    if (code / 8 != 0x1f)
        return 0;
    return (code % 8 == 5 || code % 8 == 6) ? 1 : 0;
}

/* Which small kana this is, or minus one for anything else. */
int16_t ds_GetYoonIndex(void *d, char *s)
{
    (void)d;
    if (!s || !s[0]) return -1;
    return jp_small_kana(reloq_jp_sjis_pair_to_unicode((uint8_t)s[0], (uint8_t)s[1]));
}

/* Put a reading too long for the entry into the owner's store.
 *
 * This is TextAnalysis's method and lives here because it lives in IBM's
 * dictsearch object; the store itself is mapped in txtanal.h. */
void ta_AddLongWord(void *t, uint8_t *word, int16_t n)
{
    uint8_t *at = DS_AT(t, TA_LONGWORD)
                  + DS_B(t, TA_LONGWORDS) * TA_LONGWORD_SIZE;
    int8_t   i;

    for (i = 0; i < n; i++)
        at[i] = word[i];
    DS_B(t, TA_LONGWORDS)++;
}

/* Hand a reading to the owner and record in the entry which one it is.
 *
 * The store holds thirty and nothing checks a second time, so a reading
 * arriving when it is full is dropped and the entry keeps whatever number was
 * in it. */
void ds_SetLongWord(void *d, int16_t n, void *e, uint8_t *word)
{
    uint8_t *owner = DS_OWNER_OF(d);

    if ((int8_t)DS_B(owner, TA_LONGWORDS) >= TA_LONGWORD_N)
        return;
    DE_B(e, DE_KANA) = DS_B(owner, TA_LONGWORDS);
    ta_AddLongWord(owner, word, n);
}

/* ---- spelling a kana out --------------------------------------------- */

/* Shared with user dictionary kana and Japanese letter names. */
int16_t ds_ConvertYoonDict(void *d, int16_t base, int16_t yoon, uint8_t flag)
{
    (void)d;
    return jp_join_mora(base, yoon, flag == 1);
}

/* Spell a run of hiragana out as one candidate.
 *
 * One character, and whatever joins it: a small kana after it makes one sound
 * if the kana can join and two sounds otherwise, a small tsu becomes
 * the doubling code unless a kana follows it, in which case it is spelt out as
 * itself, and a long-vowel bar after any of that doubles the vowel just
 * written. The entry
 * then gets how many characters were used and how many bytes of kana came out,
 * and the kana themselves -- inside the entry if they fit, in the owner's
 * store if they do not.
 *
 * A detail worth writing down because it looks like a bug and is not one:
 * IBM's version increments the entry's character count inside the small-kana
 * arm and then writes the real count over it at the end, so that increment can
 * never be seen. It is not reproduced. */
void ds_ProcessHiragana(void *d, int16_t at, void *e)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t  buf[64];
    int16_t  room;
    int16_t  i = at;
    int16_t  n = 0;
    int16_t  y0;
    int16_t  y1;
    uint8_t  c;
    int16_t  j;

    room = (int8_t)DS_B(DS_OWNER_OF(d), TA_LONGWORDS) < TA_LONGWORD_N
           ? 0x18 : 0x8;

    c = (uint8_t)((int8_t)IC_CHAR(in, i)[1] - HIRAGANA_BASE);
    if ((uint8_t)IC_CHAR(in, i)[1] >= 0xde)
        c++;

    y0 = ds_GetYoonIndex(d, IC_CHAR(in, i));
    y1 = ds_GetYoonIndex(d, IC_CHAR(in, i + 1));

    if (y0 < 0 && y1 >= 0 && y1 <= 7) {
        int16_t v = ds_ConvertYoonDict(d, (int16_t)c, y1, 0);

        if (v < 0) {
            buf[n++] = jp_plain_mora(c);
            i++;
            c = (uint8_t)((int8_t)IC_CHAR(in, i)[1] - HIRAGANA_BASE);
            if ((uint8_t)IC_CHAR(in, i)[1] >= 0xde)
                c++;
            buf[n++] = jp_plain_mora(c);
        } else {
            buf[n++] = (uint8_t)v;
            i++;
        }
    } else if (y0 == 9) {
        if (y1 < 0 && (IC_KIND_AT(in, i + 1) == KIND_KATAKANA
                       || IC_KIND_AT(in, i + 1) == KIND_HIRAGANA))
            buf[n++] = jp_plain_mora(c);
        else
            buf[n++] = YOMI_SOKUON;
    } else {
        buf[n++] = jp_plain_mora(c);
    }

    y1 = ds_GetYoonIndex(d, IC_CHAR(in, i + 1));
    if (y1 == 8 && n < room + 1) {
        int16_t col = (int16_t)(buf[n - 1] % 8);

        if (col > 4)
            col = 0;
        buf[n++] = jp_length(col);
        i++;
    }
    i++;

    DE_B(e, DE_KANALEN) = (uint8_t)n;
    DE_B(e, DE_CHARS) = (uint8_t)(i - at);
    DE_B(e, DE_HIRAGANA) = DE_B(e, DE_CHARS);
    DE_B(e, DE_POS) = 0x7a;
    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_L(e, DE_COST) = 0;
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);

    if (DE_B(e, DE_KANALEN) > KANA_INLINE) {
        ds_SetLongWord(d, (int16_t)DE_B(e, DE_KANALEN), e, buf);
    } else {
        for (j = 0; j < DE_B(e, DE_KANALEN); j++)
            DE_B(e, DE_KANA + j) = buf[j];
    }
}

/* Spell a run of katakana out as one candidate.
 *
 * Unlike the hiragana case this takes the whole run at once, because a
 * katakana word is written as one and has no okurigana to end it. The run is
 * katakana, long-vowel bars and middle dots; two bars in a row end it, and so
 * does a trailing dot.
 *
 * The middle dot is what separates the parts of a foreign name, and it is
 * where the accent goes: the position of the last one is remembered and the
 * accent is counted from there. Where there is no dot the accent falls two
 * moras from the end for a word of four or more, on the first for a word of
 * one, and on none at all for a word of two or three -- and wherever it lands,
 * it steps back off a mora that is a sound rather than a kana. */
void ds_ProcessKatakana(void *d, int16_t at, void *e)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t  buf[64];
    int16_t  room;
    int16_t  i;
    int16_t  end;
    int16_t  lastDot = 0;
    int16_t  prev = 0;
    int16_t  mark = 0;
    int16_t  n = 0;
    uint8_t  tail;
    int16_t  j;

    room = (int8_t)DS_B(DS_OWNER_OF(d), TA_LONGWORDS) < TA_LONGWORD_N
           ? 0x18 : 0x8;

    for (i = at; i < IC_COUNT_AT(in); i++) {
        int16_t kind = (int16_t)IC_KIND_AT(in, i);

        if (kind != KIND_KATAKANA && kind != KIND_CHOON
            && kind != KIND_NAKAGURO)
            break;
        if (kind == KIND_NAKAGURO)
            lastDot = i;
        if (kind == KIND_CHOON && prev == KIND_CHOON) {
            i--;
            break;
        }
        prev = kind;
    }
    if (IC_KIND_AT(in, i - 1) == KIND_NAKAGURO)
        i--;
    end = i;

    for (i = at; i < end && n < room; i++) {
        int16_t y0;
        int16_t y1;
        uint8_t c;

        if (IC_KIND_AT(in, i) == KIND_NAKAGURO) {
            if (i == lastDot)
                mark = n;
            continue;
        }

        c = (uint8_t)((int8_t)IC_CHAR(in, i)[1] - KATAKANA_BASE);
        y0 = ds_GetYoonIndex(d, IC_CHAR(in, i));
        y1 = ds_GetYoonIndex(d, IC_CHAR(in, i + 1));

        if (y0 < 0 && y1 >= 0xa && y1 <= 0x11) {
            uint8_t flag = (n > 0 && buf[n - 1] % 8 == 2) ? 1 : 0;
            int16_t v = ds_ConvertYoonDict(d, (int16_t)c, y1, flag);

            if (v < 0) {
                buf[n++] = jp_plain_mora(c);
                i++;
                c = (uint8_t)((int8_t)IC_CHAR(in, i)[1] - KATAKANA_BASE);
                buf[n++] = jp_plain_mora(c);
            } else {
                buf[n++] = (uint8_t)v;
                i++;
            }
        } else if (y0 == 0x12) {
            if (y1 < 0 && (IC_KIND_AT(in, i + 1) == KIND_KATAKANA
                           || IC_KIND_AT(in, i + 1) == KIND_HIRAGANA))
                buf[n++] = jp_plain_mora(c);
            else
                buf[n++] = YOMI_SOKUON;
        } else {
            buf[n++] = jp_plain_mora(c);
        }

        y1 = ds_GetYoonIndex(d, IC_CHAR(in, i + 1));
        if (y1 == 8 && n < room + 1) {
            int16_t col = (int16_t)(buf[n - 1] % 8);

            if (col > 4)
                col = 0;
            buf[n++] = jp_length(col);
            i++;
        }
    }

    DE_B(e, DE_KANALEN) = (uint8_t)n;
    DE_B(e, DE_CHARS) = (uint8_t)(i - at);
    DE_L(e, DE_COST) = 0;

    tail = (uint8_t)(DE_B(e, DE_KANALEN) - mark);
    if (mark == 0) {
        if (tail > 3)
            DE_W(e, DE_ACCENT) = (int16_t)(tail - 2);
        else if (tail == 1)
            DE_W(e, DE_ACCENT) = 1;
        else
            DE_W(e, DE_ACCENT) = 0;
    } else {
        if (tail > 2)
            DE_W(e, DE_ACCENT) = (int16_t)(tail - 2);
        else
            DE_W(e, DE_ACCENT) = 1;
    }
    DE_W(e, DE_ACCENT) = (int16_t)(DE_U(e, DE_ACCENT) + mark);
    if (DE_U(e, DE_ACCENT) > 0 && ds_IsOnin(buf[DE_U(e, DE_ACCENT) - 1]))
        DE_W(e, DE_ACCENT)--;

    DE_B(e, DE_POS) = 0;
    DE_B(e, DE_ATTR) = 0x18;
    DE_B(e, DE_ATTR2) = 0;
    DE_B(e, DE_HIRAGANA) = 0;
    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);

    if (n > KANA_INLINE) {
        ds_SetLongWord(d, n, e, buf);
    } else {
        for (j = 0; j < n; j++)
            DE_B(e, DE_KANA + j) = buf[j];
    }
}

/* Reaching the context, whose own record is not mapped past two fields. */
#define DS_CONTEXT(d)   (*(uint8_t **)DS_AT(d, DS_USERDICT_WORD))
#define DS_INCONTEXT(d) (DS_L(d, DS_USERDICT_MODE) == 1)

/* A placeholder candidate for a character no dictionary knew.
 *
 * The path search has to have something to choose, or a sentence with one
 * unknown kanji in it would have no path at all. A marker of 0xff in the first
 * kana byte is what says the reading is not real. */
int16_t ds_ErrorDummy(void *d, int16_t slot, int16_t at)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t *e;

    if (slot >= DS_ENTRY_N)
        return 0;
    e = DS_ENTRY_AT(d, slot);

    DE_B(e, DE_KANA) = 0xff;
    DE_B(e, DE_KANALEN) = 0;
    DE_B(e, DE_CHARS) = 1;
    DE_W(e, DE_AT) = at;
    DE_B(e, DE_POS) = 0x75;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_L(e, DE_COST) = 0;
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
    return 1;
}

/* Copy the written form of a match into a buffer, which is what the context
   is compared against. */
static void ds_written(void *d, char *out, int16_t at, int16_t chars)
{
    uint8_t *in = DS_INPUT(d);
    int16_t  i;

    for (i = 0; i < chars; i++) {
        out[i * 2] = IC_CHAR(in, at + i)[0];
        out[i * 2 + 1] = IC_CHAR(in, at + i)[1];
    }
    out[i * 2] = 0;
}

/* And for the supplement and English dictionaries, whose record holds one
   whole word rather than a trie node, so there is only ever one entry to
   write and the reading may be long enough to want the owner's store. */
int16_t ds_WriteUserData(void *d, const uint8_t *head, int16_t slot,
                         int16_t at)
{
    uint8_t       *in = DS_INPUT(d);
    char           want[256];
    const uint8_t *kana;
    uint8_t       *e;
    int16_t        i;
    int16_t        j;

    if (slot > DS_ENTRY_N)
        return 0;
    if (DS_INCONTEXT(d)) {
        ds_written(d, want, at, (int16_t)head[UH_CHARS]);
        if (strcmp((const char *)*(char **)(DS_CONTEXT(d) + SN_KEY_AT),
                   want) != 0)
            return 0;
    }

    e = DS_ENTRY_AT(d, slot);
    kana = head + UH_TEXT + head[UH_CHARS] * 2;

    DE_B(e, DE_CHARS) = head[UH_CHARS];
    DE_W(e, DE_ACCENT) = (int16_t)(uint16_t)head[UH_ACCENT];
    DE_B(e, DE_KANALEN) = head[UH_KANALEN];

    if ((int8_t)DS_B(DS_OWNER_OF(d), TA_LONGWORDS) >= TA_LONGWORD_N
        && DE_B(e, DE_KANALEN) > 9)
        return 0;

    if (DE_B(e, DE_KANALEN) > 9) {
        ds_SetLongWord(d, (int16_t)DE_B(e, DE_KANALEN), e, (uint8_t *)kana);
        i = (int16_t)DE_B(e, DE_KANALEN);
    } else {
        for (i = 0; i < head[UH_KANALEN]; i++)
            DE_B(e, DE_KANA + i) = kana[i];
    }

    DE_B(e, DE_POS) = kana[i];
    i++;
    for (j = 0; j < 2; j++, i++)
        DE_B(e, DE_ATTR + j) = kana[i];

    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
    DE_L(e, DE_COST) = 9;
    return 1;
}

/* The built-in names have no overlapping prefixes. A user dictionary
 * is still searched separately by the caller. */
static int16_t jp_latin_candidates(void *d, int16_t slot, int16_t at)
{
    const uint8_t *in = DS_INPUT(d);
    if (slot < 0 || slot >= DS_ENTRY_N || at < 0 || at >= IC_COUNT_AT(in))
        return 0;
    uint8_t prefix[JP_LOAN_BYTES];
    if (!jp_loan_prefix((const uint8_t *)IC_CHAR(in, at), IC_COUNT_AT(in) - at, prefix))
        return 0;
    if (DS_INCONTEXT(d) && DS_CONTEXT(d)[SN_CHARS] != prefix[UH_CHARS]) return 0;
    return ds_WriteUserData(d, prefix, slot, at) == 1;
}

/* Adapt only a separate U after an O mora in a confirmed
 * English OW reading. Long O still occupies two morae. The same number
 * of positions preserves indices for the native Japanese phrase planner. */
static void jp_english_ow_length(const uint8_t *input, int16_t at, int16_t length,
                                 uint8_t *kana, int16_t n)
{
    char word[18];
    int target = -1;
    if (length < 2 || length > 17 || at < 0 || at + length > IC_COUNT_AT(input))
        return;
    for (int i = 1; i < n; ++i) {
        /* The native mora format has five vowel columns a,i,u,e,o.
         * Row 31 encodes a bare vowel and row 30 marks its length. */
        if (kana[i] == jp_mora(JP_VOWEL, JP_U) &&
            kana[i-1] % 8 == JP_O && kana[i-1] / 8 != JP_LONG) {
            if (target >= 0) return;
            target = i;
        }
    }
    if (target < 0) return;
    for (int i = 0; i < length; ++i) {
        const unsigned char *p = (const unsigned char *)IC_CHAR(input, at+i);
        uint16_t cp = reloq_jp_sjis_pair_to_unicode(p[0], p[1]);
        if (cp >= 0xff21 && cp <= 0xff3a) word[i] = (char)('a' + cp - 0xff21);
        else if (cp >= 0xff41 && cp <= 0xff5a) word[i] = (char)('a' + cp - 0xff41);
        else return;
    }
    word[length] = 0;
    size_t lo = 0, hi = sizeof jp_english_ow / sizeof *jp_english_ow;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        int cmp = strcmp(word, jp_english_ow[mid]);
        if (cmp == 0) {
            kana[target] = jp_length(JP_O);
            return;
        }
        if (cmp < 0) hi = mid;
        else lo = mid + 1;
    }
}

/* Read a complete window stem with optional s from the original source
 * span. Check width and case without altering neighboring Japanese text.
 * Caller-supplied readings and spelling retain their existing priority. */
static int jp_window_span(void *d, int16_t at)
{
    static const char name[] = "windows";
    uint8_t *in = DS_INPUT(d);
    int end = IC_COUNT_AT(in);
    if (at < 0 || at + 6 > end || DS_L(d, DS_USERDICT_MODE) != 0 ||
        (at > 0 && IC_KIND_AT(in, at-1) == KIND_LATIN)) return 0;
    for (int i = 0; i < 7; ++i) {
        if (at+i >= end || (IC_KIND_AT(in, at+i) != KIND_LATIN &&
                           IC_KIND_AT(in, at+i) != KIND_ENGWORD))
            return i == 6 ? 6 : 0;
        const unsigned char *p = (const unsigned char *)IC_CHAR(in, at+i);
        uint16_t cp = reloq_jp_sjis_pair_to_unicode(p[0], p[1]);
        if (cp >= 0xff21 && cp <= 0xff3a) cp += 0x20;
        if (cp != (uint16_t)(0xfee0 + name[i])) return 0;
        if (IC_KIND_AT(in, at+i) == KIND_ENGWORD) return i >= 5 ? i+1 : 0;
    }
    if (at+7 < end && (IC_KIND_AT(in, at+7) == KIND_LATIN ||
                       IC_KIND_AT(in, at+7) == KIND_ENGWORD)) return 0;
    return 7;
}

/* Project reading of ウインドー with optional ズ, accent on イ.
 * Use the ordinary Japanese kana interface to retain native phrase joins. */
static int jp_window_reading(void *d, uint8_t *entry, int16_t at, int length)
{
    static const uint16_t syllables[] = {0x30a6,0x30a4,0x30f3,0x30c9,0x30fc,0x30ba};
    uint8_t *in = DS_INPUT(d);
    int mark = IC_KIND_AT(in, at + length - 1) == KIND_ENGWORD;
    char kana[14] = {0};
    uint8_t reading[28];
    for (int i = 0; i < length-1; ++i) {
        uint16_t pair = reloq_jp_unicode_to_sjis(syllables[i], 0);
        kana[2*i] = (char)(pair >> 8);
        kana[2*i+1] = (char)pair;
    }
    uint8_t n = rud_transKatakana2Yomi(ds_getPtrOfUserDict(d), kana, reading);
    if (!n || n > KANA_INLINE) return 0;
    DE_W(entry, DE_ACCENT) = 2;
    DE_B(entry, DE_CHARS) = (uint8_t)length;
    DE_B(entry, DE_KANALEN) = n;
    DE_B(entry, DE_HIRAGANA) = 0;
    DE_B(entry, DE_POS) = mark ? 0x0e : 0;
    DE_B(entry, DE_ATTR) = 0x18;
    DE_B(entry, DE_ATTR2) = 0;
    memcpy(entry + DE_KANA, reading, n);
    DE_W(entry, DE_AT) = at;
    DE_L(entry, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(entry, DE_OFFSET) = IC_OFFSET_AT(in, at);
    DE_L(entry, DE_COST) = 9;
    return 1;
}

int16_t ds_LookupEngWordDict(void *d, uint8_t *roman, int16_t slot,
                             int16_t at, int16_t want, int32_t mark)
{
    if (slot < 0 || slot >= DS_ENTRY_N || want <= 0) return 0;
    int context = DS_INCONTEXT(d);
    if (context && DS_CONTEXT(d)[SN_CHARS] != want) return 0;
    uint8_t temporary[JP_ENGLISH_BYTES];
    int count = jp_english_records(roman, want, temporary);
    const uint8_t *p = temporary;
    int16_t written = 0;
    for (int i = 0; i < count && slot < DS_ENTRY_N; ++i, p += p[UH_LEN]) {
        if (ds_WriteUserData(d, p, slot, at) != 1) continue;
        uint8_t *entry = DS_ENTRY_AT(d, slot);
        int16_t n = DE_B(entry, DE_KANALEN);
        if (!context && n <= KANA_INLINE)
            jp_english_ow_length(DS_INPUT(d), at, want, entry + DE_KANA, n);
        if (mark) DE_B(entry, DE_POS) = 0xe;
        ++written;
        ++slot;
    }
    return written;
}

/* The run of full-width letters starting here, as one English word.
 *
 * It lowercases as it goes and stops at a capital following a small letter,
 * which is how a name written as one run comes apart into its words. The
 * length-delimited lookup admits letters and the analyzer apostrophe only.
 * A 0xffff pair can never occur inside this span. */
int32_t ds_LookupEngWordDictFromText(void *d, int16_t slot, int16_t at)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t  roman[64];
    int32_t  mark = 0;
    uint8_t  upper = 1;
    uint8_t  stop = 0;
    int16_t  i = at;
    int16_t  n = 0;

    for (; i < IC_COUNT_AT(in) && !stop && n != 0x11; i++, n++) {
        uint8_t c;

        if (IC_KIND_AT(in, i) != KIND_LATIN
            && IC_KIND_AT(in, i) != KIND_ENGWORD
            && !ju_DbCmp(IC_CHAR(in, i), ENG_ROMAN_MARK))
            break;

        ju_DbCpy((char *)&roman[n * 2], IC_CHAR(in, i));
        c = (uint8_t)((int8_t)IC_CHAR(in, i)[1] - 0x60);
        if (c > 0x19) {
            upper = 0;
        } else if (!upper) {
            stop = 1;
            n--;
        } else {
            roman[n * 2 + 1] = (uint8_t)(roman[n * 2 + 1] + 0x21);
            upper = 1;
        }

        if (IC_KIND_AT(in, i) == KIND_ENGWORD) {
            n++;
            mark = 1;
            break;
        }
    }

    roman[n * 2] = '#';
    roman[n * 2 + 1] = '#';
    roman[n * 2 + 2] = 0;
    return ds_LookupEngWordDict(d, roman, slot, at, n, mark);
}

/* ---- the function words ---------------------------------------------- */

/* A function word may be a particle, ending or auxiliary. Its selection
 * depends on spelling and attachment to the phrase. The dictionary
 * carries a bit vector per word saying which kinds of phrase it can follow,
 * and the search is handed the vector of what actually precedes it. A word is
 * taken only where the two agree.
 *
 * What comes out is not a candidate entry but a row of the function-word
 * array, one per match; `LookupFuncWordDict' is the pass that turns those into
 * candidate entries afterwards, working out each one's part of speech by
 * looking its four descriptive bytes up in the phrase-type table.
 */

/* Reaching a row of that array. */
#define DS_FZK_AT(d, i)    DS_AT(d, DS_FZK + (i) * DS_FZK_SIZE)
#define FZ_B(f, off)       (*((uint8_t *)(f) + (off)))
#define FZ_W(f, off)       (*(int16_t *)((uint8_t *)(f) + (off)))

/* A following small tsu, small ya/yu/yo or syllabic n cannot start
 * a phrase. These values are the input reader's two-byte kana. */
static int permits_break(uint16_t next)
{
    switch (next) {
    case 0x82c1: case 0x82e1: case 0x82e3: case 0x82e5: case 0x82f1:
        return 0;
    default:
        return 1;
    }
}

/* Return the candidate flags, or -1 if this reading cannot attach.
 * Known words select the first shared context byte and its cost.
 * Unknown stems instead test the category of the following word. */
static int attachment(const uint8_t *rule, const uint8_t *context,
                      int reverse, int filter, int can_break)
{
    unsigned category = rule[FW_KEY];
    int flags = can_break && (rule[FW_KAKARI] & 0x80);
    if (reverse) {
        unsigned bit = category - 1;
        return bit < 112 && (context[bit / 8] & (128u >> (bit % 8))) ? flags : -1;
    }
    if (category == 94 || (filter && (filter != 1 || !(rule[FW_KAKARI] & 0x40))))
        return -1;
    unsigned allowed = (rule[FW_PHRVEC] - 1) * 14;
    unsigned penalty = (rule[FW_PENALTY] - 1) * 14;
    for (unsigned i = 0; i < 14; ++i) {
        if (context[i] & dm_GetPhrVectorAt((uint16_t)(allowed + i))) {
            if (context[i] & dm_GetPenaltyAt((uint16_t)(penalty + i))) flags |= 2;
            return flags;
        }
    }
    return -1;
}

static int16_t function_matches(void *d, const uint8_t *context, int start,
                                int slot, const uint8_t *pool, int reverse, int filter)
{
    if (slot < 0 || slot >= DS_FZK_N || start < 0) return 0;
    uint8_t *input = DS_INPUT(d);
    int end = IC_COUNT_AT(input);
    if (end > IC_TEXT_N) end = IC_TEXT_N;
    struct jfw_cursor cursor = jfw_begin(reverse);
    int written = 0, hira = 0;
    for (int at = start; at < end && cursor.first < cursor.limit; ++at) {
        uint16_t offset = 0;
        unsigned count = jfw_consume(&cursor, ju_MakeUshort(IC_CHAR(input, at)), &offset);
        hira += IC_KIND_AT(input, at) == KIND_HIRAGANA;
        if (!count) continue;
        /* In a forward phrase a bar after a complete word permits both
         * spans. It consumes input without consuming an index character. */
        int extended = 0;
        for (;;) {
            uint16_t next = at + 1 < end ? ju_MakeUshort(IC_CHAR(input, at + 1)) : 0;
            const uint8_t *rule = pool + offset;
            for (unsigned i = 0; i < count; ++i, rule += rule[FW_LEN]) {
                int flags = attachment(rule, context, reverse, filter, permits_break(next));
                if (flags < 0) continue;
                if (slot + written >= DS_FZK_N) return (int16_t)written;
                uint8_t *hit = DS_FZK_AT(d, slot + written);
                FZ_B(hit, FZ_CHARS) = (uint8_t)(at - start + 1);
                FZ_B(hit, FZ_HIRAGANA) = (uint8_t)hira;
                FZ_W(hit, FZ_KEY) = rule[FW_KEY];
                FZ_W(hit, FZ_WORD) = (int16_t)(rule - pool);
                FZ_W(hit, FZ_AT) = (int16_t)at;
                FZ_W(hit, FZ_OFFSET) = IC_OFFSET_AT(input, start);
                FZ_B(hit, FZ_FLAGS) = (uint8_t)flags;
                ++written;
            }
            if (reverse || extended || next != 0x815b) break;
            extended = 1;
            ++at;
            hira += IC_KIND_AT(input, at) == KIND_HIRAGANA;
        }
    }
    return (int16_t)written;
}

int16_t ds_SearchFuncWordDict(void *d, const uint8_t *vec, int16_t at,
                              int16_t slot, const uint8_t *dict, int16_t flag)
{
    return function_matches(d, vec, at, slot, dict, 0, flag);
}

int16_t ds_FzkSearchUnknown(void *d, uint8_t *vec, uint16_t at, int16_t slot,
                            const uint8_t *dict, int16_t unused)
{
    (void)unused;
    return function_matches(d, vec, at, slot, dict, 1, 0);
}

/* Search with every preceding category allowed. The index supplies
 * the class of each phrase-initial form directly from its attachment
 * family and category, including categories shared across families. */
int16_t ds_LookupFuncWordDict(void *d, int16_t base, int16_t at)
{
    uint8_t       *in = DS_INPUT(d);
    const uint8_t *dict = dm_GetFuncDictEx();
    uint8_t        vec[14];
    int16_t        found;
    int16_t        i;

    for (i = 0; i < 14; i++)
        vec[i] = 0xff;
    for (i = 0; i < DS_FZK_N * DS_FZK_SIZE; i++)
        DS_B(d, DS_FZK + i) = 0;
    for (i = 0; i < DS_FZK_N; i++) {
        FZ_B(DS_FZK_AT(d, i), FZ_MARK) = 0xff;
        FZ_B(DS_FZK_AT(d, i), FZ_FLAGS) = 0;
    }

    found = ds_SearchFuncWordDict(d, vec, at, 0, dict, 1);
    if (found == 0)
        return 0;

    for (i = 0; i < found; i++) {
        uint8_t       *e;
        uint8_t       *f;
        int16_t        off;
        const uint8_t *accent;
        int16_t        j;

        if (base + i >= DS_ENTRY_N)
            return i;
        e = DS_ENTRY_AT(d, base + i);
        f = DS_FZK_AT(d, i);

        DE_B(e, DE_CHARS) = FZ_B(f, FZ_CHARS);
        DE_B(e, DE_HIRAGANA) = FZ_B(f, FZ_HIRAGANA);

        off = FZ_W(f, FZ_WORD);
        accent = dm_GetAccentAt((uint16_t)(dict[off + FW_ACCENT] - 1));
        DE_W(e, DE_ACCENT) = (int16_t)(accent[2] & 0xf);
        DE_B(e, DE_KANALEN) = (uint8_t)(dict[off + FW_LEN] - FW_KANA);
        DE_W(e, DE_AT) = at;
        DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
        DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
        DE_L(e, DE_COST) = 3;

        DE_B(e, DE_POS) = jfw_standalone_class(FZ_B(f, FZ_KEY), dict[off + FW_KAKARI]);

        for (j = 0; j < DE_B(e, DE_KANALEN); j++)
            DE_B(e, DE_KANA + j) = dict[off + FW_KANA + j];

        /* An accent past the end of the reading is brought back to it, and
           then off a mora that cannot carry one. */
        if (DE_U(e, DE_ACCENT) > DE_B(e, DE_KANALEN)) {
            uint8_t last;

            DE_W(e, DE_ACCENT) = (int16_t)(uint16_t)DE_B(e, DE_KANALEN);
            last = DE_B(e, DE_KANA + DE_B(e, DE_KANALEN) - 1);
            if ((last / 8 == 0x1e || last == 0xfd || last == 0xfe)
                && DE_B(e, DE_KANALEN) > 1)
                DE_W(e, DE_ACCENT)--;
        }
    }
    return found;
}

/* ---- English spelling into romaji ------------------------------------ */

/* Resolve ordinary Latin words through the Japanese spelling reader.
 * Short acronyms and strings without a vowel use Japanese letter names. */
int16_t ds_EngRulesConvert(void *d, const uint8_t *in, uint8_t *out,
                           int16_t *outLen, int16_t *count)
{
    (void)d;
    uint8_t lower[JP_WORD_LIMIT + 2];
    int n = 0, hasVowel = 0, hasY = 0, internalCapital = 0;
    while (in[n] != '#') {
        if (n >= JP_WORD_LIMIT) return 20;
        uint8_t c = in[n];
        if (c >= 'A' && c <= 'Z') {
            if (n) internalCapital = 1;
            c += 'a' - 'A';
        }
        if (c < 'a' || c > 'z') return 16;
        lower[n++] = c;
        if (jp_roman_vowel(c) >= 0) hasVowel = 1;
        if (c == 'y') hasY = 1;
    }
    lower[n] = lower[n+1] = '#';
    if (n <= 1 || (internalCapital && n <= 4) || (!hasVowel && !(hasY && n <= 3)))
        return jp_roman_spell(lower, n, out, outLen, count);

    return jp_english_word(lower, n, out, outLen, count);
}

/* ---- what happens when nothing was found ----------------------------- */

/* The last of dictsearch.obj that Do does not itself need, and the answer to
 * a question every dictionary above leaves open: what to do with a character
 * no dictionary knew.
 *
 * Something has to be produced or the path search has no way through the
 * sentence at all, so `HandleError' looks at what kind of character it is and
 * falls back accordingly -- katakana and hiragana are spelled out by the rules
 * that already exist, a full-width letter goes through the English rules, and
 * anything else gets a placeholder. Then it looks for a number counter, which
 * is a separate little dictionary of its own, and last of all it hands back
 * the character itself where nothing readable came of any of it.
 */

/* Reaching the parse marks, which are TextAnalysis's and are what says where
   a candidate ended. */
#define TA_MARK_AT(t, i)   (*((uint8_t *)(t) + TA_MARKS + (i)))

/* And the three records DictSearch keeps for a number counter. */
#define DS_REC_AT(d, i)    DS_AT(d, DS_REC + (i) * DS_REC_SIZE)

/* What a counter record holds, which the counter search fills from the
   dictionary and HandleError reads straight back out. */
#define JC_ACCENT       0        /* int16 */
#define JC_KANALEN      2        /* uint8 */
#define JC_CHARS        3        /* uint8 */
#define JC_KANA         6

/* A placeholder for a character that is not a word at all.
 *
 * The marker of 0xff in the first kana byte is what says the reading is not
 * real, the same as ErrorDummy's; what differs is the part of speech. */
void ds_SetDummySymbol(void *d, int16_t at, void *e)
{
    uint8_t *in = DS_INPUT(d);

    DE_B(e, DE_KANA) = 0xff;
    DE_B(e, DE_CHARS) = 1;
    DE_B(e, DE_KANALEN) = 0;
    DE_B(e, DE_POS) = 9;
    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
}

/* A named letter is a normal Japanese reading with its own source span. */
void ds_SetDummyRomanAlphabet(void *d, int16_t at, void *e)
{
    uint8_t *in = DS_INPUT(d);
    const uint8_t *p = (const uint8_t *)IC_CHAR(in, at);
    unsigned cp = reloq_jp_sjis_pair_to_unicode(p[0], p[1]);
    unsigned letter = cp >= 0xff41 ? cp - 0xff41 : cp - 0xff21;
    unsigned n = jp_spell_letter(letter, (uint8_t *)e + DE_KANA);

    DE_W(e, DE_ACCENT) = 1;
    DE_B(e, DE_KANALEN) = (uint8_t)n;
    DE_B(e, DE_CHARS) = 1;
    DE_B(e, DE_POS) = 0;
    DE_B(e, DE_ATTR) = 0x18;
    DE_B(e, DE_ATTR2) = 0;
    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
}

/* A run of full-width letters as one English word.
 *
 * The same run the English dictionary would have taken -- letters, stopping at
 * a capital that follows a small one -- but read by rule rather than looked
 * up. Anything the rules refuse, and anything too short or too long, falls
 * back to spelling the first letter out.
 *
 * IBM sets the part of speech to nought in both arms of a test on whether the
 * run ended on a marked character; the two arms are the same instruction, so
 * only one is written here. */
void ds_ProcessRomanAlphabet(void *d, int16_t at, void *e)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t *ta = DS_OWNER_OF(d);
    uint8_t *rz = *(uint8_t **)(ta + TA_OWNER_AT);
    uint8_t  word[64];
    uint8_t  kana[128];
    int16_t  room;
    int16_t  upper = 1;
    int16_t  marked = 0;
    int16_t  n = 0;
    int16_t  len;
    int16_t  outLen = 0;
    int16_t  count = 0;
    int16_t  rc;
    int16_t  i;

    if (*(int32_t *)(rz + RZ_SPELL_ENGLISH) > 0) {
        ds_SetDummyRomanAlphabet(d, at, e);
        return;
    }

    room = (int8_t)DS_B(ta, TA_LONGWORDS) < TA_LONGWORD_N ? 0x18 : 0x8;

    for (i = at; i < IC_COUNT_AT(in); i++, n++) {
        uint8_t c;

        if (IC_KIND_AT(in, i) != KIND_LATIN
            && IC_KIND_AT(in, i) != KIND_ENGWORD)
            break;
        if (n == 0x11) {
            ds_SetDummyRomanAlphabet(d, at, e);
            return;
        }

        c = (uint8_t)((int8_t)IC_CHAR(in, i)[1] - 0x60);
        if (c > 0x19) {
            c = (uint8_t)(c - 0x21);
            word[n] = (uint8_t)(c + 'a');
            upper = 0;
        } else {
            if (!upper)
                break;
            word[n] = (uint8_t)(c + 'A');
            upper = 1;
        }

        if (IC_KIND_AT(in, i) == KIND_ENGWORD) {
            n++;
            marked = 1;
            break;
        }
    }

    len = n;
    word[n++] = '#';
    word[n++] = '#';
    word[n++] = 0;

    /* Two letters or fewer, all of one case: not worth the rules. */
    if (n <= 5 && upper == 1) {
        ds_SetDummyRomanAlphabet(d, at, e);
        return;
    }

    /* A regular reading is already in native morae. Only unresolved
     * candidates still use the general English spelling reader. */
    outLen = (int16_t)jp_latin_morae(word, len, kana, &count);
    rc = 0;
    if (!outLen)
        rc = ds_EngRulesConvert(d, word, kana, &outLen, &count);
    if (rc != 0 || outLen > room) {
        ds_SetDummyRomanAlphabet(d, at, e);
        return;
    }

    if (!DS_INCONTEXT(d))
        jp_english_ow_length(in, at, len, kana, outLen);
    DE_B(e, DE_KANALEN) = (uint8_t)outLen;
    if (DE_B(e, DE_KANALEN) > 9)
        ds_SetLongWord(d, (int16_t)DE_B(e, DE_KANALEN), e, kana);
    else
        for (i = 0; i < DE_B(e, DE_KANALEN); i++)
            DE_B(e, DE_KANA + i) = kana[i];

    DE_W(e, DE_ACCENT) = count;
    DE_B(e, DE_CHARS) = (uint8_t)len;
    DE_B(e, DE_POS) = 0;
    DE_B(e, DE_ATTR) = 0x18;
    DE_B(e, DE_ATTR2) = 0x40;
    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
    (void)marked;
}

/* Whether the candidates from `base' are worth taking as katakana.
 *
 * One that is a noun by its phrase type, has a reading, and is not marked as
 * guessed at is good enough to keep, and answers nought -- do not analyse.
 * Minus one where there are no candidates at all. */
int32_t ds_NeedKatakanaAnalysis(void *d, int16_t base, int16_t n)
{
    int16_t i;

    if (n == 0)
        return -1;
    for (i = base; i < base + n; i++) {
        uint8_t *e = DS_ENTRY_AT(d, i);

        if ((dm_GetTGAt2(DE_B(e, DE_POS), 2) & 0x20) == 0)
            continue;
        if (DE_B(e, DE_KANALEN) == 0)
            continue;
        if ((DE_B(e, DE_ATTR2) & 4) != 0)
            continue;
        return 0;
    }
    return 1;
}

/* Mark where every candidate ends, and say whether they are all short.
 *
 * The mark is what the pass above reads to know that a character has been
 * accounted for; a candidate that ends past the end of the text, or that is
 * the placeholder, does not set one. Answers minus one where the array is
 * full, one where every candidate is short, nought otherwise. */
int16_t ds_CheckJrtTable(void *d, int16_t base, int16_t n)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t *ta = DS_OWNER_OF(d);
    int32_t  allShort = 1;
    int16_t  i;

    for (i = base; i < base + n; i++) {
        uint8_t *e = DS_ENTRY_AT(d, i);
        int16_t  end = (int16_t)(DE_W(e, DE_AT) + DE_B(e, DE_CHARS));

        if (TA_MARK_AT(ta, end) == 0
            && end < IC_COUNT_AT(in)
            && DE_B(e, DE_POS) != 0x75)
            TA_MARK_AT(ta, end) = 1;

        if (DE_B(e, DE_CHARS) >= 4 || DE_B(e, DE_KANALEN) >= 3)
            allShort = 0;
    }

    if (base + n >= DS_ENTRY_N)
        return -1;
    return allShort ? 1 : 0;
}

/* Sorted by first character. The pool holds the rest
 * of the spelling in Shift-JIS followed by the pronunciation. */
struct jp_counter {
    uint16_t first, offset;
    uint8_t chars, morae;
    struct jp_counter_rules rules;
};
#include "reloq_japanese_counters.inc"

const struct jp_counter_rules *jp_counter_rules_at(int key)
{
    if (key < 1 || (size_t)key > sizeof jp_counters / sizeof jp_counters[0])
        return NULL;
    return &jp_counters[key-1].rules;
}

int16_t ds_JoSuusiSearch(void *d, int16_t at)
{
    uint8_t *in;
    memcpy(&in, DS_AT(d, DS_INPUTCHAR), sizeof in);
    if (at < 0 || at >= IC_COUNT_AT(in)) return 0;
    const char *text = IC_CHAR(in, at);
    int available = IC_COUNT_AT(in) - at;
    uint16_t first = ju_MakeUshort(text);
    size_t count = sizeof jp_counters / sizeof jp_counters[0];
    size_t lo = 0, hi = count;
    while (lo < hi) {
        size_t mid = lo + (hi - lo) / 2;
        if (jp_counters[mid].first < first) lo = mid + 1;
        else hi = mid;
    }

    int16_t found = 0;
    for (size_t i = lo; i < count && found < DS_REC_N; ++i) {
        const struct jp_counter *entry = &jp_counters[i];
        if (entry->first != first) break;
        if (entry->chars > available) continue;
        size_t bytes = (entry->chars - 1) * 2;
        const uint8_t *suffix = jp_counter_pool + entry->offset;
        if (memcmp(text + 2, suffix, bytes)) continue;

        uint8_t *record = DS_REC_AT(d, found);
        int16_t key = (int16_t)(i + 1);
        memcpy(record + JC_ACCENT, &key, sizeof key);
        record[JC_CHARS] = entry->chars;
        record[JC_KANALEN] = entry->morae;
        memcpy(record + JC_KANA, suffix + bytes, entry->morae);
        ++found;
    }
    return found;
}

/* What to do with a character no dictionary knew.
 *
 * Whatever kind it is, something is written, because a sentence with a hole in
 * it has no path through it at all. A katakana run is analysed unless what has
 * already been found is good enough; a full-width letter goes through the
 * English rules; hiragana is spelled out; the long-vowel bar is a placeholder
 * unless a kana came before it, in which case it belongs to that and nothing
 * is written; and anything else is a placeholder.
 *
 * Then the number counters, which are their own small dictionary and only
 * looked at where the parse marks say a number ended here.
 *
 * Last, the character itself is handed back through `out' when nothing
 * readable came of any of it -- which is what the caller says aloud instead.
 *
 * Answers how many candidates there are now, or one past that where the array
 * filled. */
int16_t ds_HandleError(void *d, int16_t at, int16_t written, int16_t base,
                       char *out)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t *ta = DS_OWNER_OF(d);
    uint8_t *e = DS_ENTRY_AT(d, base + written);
    int32_t  marked = 0;
    int32_t  allEmpty;
    int16_t  i;

    switch (IC_KIND_AT(in, at)) {

    case KIND_KATAKANA:
        if (!ds_NeedKatakanaAnalysis(d, base, written))
            break;
        /* Where nothing has been found yet, a mark further along the text
           says some other candidate already covers this. */
        if (written == 0)
            for (i = (int16_t)(at + 1); i < IC_COUNT_AT(in); i++)
                if (TA_MARK_AT(ta, i) != 0) {
                    marked = 1;
                    break;
                }
        if (marked == 0) {
            ds_ProcessKatakana(d, at, e);
            if (ds_CheckJrtTable(d, (int16_t)(base + written), 1) < 0)
                return (int16_t)(written + 1);
            written++;
        }
        break;

    case KIND_LATIN:
    case KIND_ENGWORD:
        ds_ProcessRomanAlphabet(d, at, e);
        if (ds_CheckJrtTable(d, (int16_t)(base + written), 1) < 0)
            return (int16_t)(written + 1);
        written++;
        break;

    case KIND_HIRAGANA:
        ds_ProcessHiragana(d, at, e);
        if (base + written + 1 >= DS_ENTRY_N)
            return (int16_t)(written + 1);
        written++;
        break;

    case KIND_DIGIT:
    case KIND_KANJI:
        break;

    case KIND_CHOON:
        /* A bar after a kana belongs to that kana and is not its own word. */
        if (at != 0 && at > 0
            && (IC_KIND_AT(in, at - 1) == KIND_KATAKANA
                || IC_KIND_AT(in, at - 1) == KIND_HIRAGANA))
            break;
        ds_SetDummySymbol(d, at, e);
        DE_B(e, DE_POS) = 9;
        if (ds_CheckJrtTable(d, (int16_t)(base + written), 1) < 0)
            return (int16_t)(written + 1);
        written++;
        break;

    default:
        ds_SetDummySymbol(d, at, e);
        if (ds_CheckJrtTable(d, (int16_t)(base + written), 1) < 0)
            return (int16_t)(written + 1);
        written++;
        break;
    }

    /* And the number counters, where a number ended here. */
    if (TA_MARK_AT(ta, at) == 3) {
        int16_t found;

        e = DS_ENTRY_AT(d, written + base);
        found = ds_JoSuusiSearch(d, at);
        for (i = 0; i < found; i++) {
            uint8_t *r = DS_REC_AT(d, i);
            int16_t  j;

            DE_W(e, DE_ACCENT) = *(int16_t *)(r + JC_ACCENT);
            DE_B(e, DE_KANALEN) = r[JC_KANALEN];
            DE_B(e, DE_CHARS) = r[JC_CHARS];
            for (j = 0; j < 9; j++)
                DE_B(e, DE_KANA + j) = r[JC_KANA + j];
            DE_B(e, DE_POS) = 0x7d;
            DE_W(e, DE_AT) = at;
            DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
            DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
            DE_L(e, DE_COST) = 0;

            if (base + written + 1 >= DS_ENTRY_N)
                return (int16_t)(written + 1);
            written++;
            e = DS_ENTRY_AT(d, written + base);
        }
    }

    TA_MARK_AT(ta, at) = 0;

    allEmpty = 1;
    for (i = base; i < base + written; i++)
        if (DE_B(DS_ENTRY_AT(d, i), DE_KANALEN) != 0) {
            allEmpty = 0;
            break;
        }

    /* Nothing readable came of it: hand the character itself back, which is
       what the caller will say aloud instead of a reading. */
    if (allEmpty && marked == 0)
        ju_DbCpy(out, IC_CHAR(in, at));
    else
        ju_DbSet(out, 0, 0);
    return written;
}

/* ---- numbers ----------------------------------------------------------- */

/* The number reader uses decimal values for digits, then Japanese
 * scale and indefinite tokens. Separators have their own offset. */
/* What the codes mean where they are not a digit. */
#define NUM_MISSING     0x1a     /* a place word that was not written */
#define NUM_SYMB_BASE   0x13     /* what a counter's index is offset by */
#define NUM_COMMA       0x18     /* the two marks a thousands separator
                                    makes */
#define NUM_COMMA2      0x1b

int16_t ds_IsZKNum(void *d, uint8_t *p)
{
    (void)d;
    int value = jp_kanji_numeral(p);
    return value < JP_TEN ? (int16_t)value : -1;
}

int16_t ds_IsZSNum(void *d, uint8_t *p)
{
    (void)d;
    return ju_IsDBCSNum((const char *)p) ? (int16_t)(p[1] - 0x4f) : -1;
}

int16_t ds_IsZKeta(void *d, uint8_t *p)
{
    (void)d;
    int value = jp_kanji_numeral(p);
    return value >= JP_TEN ? (int16_t)(value - JP_TEN) : -1;
}

int16_t ds_IsZSymb(void *d, uint8_t *p)
{
    (void)d;
    if (p[0] != 0x81) return -1;
    switch (reloq_jp_sjis_pair_to_unicode(p[0], p[1])) {
    case u'．': return 0;
    case u'・': return 1;
    case u'／': return 2;
    case u'〜': return 3;
    case u'－': return 4;
    case u'、': return 5;
    case u'（': return 6;
    case u'）': return 7;
    case u'，': return 8;
    default: return -1;
    }
}

/* Whether the thousands marks in a run of codes are in the wrong places.
 *
 * Two questions, and either one answers yes. Is there anything in the run that
 * is neither a digit nor a mark at all; and, reading backwards, does a mark
 * fall anywhere but every fourth place, or fail to fall there. Answers one for
 * wrong and nought for right, so the caller reads it as "these commas do not
 * group this number". */
int32_t ds_IsCommaPosition(void *d, char *p, int32_t n)
{
    int32_t i;
    int32_t k;

    (void)d;
    for (i = 0; i < n; i++) {
        if (p[i] <= 9)
            continue;
        if (p[i] == NUM_COMMA || p[i] == NUM_COMMA2)
            continue;
        return 1;
    }

    for (i = n - 1, k = 1; i >= 0; i--, k++) {
        int32_t mark = (p[i] == NUM_COMMA || p[i] == NUM_COMMA2);

        if (k % 4 == 0) {
            if (!mark)
                return 1;
        } else if (mark) {
            return 1;
        }
    }
    return 0;
}

/* Whether the character at an index closes a quotation or a bracket. Only the
 * second byte is looked at, the first having been settled by the kind. */
int32_t ds_IsEndOfQuote(void *d, int16_t at)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t  c;

    if (IC_KIND_AT(in, at) != KIND_PUNCT)
        return 0;
    c = (uint8_t)IC_CHAR(in, at)[1];
    return c == 0x43 || c == 0x44 || (c >= 0x46 && c <= 0x49)
           || c == 0x66 || c == 0x68 || c == 0x6a || c == 0x6e || c == 0x70
           || c == 0x72 || c == 0x74 || c == 0x76 || c == 0x78 || c == 0x7a;
}

/* Whether the places already read make a number, and what to do where they do
 * not.
 *
 * The digits and place words read so far are in buf. A place word out of order
 * -- a hundred after a thousand, say -- means what is being read is not one
 * number after all, and the counts are put back to where the last good one
 * ended. Where the order is right but a place word was left out, the mark that
 * says so is appended so that the reading rules speak it anyway.
 *
 * Answers one where the place word was appended and nought where the run was
 * given up on. Either way the counts it was given are saved for next time. */
int16_t ds_CheckKetaOrder(void *d, int16_t *n, int16_t *chars,
                          int16_t *keepN, int16_t *keepChars,
                          int16_t keta, uint8_t *buf)
{
    int16_t bad = 0;
    int16_t digits = 0;
    int16_t bigKeta = 0x63;
    int16_t smallKeta = 0x63;
    int16_t bigAt = -1;
    int16_t i;
    int16_t o;
    int16_t rc = 0;
    uint8_t tmp[20];

    if (keta >= 0 && keta <= 5) {
        for (i = 0; i < *n; i++)
            if (buf[i] >= 0xd && buf[i] <= 0xf) {
                bigKeta = buf[i];
                bigAt = i;
            }

        if (keta <= 2) {
            if (*n > 1) {
                for (i = (int16_t)(bigAt + 1); i < *n; i++)
                    if (buf[i] >= 0xa && buf[i] <= 0xc)
                        smallKeta = buf[i];
                if (smallKeta <= keta + 0xa) {
                    bad = 1;
                    *n = *keepN;
                    *chars = *keepChars;
                } else {
                    for (i = (int16_t)(*n - 2); i < *n; i++)
                        if (buf[i] <= 9)
                            digits++;
                    if (digits == 2) {
                        bad = 1;
                        buf[*n] = NUM_MISSING;
                        (*n)++;
                    }
                }
            } else if (*n == 1 && buf[0] == 0) {
                bad = 1;
                buf[*n] = NUM_MISSING;
                (*n)++;
            }
        } else {
            for (i = 0; i < *n; i++)
                if (buf[i] <= 9)
                    digits++;
            if (bigKeta <= keta + 0xa || bigAt == *n - 1) {
                bad = 1;
                *n = *keepN;
                *chars = *keepChars;
            } else if (digits > 24 - keta * 4) {
                bad = 1;
                buf[*n] = NUM_MISSING;
                (*n)++;
            }
        }
    }

    if (!bad) {
        /* The thousands marks come out before the place word goes in, but only
           where they were in the right places to begin with. */
        if (!ds_IsCommaPosition(d, (char *)buf, *n)) {
            o = 0;
            for (i = 0; i < *n; i++)
                if (buf[i] != NUM_COMMA && buf[i] != NUM_COMMA2)
                    tmp[o++] = buf[i];
            *n = o;
            for (o = 0; o < *n; o++)
                buf[o] = tmp[o];
        }
        rc = 1;
        buf[*n] = (uint8_t)(keta + 0xa);
        (*n)++;
    }
    *keepN = *n;
    *keepChars = *chars;
    return rc;
}

/* Read a run of digits and place words into one candidate entry.
 *
 * It walks forward from a character taking one at a time, and keeps two
 * counts: how far it has got, and how far it had got the last time what it had
 * was a whole number. When a character says the run is not a number after all,
 * the second pair is what the entry is written from -- so "three thousand and"
 * gives back the three thousand and leaves the rest.
 *
 * The counters that may follow a number -- the things a number counts, which
 * is what a Japanese counter word is -- are read here too, and which of them
 * it is decides whether the run goes on. That is what the switch over the nine
 * of them is. The romanizer's number mode changes it: mode two, which is what
 * an English-spelling caller gets, refuses a bare place word.
 *
 * Answers one where an entry was written and nought where the run was refused
 * outright. */
int16_t ds_SetSuushiWord(void *d, int16_t slot, int16_t at)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t *e;
    uint8_t *ta;
    uint8_t *rom;
    uint8_t  buf[20];
    char     pair[2];
    uint16_t numMode = 0;
    int16_t  most;
    int16_t  n = 0, chars = 0;
    int16_t  keepN = 0, keepChars = 0;
    int16_t  backN = 0, backChars = 0;
    int16_t  digits = 0;
    int16_t  idx = 0, i;
    int16_t  lastSymb = -1;
    uint8_t  take = 1, prevTake = 0, state = 0, lastKind = 0, mode = 0x13;
    uint8_t  again = 0;

    if (slot < 0 || slot >= DS_ENTRY_N || at < 0 || at >= IC_COUNT_AT(in))
        return 0;

    e = DS_ENTRY_AT(d, slot);
    ta = DS_OWNER_OF(d);
    rom = *(uint8_t **)(ta + TA_OWNER_AT);

    numMode = *(uint16_t *)(rom + RZ_NUMBER_MODE);
    if (numMode == 0 && *(int32_t *)(rom + RZ_SPELL_ENGLISH) > 0)
        numMode = 2;

    /* How many codes there is room for, which is fewer once the long-reading
       store is more than half full. */
    most = (int8_t)ta[TA_LONGWORDS] < 0x1e ? 0x10 : 9;

    memset(buf, 0x10, sizeof buf);

    /* The sentence terminator may still be present immediately beyond
       the input. Counting it as a 16th symbol makes a 15-digit candidate
       extend past the sentence, so the phrase selector can revisit it. */
    while (take && n < most && at + chars < IC_COUNT_AT(in)) {
        ju_DbCpy(pair, IC_CHAR(in, at + chars));
        chars++;
        prevTake = take;
        take = 0;
        again = 0;

        idx = ds_IsZKNum(d, (uint8_t *)pair);
        if (idx >= 0) {
            buf[n++] = (uint8_t)idx;
            if (lastKind != 0x11) {
                if (mode == 0x12 && buf[n - 2] <= 9) {
                    keepN = (int16_t)(n - 2);
                    keepChars = (int16_t)(chars - 2);
                } else {
                    take = 1;
                    keepN = n;
                    keepChars = chars;
                    lastKind = 0x10;
                }
            }
            continue;
        }

        idx = ds_IsZSNum(d, (uint8_t *)pair);
        if (idx >= 0) {
            buf[n++] = (uint8_t)idx;
            if (lastKind != 0x10 && mode != 0x12) {
                take = 1;
                keepN = n;
                keepChars = chars;
                lastKind = 0x11;
            }
            continue;
        }

        idx = ds_IsZKeta(d, (uint8_t *)pair);
        if (idx >= 0) {
            if (numMode == 2) {
                if (chars == 1 && idx >= 0 && idx <= 8)
                    return 0;
                continue;
            }
            if (chars == 1 && idx >= 3 && idx <= 5)
                return 0;

            if ((state == 1 && (lastSymb == 0 || lastSymb == 1))
                || state == 2) {
                if (state == 2) {
                    keepN = backN;
                    keepChars = backChars;
                }
            } else if (buf[0] == 0) {
                buf[n++] = NUM_MISSING;
                keepN = n;
                keepChars = chars;
            } else if (ds_CheckKetaOrder(d, &n, &chars, &keepN, &keepChars,
                                         idx, buf) == 1) {
                take = 2;
                mode = 0x12;
            }
            continue;
        }

        idx = ds_IsZSymb(d, (uint8_t *)pair);
        if (idx < 0)
            continue;

        if (numMode != 0 && numMode != 2)
            continue;

        buf[n++] = (uint8_t)(idx + NUM_SYMB_BASE);
        lastSymb = idx;

        if (prevTake != 3) {
            switch (idx) {
            case 0: case 1: case 2:
                if (numMode == 2 && idx == 2)
                    break;
                if (state == 1) {
                    take = 0;
                } else {
                    mode = 0x13;
                    take = 3;
                    state = 1;
                }
                again = 1;
                break;
            case 3: case 5: case 8:
                take = 3;
                state = 1;
                again = 1;
                break;
            case 4: case 6:
                if (state == 1) {
                    take = 0;
                } else {
                    state = 2;
                    if (mode != 0x12) {
                        take = 3;
                        backN = (int16_t)(n - 1);
                        backChars = (int16_t)(chars - 1);
                    }
                }
                again = 1;
                break;
            case 7:
                state = 2;
                if (mode != 0x12) {
                    keepN = n;
                    keepChars = chars;
                    backN = (int16_t)(n - 1);
                    backChars = (int16_t)(chars - 1);
                    take = 0;
                }
                again = 1;
                break;
            default:
                break;
            }
            if (again && chars == most)
                keepChars = chars;
        }

        if (numMode == 1) {
            buf[n++] = (uint8_t)(idx + NUM_SYMB_BASE);
            lastSymb = idx;
            if (prevTake != 3) {
                if (idx == 5 || idx == 8) {
                    take = 3;
                    state = 1;
                    again = 1;
                }
                if (again && chars == most)
                    keepChars = chars;
            }
        }
    }

    /* A run that filled the buffer is cut back to the last large place word in
       it, so that what is written is a number rather than the first sixteen
       codes of one. */
    digits = 0;
    if (n == 0x10) {
        for (i = 0; i < 0x10; i++)
            if (buf[i] > 0xc && buf[i] < 0x10)
                digits = (int16_t)(i + 1);
        if (digits != 0) {
            keepN = digits;
            keepChars = digits;
        }
    }

    if (keepN <= 0 || keepChars <= 0 || at + keepChars > IC_COUNT_AT(in))
        return 0;

    if (keepN > 9)
        ds_SetLongWord(d, keepN, e, buf);
    else
        for (i = 0; i < keepN; i++)
            DE_B(e, DE_KANA + i) = buf[i];

    DE_B(e, DE_KANALEN) = (uint8_t)keepN;
    DE_B(e, DE_CHARS) = (uint8_t)keepChars;
    if (buf[keepN - 1] == NUM_MISSING)
        DE_B(e, DE_CHARS)--;
    DE_B(e, DE_POS) = 0x7c;
    DE_W(e, DE_AT) = at;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
    ta[TA_MARKS + (int16_t)(keepChars + at)] = 3;
    return 1;
}

/* The user dictionary, which the search reaches through the romanizer two
 * objects up rather than holding itself. */
struct RomUserDict *ds_getPtrOfUserDict(void *d)
{
    uint8_t *rom = *(uint8_t **)(DS_OWNER_OF(d) + TA_OWNER_AT);

    return *(struct RomUserDict **)(rom + RZ_USERDICT_AT);
}

/* A candidate that stands for a character nothing could read, so that the path
 * search has something to step over. */
int16_t ds_SetDummyWord(void *d, int16_t slot, int16_t at)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t *e = DS_ENTRY_AT(d, slot);

    DE_B(e, DE_KANA) = 0xff;
    DE_B(e, DE_CHARS) = 0;
    DE_B(e, DE_KANALEN) = 0;
    DE_B(e, DE_POS) = 0;
    DE_W(e, DE_AT) = at;
    DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
    DE_B(e, DE_ATTR) = 0;
    DE_B(e, DE_ATTR2) = 0x41;
    DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
    return 1;
}

/* ---- the search itself ------------------------------------------------- */

/* One candidate copied over another, which the two filters below both do.
 * Everything but the link is carried across, the reading last because how much
 * of it there is comes from the entry being copied. */
static void copyEntry(void *d, int16_t slot, int32_t from, int32_t to)
{
    uint8_t *src = DS_ENTRY_AT(d, (int16_t)(slot + from));
    uint8_t *dst = DS_ENTRY_AT(d, (int16_t)(slot + to));
    int32_t  i;

    DE_B(dst, DE_POS)     = DE_B(src, DE_POS);
    DE_B(dst, DE_ATTR)    = DE_B(src, DE_ATTR);
    DE_B(dst, DE_ATTR2)   = DE_B(src, DE_ATTR2);
    DE_W(dst, DE_AT)      = DE_W(src, DE_AT);
    DE_L(dst, DE_MARK)    = DE_L(src, DE_MARK);
    DE_W(dst, DE_OFFSET)  = DE_W(src, DE_OFFSET);
    DE_L(dst, DE_COST)    = DE_L(src, DE_COST);
    DE_B(dst, DE_CHARS)   = DE_B(src, DE_CHARS);
    DE_B(dst, DE_KANALEN) = DE_B(src, DE_KANALEN);
    DE_W(dst, DE_ACCENT)  = DE_W(src, DE_ACCENT);
    for (i = 0; i < DE_B(src, DE_KANALEN); i++)
        DE_B(dst, DE_KANA + i) = DE_B(src, DE_KANA + i);
}

/* Every way of reading the sentence, written into the candidate array.
 *
 * This is what the whole of the rest of DictSearch is for. It walks the text
 * one character at a time and, at each place a parse mark says a word may
 * begin, checks user readings, the Latin supplement, function words, the
 * packed Japanese lexicon and the English analysis. It returns candidate
 * entries beginning at the slot the last character finished on, and JPath
 * afterwards picks a way through them.
 *
 * Three things are worth knowing before reading it.
 *
 * A character with no parse mark is skipped outright. The marks are written by
 * CheckJrtTable and by SetSuushiWord as the walk goes, so the walk is deciding
 * as it goes which characters can still start a word; a character no candidate
 * reached is not a place a word may begin.
 *
 * The caller's own text can carry marks of its own, and the byte it holds at
 * this character's place becomes the mode. One means the caller gave a reading
 * for this stretch -- the SNLK chain -- and two means leave the stretch alone
 * altogether. In mode one the candidates are filtered twice afterwards, first
 * to those whose reading matches what the caller asked for and then, if more
 * than one survives, to those the caller's own dictionary produced.
 *
 * And an annotation that names a parameter takes effect here rather than on
 * the output side, because here is where the text position and the annotation
 * position are both known.
 *
 * Answers how many candidates the last character produced, or a negative from
 * the user-dictionary lookup. */
int16_t ds_Do(void *d)
{
    uint8_t     *in = DS_INPUT(d);
    uint8_t     *ta = DS_OWNER_OF(d);
    uint8_t     *rom = *(uint8_t **)(ta + TA_OWNER_AT);
    Annotation  *anno = *(Annotation **)(ta + TA_ANNOTATION_AT);
    const char  *got = NULL;
    const char  *lastGot = NULL;
    char         want[2];
    int16_t      slot = 0;
    int16_t      n = 0;
    int16_t      at;
    int16_t      dummy = 0;
    int16_t      rc;
    int32_t      i;

    want[0] = 0;
    want[1] = want[0];

    memset(DS_AT(d, DS_ENTRY), 0, DS_ENTRY_N * DS_ENTRY_SIZE);
    for (i = 0; i < DS_ENTRY_N; i++)
        DE_W(DS_ENTRY_AT(d, (int16_t)i), DE_AT) = -1;
    DS_W(d, DS_COUNT) = 0;

    for (at = 0; at < IC_COUNT_AT(in); at++, n = 0) {
        const char   *raw;
        RomUserDict  *udict;
        uint8_t      *node;
        int32_t       kind;
        int32_t       j, k, kept;

        /* An annotation standing before this character, taken once. */
        if ((int8_t)anno->count > 0) {
            got = an_GetLastAnno(anno, IC_OFFSET_AT(in, at), 0);
            if (got != NULL && got != lastGot) {
                if (rp_isAnnotationsInText(*(RomInstParam **)
                                           (rom + RZ_PARAM_AT)))
                    rz_GetParameter(rom,
                                    (char *)(uintptr_t)(const void *)got);
                lastGot = got;
            }
        }

        /* What the caller's own text says about this character. */
        raw = *(const char **)(ta + TA_RAW_AT);
        DS_L(d, DS_USERDICT_MODE) =
            (uint8_t)raw[(int16_t)(IC_LENGTH_AT(in)
                                   + IC_OFFSET_AT(in, at))];
        if (DS_L(d, DS_USERDICT_MODE) == 1) {
            DS_P(d, DS_USERDICT_WORD) =
                ic_GetSnlkTableAt(in, IC_OFFSET_AT(in, at));
            if (DS_P(d, DS_USERDICT_WORD) == NULL)
                DS_L(d, DS_USERDICT_MODE) = 0;
        }
        node = (uint8_t *)DS_P(d, DS_USERDICT_WORD);

        if (ta[TA_MARKS + at] == 0 || DS_L(d, DS_USERDICT_MODE) == 2
            || ju_DbCmp(IC_CHAR(in, at), want))
            continue;

        int window_added = 0;
        dummy = 0;
        if (at == 0)
            n = ds_SetDummyWord(d, slot, 0);
        if (at > 0 && ds_IsEndOfQuote(d, (int16_t)(at - 1))) {
            n = ds_SetDummyWord(d, slot, at);
            dummy = 1;
        }

        if (DS_L(d, DS_USERDICT_MODE) == 0
            || (DS_L(d, DS_USERDICT_MODE) == 1
                && SN_B(node, SN_TRANS) == 0xff)) {
            if (DS_L(d, DS_USERDICT_MODE) == 0
                && IC_KIND_AT(in, at) == KIND_DIGIT)
                n = (int16_t)(n + ds_SetSuushiWord(d, (int16_t)(slot + n),
                                                   at));

            udict = ds_getPtrOfUserDict(d);
            kind = IC_KIND_AT(in, at);
            int window_length = 0;
            if ((kind == KIND_LATIN || kind == KIND_ENGWORD) &&
                *(int32_t *)(rom + RZ_SPELL_ENGLISH) == 0)
                window_length = jp_window_span(d, at);
            if (*(int32_t *)(rom + RZ_SPELL_ENGLISH) == 0
                || (kind != KIND_LATIN && kind != KIND_ENGWORD)) {
                if (udict->dict != NULL) {
                    rc = rud_lookup(udict, (uint8_t *)IC_CHAR(in, at), at,
                                    (int16_t)(slot + n));
                    if (rc < 0)
                        return rc;
                    n = (int16_t)(n + rc);
                }
                if (!window_length && (kind == KIND_LATIN || kind == KIND_ENGWORD))
                    n = (int16_t)(n + jp_latin_candidates(d, (int16_t)(slot + n), at));
            }

            if (DS_L(d, DS_USERDICT_MODE) == 0)
                n = (int16_t)(n + ds_LookupFuncWordDict(d,
                                                        (int16_t)(slot + n),
                                                        at));
            if(kind!=KIND_LATIN&&kind!=KIND_ENGWORD)
                n=(int16_t)(n+japanese_word_candidates(d,(int16_t)(slot+n),at));
            if (window_length && slot + n < DS_ENTRY_N &&
                jp_window_reading(d, DS_ENTRY_AT(d, slot+n), at, window_length)) {
                window_added = 1;
                ++n;
            } else if (*(int32_t *)(rom + RZ_SPELL_ENGLISH) == 0)
                n = (int16_t)(n
                              + ds_LookupEngWordDictFromText(d,
                                                    (int16_t)(slot + n), at));

            /* In mode one, keep only what the caller asked for. */
            if (DS_L(d, DS_USERDICT_MODE) == 1) {
                j = (at == 0 || dummy == 1) ? 1 : 0;
                k = j;
                kept = 0;
                for (; j < n; j++) {
                    uint8_t *src = DS_ENTRY_AT(d, (int16_t)(slot + j));

                    if (!ju_YomiCmp(SN_P(node, SN_YOMI),
                                    SN_B(node, SN_YOMI_N),
                                    &DE_B(src, DE_KANA),
                                    DE_B(src, DE_KANALEN)))
                        continue;
                    kept++;
                    copyEntry(d, slot, j, k);
                    k++;
                }
                DE_W(DS_ENTRY_AT(d, (int16_t)(slot + k)), DE_AT) = -1;
                n = (int16_t)kept;
                if (at == 0 || dummy == 1)
                    n++;

                /* And of those, the ones the caller's own dictionary made. */
                if (n > 1) {
                    j = (at == 0 || dummy == 1) ? 1 : 0;
                    k = j;
                    kept = 0;
                    for (; j < n; j++) {
                        uint8_t *src = DS_ENTRY_AT(d, (int16_t)(slot + j));

                        if (DE_B(src, DE_POS) != 0x7e)
                            continue;
                        kept++;
                        copyEntry(d, slot, j, k);
                        k++;
                    }
                    if (kept > 0) {
                        DE_W(DS_ENTRY_AT(d, (int16_t)(slot + k)),
                             DE_AT) = -1;
                        n = (int16_t)kept;
                        if (at == 0 || dummy == 1)
                            n++;
                    } else {
                        n = 1;
                    }
                }
            }
        }

        /* Where the caller gave a reading and nothing else was found, the
           reading itself becomes the candidate. */
        if (DS_L(d, DS_USERDICT_MODE) == 1
            && ((at == 0 && n == 1) || (dummy == 1 && n == 1) || n == 0)) {
            uint8_t *e = DS_ENTRY_AT(d, (int16_t)(slot + n));

            DE_B(e, DE_CHARS) = SN_B(node, SN_CHARS);
            DE_B(e, DE_KANALEN) = SN_B(node, SN_YOMI_N);
            if (DE_B(e, DE_KANALEN) > 9) {
                if ((int8_t)ta[TA_LONGWORDS] >= 0x1e) {
                    for (i = 0; i < 9; i++)
                        DE_B(e, DE_KANA + i) = SN_B(node, SN_YOMI + i);
                } else {
                    ds_SetLongWord(d, DE_B(e, DE_KANALEN), e,
                                   SN_P(node, SN_YOMI));
                }
            } else {
                for (i = 0; i < DE_B(e, DE_KANALEN); i++)
                    DE_B(e, DE_KANA + i) = SN_B(node, SN_YOMI + i);
            }
            DE_W(e, DE_ACCENT) = SN_B(node, SN_TRANS) != 0xff
                                 ? SN_B(node, SN_TRANS) : 0;
            DE_B(e, DE_ATTR) = 0x58;
            DE_B(e, DE_ATTR2) = 1;
            DE_B(e, DE_POS) = 0x7e;
            DE_W(e, DE_AT) = at;
            DE_L(e, DE_MARK) = IC_MARK_AT(in, at);
            DE_W(e, DE_OFFSET) = IC_OFFSET_AT(in, at);
            DE_L(e, DE_COST) = 10;
            n++;
            DE_W(DS_ENTRY_AT(d, (int16_t)(slot + n)), DE_AT) = -1;
        }

        rc = ds_CheckJrtTable(d, slot, n);
        if (rc < 0) {
            DS_W(d, DS_COUNT) = (int16_t)(slot + n);
            return n;
        }

        /* Avoid submitting a competing substitution for the same word. */
        if (!window_added && DS_L(d, DS_USERDICT_MODE) == 0)
            n = ds_HandleError(d, at, n, slot, want);

        DS_W(d, DS_COUNT) = (int16_t)(slot + n);
        slot = DS_W(d, DS_COUNT);
    }
    return n;
}

/* Chain the individual function-word matches into phrases. */
#define FZ_UW(f, off)      (*(uint16_t *)((uint8_t *)(f) + (off)))

/* A run of function words from a place, round after round, until a round adds
 * nothing. Each round starts where the last one's finds ended. */
int16_t ds_FzkParsing(void *d, uint8_t *vec, int16_t at)
{
    int16_t n;
    int16_t i, k;
    int16_t zero = 0;
    int16_t total = 0;
    int16_t first;
    int16_t last;
    uint8_t buf[14];

    for (i = 0; i < DS_FZK_N; i++) {
        FZ_B(DS_FZK_AT(d, i), FZ_MARK) = 0xff;
        FZ_B(DS_FZK_AT(d, i), FZ_FLAGS) = 0;
    }

    n = ds_SearchFuncWordDict(d, vec, at, total, dm_GetFuncDictEx(), zero);
    if (n == 0)
        return n;

    total = n;
    first = 0;
    last = n;

    for (;;) {
        for (i = first; i < last; i++) {
            int16_t row;
            int16_t bit;

            for (k = 0; k < 14; k++)
                buf[k] = 0;
            row = (int16_t)((FZ_W(DS_FZK_AT(d, i), FZ_KEY) - 1) / 8);
            bit = (int16_t)((FZ_W(DS_FZK_AT(d, i), FZ_KEY) - 1) % 8);
            if (row >= 14)
                continue;
            buf[row] = (uint8_t)(0x80 >> bit);
            at = (int16_t)(FZ_UW(DS_FZK_AT(d, i), FZ_AT) + 1);
            n = ds_SearchFuncWordDict(d, buf, at, total, dm_GetFuncDictEx(),
                                      zero);
            if (n > 0) {
                for (k = total; k <= total + n - 1; k++)
                    FZ_B(DS_FZK_AT(d, k), FZ_MARK) = (uint8_t)i;
                total = (int16_t)(total + n);
                if (total > DS_FZK_N)
                    return total;
            }
        }
        first = last;
        last = total;
        if (first >= last)
            return last;
    }
}

/* The same walk backwards through the dictionary that carries the phrase
 * vectors, which is what the analyser uses where it has to guess. The vector
 * is seeded from one entry of that dictionary's own table and then taken from
 * each word found, so that every round asks what may follow what was just
 * found. */
int16_t ds_FzkParsingReverse(void *d)
{
    uint8_t *in = DS_INPUT(d);
    uint8_t  vec[14];
    uint8_t  key;
    int16_t  n;
    int16_t  i, k;
    int16_t  at = 0;
    int16_t  total = 0;
    int16_t  zero = 0;
    int16_t  first;
    int16_t  last;

    key = 1; /* The first phrase vector seeds an unknown stem. */
    for (i = 0; i < 14; i++)
        vec[i] = dm_GetPhrVectorAt((uint16_t)((key - 1) * 14 + i));

    memset(DS_AT(d, DS_FZK), 0, DS_FZK_N * DS_FZK_SIZE);
    for (i = 0; i < DS_FZK_N; i++) {
        FZ_B(DS_FZK_AT(d, i), FZ_MARK) = 0xff;
        FZ_B(DS_FZK_AT(d, i), FZ_FLAGS) = 0xff;
    }

    n = ds_FzkSearchUnknown(d, vec, (uint16_t)at, total, dm_GetFuncDict(),
                            zero);
    if (n == 0)
        return n;

    total = n;
    first = 0;
    last = n;

    for (;;) {
        for (i = first; i < last; i++) {
            key = dm_GetFuncDict()[4 + FZ_W(DS_FZK_AT(d, i), FZ_WORD)];
            for (k = 0; k < 14; k++)
                vec[k] = dm_GetPhrVectorAt((uint16_t)((key - 1) * 14 + k));
            at = (int16_t)(FZ_UW(DS_FZK_AT(d, i), FZ_AT) + 1);
            if ((uint16_t)at < (uint16_t)IC_COUNT_AT(in))
                n = ds_FzkSearchUnknown(d, vec, (uint16_t)at, total,
                                        dm_GetFuncDict(), zero);
            else
                n = 0;
            if (n != 0) {
                for (k = total; k <= total + n - 1; k++)
                    FZ_B(DS_FZK_AT(d, k), FZ_MARK) = (uint8_t)i;
                total = (int16_t)(total + n);
                if (total >= DS_FZK_N)
                    return total;
            }
        }
        first = last;
        last = total;
        if (first >= last)
            return last;
    }
}

/* ---- making and unmaking one ----------------------------------------- */

/* The search is handed the analysis it belongs to and takes the reader out of
   it, which is the only thing it keeps a pointer to besides the owner. */
void *dsr_ctor(void *d, void *analysis)
{
    DS_P(d, DS_OWNER_AT)  = analysis;
    memcpy(DS_AT(d, DS_INPUTCHAR), (uint8_t *)analysis + TA_INPUTCHAR_AT, sizeof(void *));
    return d;
}

void *dsr_destroy(void *d, int32_t freeIt)
{
    if (freeIt & 1)
        cpp_delete(d);
    return d;
}
