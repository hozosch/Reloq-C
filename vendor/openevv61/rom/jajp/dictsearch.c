/* Japanese candidate search. The active Japanese lexical path is
 * japanese_word_candidates. The previous normal, kana, single-kanji and
 * single-kanji kana dictionaries and their access paths have been removed.
 * English word banks and the supplement still serve Latin input. */
#include <string.h>
#include "jprom.h"
#include "reloq_japanese_encoding.h"
#include "reloq_english_ow.inc"
#include "reloq_japanese_mora.h"
#include "reloq_japanese_latin.h"
#include "dictsearch.h"
#include "txtanal.h"
#include "japanese_words.inc"

/* Reaching a field. The block is bytes and these say how to read one, at the
   offsets rom/jajp/dictsearch.h works out. */
#define DS_AT(d, off)      ((uint8_t *)(d) + (off))
#define DS_B(d, off)       (*(uint8_t *)DS_AT(d, off))
#define DS_W(d, off)       (*(int16_t *)DS_AT(d, off))
#define DS_L(d, off)       (*(int32_t *)DS_AT(d, off))
#define DS_P(d, off)       (*(void **)DS_AT(d, off))

#define DS_INPUT(d)        ((uint8_t *)DS_P(d, DS_INPUTCHAR))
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
   is immutable; Latin analysis still includes legacy dictionaries and rules. */
static const uint8_t *japanese_word_node(unsigned level,uint32_t offset,
    uint32_t span,uint16_t key,uint32_t *child,uint32_t *child_span)
{
    unsigned page=offset>>17;
    if(level>=10||page>=10||span<2)return NULL;
    const struct jp_word_bank *bank=japanese_words+level*10+page;
    offset&=0x1ffff;
    if(!bank->data||offset>bank->size||span>bank->size-offset)return NULL;
    const uint8_t *data=bank->data+offset;
    size_t low=0,high=span-1;
    while(low<high) {
        size_t mid=low+(high-low)/2,node=mid;
        while(node&&data[node]!=255)--node;
        if(data[node]!=255||node+3>=span)return NULL;
        unsigned here=(unsigned)data[node+1]*256+data[node+2];
        if(here==key) {
            size_t at=node+3;unsigned counts=data[at++];
            unsigned a=counts>>4,b=counts&15;
            if(a>4||b>4||at+a+b>span)return NULL;
            *child=0;*child_span=0;
            while(a--)*child=(*child<<7)+data[at++];
            while(b--)*child_span=(*child_span<<7)+data[at++];
            return data+at;
        }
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

static int16_t japanese_word_candidates(void *d,int16_t base,int16_t at)
{
    uint8_t *in=DS_INPUT(d);int16_t written=0,hira=0;
    uint32_t offset=0,span=0x189f0;
    for(unsigned level=0;level<10&&at+(int)level<IC_COUNT_AT(in)&&span;++level) {
        int16_t last=(int16_t)(at+level);
        uint16_t key=ju_MakeUshort(IC_CHAR(in,last));
        const uint8_t *p=japanese_word_node(level,offset,span,key,&offset,&span);
        if(!p)break;
        hira+=IC_KIND_AT(in,last)==KIND_HIRAGANA;
        if(last+1<IC_COUNT_AT(in)) {
            int16_t y=ds_GetYoonIndex(d,IC_CHAR(in,last+1));
            if((y>=0&&y<8)||(y>=10&&y<18))continue;
            int32_t kind=IC_KIND_AT(in,last),next=IC_KIND_AT(in,last+1);
            if((kind==KIND_KATAKANA||kind==KIND_CHOON)&&next==KIND_CHOON)continue;
        }
        for(;*p!=255;p+=4+(p[0]&15)) {
            if(base+written>=DS_ENTRY_N)return written;
            uint8_t *e=DS_ENTRY_AT(d,base+written);unsigned len=p[0]&15;
            if(len>9&&(uint8_t)DS_OWNER_OF(d)[TA_LONGWORDS]>=TA_LONGWORD_N)continue;
            DE_W(e,DE_ACCENT)=p[0]>>4;DE_B(e,DE_KANALEN)=len;
            DE_B(e,DE_CHARS)=(uint8_t)(level+1);DE_B(e,DE_HIRAGANA)=(uint8_t)hira;
            DE_B(e,DE_ATTR)=p[1];DE_B(e,DE_ATTR2)=p[2];DE_B(e,DE_POS)=p[3];
            if(len>9)ds_SetLongWord(d,(int16_t)len,e,(uint8_t *)(p+4));
            else memcpy(e+DE_KANA,p+4,len);
            DE_W(e,DE_AT)=at;DE_L(e,DE_MARK)=IC_MARK_AT(in,at);
            DE_W(e,DE_OFFSET)=IC_OFFSET_AT(in,at);DE_L(e,DE_COST)=0;
            if(len==(unsigned)hira&&len<4&&!DE_B(e,DE_POS))DE_B(e,DE_ATTR2)|=0x41;
            ++written;
        }
    }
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

    if (DE_B(e, DE_KANALEN) > KANA_INLINE) {
        ds_SetLongWord(d, (int16_t)DE_B(e, DE_KANALEN), e, buf);
    } else {
        for (j = 0; j < DE_B(e, DE_KANALEN); j++)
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

/* Every word of the supplement dictionary that starts here.
 *
 * The supplement is flat rather than a trie: blocks of a thousand bytes, each
 * a run of self-delimiting records in order, and an index that says which
 * first character each block starts at. The walk finds the first block that
 * could hold the word and reads forward from there. */
int16_t ds_LookupUserDict(void *d, const uint8_t *dict, char *text,
                          int16_t slot, const uint8_t *index, int16_t at,
                          int16_t unused)
{
    int32_t  incontext = DS_INCONTEXT(d);
    int16_t  written = 0;
    int16_t  ti = 0;
    uint16_t key;
    int16_t  i = 0;
    int16_t  found = 0;
    int16_t  block = 0;
    int16_t  end;
    int16_t  b;
    uint16_t here = 0;

    (void)unused;
    if (slot >= DS_ENTRY_N)
        return 0;

    key = ju_MakeUshort(text);
    do {
        here = ju_MakeUshort((const char *)(index + i * 2));
        if (!found && here >= key) {
            block = i;
            found = 1;
        }
        i++;
    } while (key >= here && i < 0x78);
    if (i == 0x78)
        block = (int16_t)(i - 1);
    end = i;

    for (b = block; b < end; b++) {
        const uint8_t *p = dict + b * 0x3e8;

        while (p[UH_LEN] != 0) {
            int16_t        ti2 = ti;
            const uint8_t *q = p + UH_TEXT;
            uint16_t       recKey = ju_MakeUshort((const char *)q);
            int16_t        n;

            key = ju_MakeUshort(&text[ti2 * 2]);
            if (key != recKey) {
                if (key <= recKey)
                    return written;
                p += p[UH_LEN];
                continue;
            }

            for (n = 0; key == recKey && n < p[UH_CHARS]; n++) {
                q += 2;
                recKey = ju_MakeUshort((const char *)q);
                ti2++;
                key = ju_MakeUshort(&text[ti2 * 2]);
            }

            if (n != p[UH_CHARS]) {
                if (key <= recKey)
                    return written;
                p += p[UH_LEN];
                continue;
            }

            if (!incontext || DS_CONTEXT(d)[SN_CHARS] == p[UH_CHARS]) {
                if (ds_WriteUserData(d, p, slot, at) == 1) {
                    written++;
                    slot++;
                }
            }
            p += p[UH_LEN];
        }
    }
    return written;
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

/* Every word of the English dictionary that the romaji in `roman' spells.
 *
 * The mark argument is what says the word ran up to a character of the kind
 * the walk above stops on, and it makes the entry carry a part of speech of
 * its own rather than the record's. */
int16_t ds_LookupEngWordDict(void *d, uint8_t *roman, int16_t slot,
                             int16_t at, int16_t want, int32_t mark)
{
    int32_t  incontext;
    int16_t  written = 0;
    int16_t  ti = 0;
    uint16_t key;
    int16_t  i = 0;
    int16_t  found = 0;
    int16_t  block = 0;
    int16_t  end;
    int16_t  b;
    uint16_t here = 0;

    if (slot >= DS_ENTRY_N)
        return 0;
    incontext = DS_INCONTEXT(d);

    key = ju_MakeUshort((const char *)roman);
    do {
        here = ju_MakeUshort((const char *)dm_GetEDictHashAt((uint16_t)(i * 2)));
        if (!found && here >= key) {
            block = i > 0 ? (int16_t)((uint16_t)i + (uint16_t)i - 1) : 0;
            found = 1;
        }
        i++;
    } while (key >= here && i * 2 < 0x78);
    /* IBM tests for 0x78 here as well, and the loop above cannot reach it:
       its own bound is i twice that. Left as it is. */
    if (i == 0x78)
        block = (int16_t)(i - 1);
    end = (int16_t)(i * 2);

    for (b = block; b < end && b < jajp_s_apszEng_n; b++) {
        const uint8_t *p = jajp_s_apszEng[(uint16_t)b];

        while (p != NULL && p[UH_LEN] != 0) {
            int16_t        ti2 = ti;
            const uint8_t *q = p + UH_TEXT;
            uint16_t       recKey = ju_MakeUshort((const char *)q);
            int16_t        n;

            key = ju_MakeUshort((const char *)&roman[ti2 * 2]);
            if (key != recKey) {
                if (key <= recKey)
                    return written;
                p += p[UH_LEN];
                continue;
            }

            for (n = 0;;) {
                if (key != recKey || n >= p[UH_CHARS])
                    break;
                n++;
                if (n >= p[UH_CHARS])
                    break;
                q += 2;
                recKey = ju_MakeUshort((const char *)q);
                ti2++;
                key = ju_MakeUshort((const char *)&roman[ti2 * 2]);
            }

            if (n != p[UH_CHARS]) {
                if (key <= recKey)
                    return written;
                p += p[UH_LEN];
                continue;
            }

            if (n == want
                && (!incontext || DS_CONTEXT(d)[SN_CHARS] == p[UH_CHARS])
                && ds_WriteUserData(d, p, slot, at) == 1) {
                uint8_t *entry = DS_ENTRY_AT(d, slot);
                int16_t size = DE_B(entry, DE_KANALEN);
                if (!incontext && size <= KANA_INLINE)
                    jp_english_ow_length(DS_INPUT(d), at, want, entry + DE_KANA, size);
                if (mark)
                    DE_B(entry, DE_POS) = 0xe;
                written++;
                slot++;
            }
            p += p[UH_LEN];
        }
    }
    return written;
}

/* The run of full-width letters starting here, as one English word.
 *
 * It lowercases as it goes and stops at a capital following a small letter,
 * which is how a name written as one run comes apart into its words. Two
 * hashes are appended, which is what the dictionary's own records end with. */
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

/* The kana a phrase may not begin with: a doubled consonant, the three small
   y-kana, and the syllabic n. A word whose flag says it starts a phrase does
   not, if the character after it is one of these. */
static const char *const NOT_INITIAL[] = {
    "\x82\xc1",                 /* the small tsu */
    "\x82\xe1", "\x82\xe3", "\x82\xe5",   /* small ya, yu, yo */
    "\x82\xf1",                 /* n */
    NULL
};

/* Where the hiragana begin, which is what the function dictionary's index is
   measured from, and the first code past the end of it. */
static const char HIRAGANA_FIRST[] = "\x82\xa0";
#define HIRAGANA_PAST   0x82ff

/* The long-vowel bar, which continues a function word rather than ending it. */
static const char LONG_BAR[] = "\x81\x5b";

/* Where the index and the records live inside the function dictionary. */
#define FD_INDEX        0        /* one int16 per hiragana */
#define FD_INDEX_LAST   0xa6     /* and one more for everything past them */
#define FD_RECORDS      0xa8

/* Every word of one trie node that the preceding phrase can take.
 *
 * The node's words are tried in turn and each against all fourteen of the bit
 * vector's bytes; a word is taken on the first byte where its own vector and
 * the caller's agree. What is written is a row of the function-word array
 * rather than a candidate entry, because what a function word is worth cannot
 * be settled until the pass above has looked its phrase type up.
 *
 * Answers how many rows were written. */
int16_t ds_HitFuncWordDict(void *d, const uint8_t *head, int16_t slot,
                           int16_t at, int16_t count, int16_t run,
                           int16_t hiragana, const uint8_t *vec,
                           const uint8_t *dict, int16_t flag)
{
    uint8_t       *in = DS_INPUT(d);
    const uint8_t *p = head + FN_WORD;
    uint16_t       next = ju_MakeUshort(IC_CHAR(in, at + 1));
    int16_t        written = 0;
    int16_t        i;

    for (i = 0; i < count; i++, p += p[FW_LEN]) {
        int16_t j;

        if (p[FW_KEY] == 0x5e)
            continue;

        for (j = 0; j < 14; j++) {
            uint8_t  mine;
            uint8_t  theirs;
            uint8_t *f;

            if (p[FW_PHRVEC] < 1)
                break;
            mine = dm_GetPhrVectorAt((uint16_t)((p[FW_PHRVEC] - 1) * 14 + j));
            theirs = vec[j];
            if ((mine & theirs) == 0)
                continue;

            /* Where the caller asked for phrase starts only, a word that is
               not marked as one is passed over. */
            if (flag != 0
                && (flag != 1 || (p[FW_KAKARI] & 0x40) == 0))
                break;

            if (slot >= DS_FZK_N)
                return written;
            f = DS_FZK_AT(d, slot);

            FZ_B(f, FZ_CHARS) = (uint8_t)run;
            FZ_B(f, FZ_HIRAGANA) = (uint8_t)hiragana;
            FZ_W(f, FZ_KEY) = (int16_t)(uint16_t)p[FW_KEY];
            FZ_W(f, FZ_WORD) = (int16_t)(p - dict);
            FZ_W(f, FZ_AT) = at;
            FZ_W(f, FZ_OFFSET) = IC_OFFSET_AT(in, at - run + 1);

            /* Whether this word begins a phrase. It says so itself, and the
               character after it can still say otherwise: nothing may begin
               with a doubled consonant, a small y-kana or an n. */
            {
                int32_t starts = (p[FW_KAKARI] & 0x80) != 0;
                int     k;

                for (k = 0; starts && NOT_INITIAL[k] != NULL; k++)
                    if (next == ju_MakeUshort(NOT_INITIAL[k]))
                        starts = 0;
                FZ_B(f, FZ_FLAGS) = (uint8_t)(starts ? 1 : 0);
            }
            if ((dm_GetPenaltyAt((uint16_t)((p[FW_PENALTY] - 1) * 14 + j))
                 & theirs) != 0)
                FZ_B(f, FZ_FLAGS) = (uint8_t)(FZ_B(f, FZ_FLAGS) | 2);

            written++;
            slot++;
            break;
        }
    }
    return written;
}

/* Walk the function-word trie from the character at `at'.
 *
 * The index is one entry per hiragana, so the first character picks where in
 * the dictionary to start without any search at all; everything at or past the
 * end of the hiragana shares the last entry. From there it is an ordinary trie
 * walk, except that a long-vowel bar does not end a word -- the same node is
 * asked again with the bar counted in.
 *
 * Answers how many rows of the function-word array were written. */
int16_t ds_SearchFuncWordDict(void *d, const uint8_t *vec, int16_t at,
                              int16_t slot, const uint8_t *dict, int16_t flag)
{
    uint8_t       *in = DS_INPUT(d);
    int16_t        run = 1;
    int16_t        hira = 0;
    int16_t        written = 0;
    uint16_t       idx;
    uint16_t       key = ju_MakeUshort(IC_CHAR(in, at));
    const uint8_t *p;
    int32_t        done = 0;
    int16_t        count = 0;

    if (key < ju_MakeUshort(HIRAGANA_FIRST))
        return written;

    if (key < HIRAGANA_PAST)
        idx = ju_MakeUshort((const char *)
                            (dict + (key - ju_MakeUshort(HIRAGANA_FIRST) + 1)
                             * 2));
    else
        idx = ju_MakeUshort((const char *)(dict + FD_INDEX_LAST));
    if (idx == 0xffff || idx == 0)
        return written;

    p = dict + FD_RECORDS + idx;
    if (IC_KIND_AT(in, at) == KIND_HIRAGANA)
        hira++;

    while (!done) {
        uint16_t nodeKey = (uint16_t)((p[FN_KEY] << 8) + p[FN_KEY + 1]);

        if (key == nodeKey) {
            count = (int16_t)(p[FN_FLAGS] >> 4);
            if (count != 0) {
                int16_t w = ds_HitFuncWordDict(d, p, slot, at, count, run,
                                               hira, vec, dict, flag);

                slot = (int16_t)(slot + w);
                written = (int16_t)(written + w);
            }
            at++;
            key = ju_MakeUshort(IC_CHAR(in, at));
            if (IC_KIND_AT(in, at) == KIND_HIRAGANA)
                hira++;
            run++;

            /* A bar after it lengthens the same word rather than starting a
               new one, so the node is asked again with the bar counted in. */
            if (key == ju_MakeUshort(LONG_BAR) && count != 0) {
                int16_t w = ds_HitFuncWordDict(d, p, slot, at, count, run,
                                               hira, vec, dict, flag);

                slot = (int16_t)(slot + w);
                written = (int16_t)(written + w);
                at++;
                key = ju_MakeUshort(IC_CHAR(in, at));
                if (IC_KIND_AT(in, at) == KIND_HIRAGANA)
                    hira++;
                run++;
            }

            if (p[FN_CHILD] == 0)
                done = 1;
            else
                p += 2 + p[FN_CHILD];
            continue;
        }

        if (key > nodeKey) {
            uint16_t skip = (uint16_t)(((p[FN_FLAGS] & 0xf) << 8)
                                       + p[FN_SIBLING]);

            if (skip == 0)
                done = 1;
            else
                p += 3 + skip;
            continue;
        }
        done = 1;
    }
    return written;
}

/* Every function word that can start at `at', as candidate entries.
 *
 * The vector handed to the search is all ones, which is to say anything at
 * all may precede: this is the pass that finds what is there rather than the
 * one that chooses. What comes back is a row per match, and each becomes a
 * candidate entry here -- the reading copied out, the accent read from its own
 * table, and the part of speech worked out by describing the word in four
 * bytes and finding the row of the phrase-type table that matches.
 *
 * Those four bytes are the whole of what a function word is to the path
 * search: nothing, a fixed one, what its kakari row says about what it
 * attaches to, and the key byte its dictionary record carries. */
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
        uint8_t        kakari;
        uint8_t        tg[4];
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

        kakari = dm_GetKakariAt((uint16_t)
                                (((dict[off + FW_KAKARI] - 1) & 0x3f) * 6 + 4));

        for (j = 0; j < 4; j++)
            tg[j] = 0;
        tg[1] = 1;
        tg[3] = FZ_B(f, FZ_KEY);
        switch (kakari) {
        case 1:            tg[2] = 0x20; break;
        case 2: case 4:    tg[2] = 0x40; break;
        case 8:            tg[1] = (uint8_t)(tg[1] | 0x10); break;
        default:           break;
        }

        for (j = 0x80; j < 0xb4; j++)
            if (tg[0] == dm_GetTGAt2((uint8_t)j, 0)
                && tg[1] == dm_GetTGAt2((uint8_t)j, 1)
                && tg[2] == dm_GetTGAt2((uint8_t)j, 2)
                && tg[3] == dm_GetTGAt2((uint8_t)j, 3))
                break;
        DE_B(e, DE_POS) = (uint8_t)j;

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

/* This is engread.obj, and it is the one part of DictSearch that is not a
 * dictionary at all. An English word written in the text has no entry
 * anywhere -- a Japanese dictionary cannot hold English -- so it is spelled
 * out by rule instead: a table of substitutions turns the letters into romaji,
 * a second table turns the romaji into kana codes, and what falls out is a
 * reading the rest of the analyser can use like any other.
 *
 * A rule is five parallel arrays with one entry each: what to match, what to
 * put in its place, what to leave behind for the next pass to see, and two
 * that say where the accent goes. The position arrays give each entry's start,
 * so an entry's length is the next start less its own -- which is why every
 * loop here reads two of them.
 *
 * Three characters in a rule are not literal. `!' anchors the match to the end
 * of the word; `@' matches any consonant and remembers which; `*' marks, in
 * the replacement, where the accent may fall.
 */

/* The consonants `@' stands for, and the end of the word, which it also
   matches. */
static const char ENG_CONSONANTS[] = "bcdfgjklmnpstvz#";

/* What a rule may not exceed, and the sentinel in front of the word so that a
   rule matching at the start has something to look back at. */
#define ENG_MOST        0x1b
#define ENG_GUARD       '%'

/* Every letter uppercased, which is what a word that does not look like
   English gets instead of the rules: spelled out letter by letter. */
int16_t ds_EngRulesUppercase(void *d, const uint8_t *in, uint8_t *out)
{
    int16_t i = 0;
    int16_t o = 0;

    (void)d;
    while (in[i] != '#') {
        if (in[i] >= 'a' && in[i] <= 'z')
            out[o++] = (uint8_t)(in[i] - 0x20);
        else
            out[o++] = in[i];
        i++;
    }
    out[o++] = '#';
    out[o++] = '#';
    return 0;
}

/* Every letter lowercased, and a judgement on whether the word is English at
 * all.
 *
 * Four things say it is not: no vowel in a word longer than three letters, no
 * vowel at all in a short one, a capital in the middle of a word of four or
 * fewer, and a word of one letter. Any of them answers six, which is what
 * makes the caller spell it out instead. `y' counts as half a vowel -- enough
 * for a short word, not enough for a long one. */
int16_t ds_EngRulesNormalize(void *d, const uint8_t *in, uint8_t *out)
{
    int16_t i = 0;
    int16_t o = 0;
    int16_t vowel = 0;
    int16_t midCap = 0;
    int16_t rc = 0;

    (void)d;
    while (in[i] != '#') {
        uint8_t c;

        if (in[i] >= 'A' && in[i] <= 'Z') {
            if (o != 0)
                midCap = 1;
            out[o++] = (uint8_t)(in[i] + 0x20);
            i++;
        } else {
            out[o++] = in[i];
            i++;
        }
        c = out[o - 1];
        if (c == 'a' || c == 'e' || c == 'i' || c == 'o' || c == 'u')
            vowel = 2;
        if (c == 'y' && vowel == 0)
            vowel = 1;
    }

    if (o > 3 && vowel != 2)
        rc = 6;
    if (o <= 3 && vowel == 0)
        rc = 6;
    if (o <= 4 && midCap == 1)
        rc = 6;
    if (o == 1)
        rc = 6;

    out[o++] = '#';
    out[o++] = '#';
    return rc;
}

/* Run one table of substitutions over a word.
 *
 * The word is walked from the left, and at each position every rule is tried
 * in turn until one matches. What the rule says to put in its place is
 * appended to the output, what it says to leave behind is written back over
 * the input so the next position sees it, and the walk moves on by however
 * much the match consumed less what was left behind.
 *
 * The accent is carried along beside it. A rule may name a weight and a way of
 * choosing: minus one takes the last place a vowel was seen, nought takes the
 * place this rule's own star marked, and one carries the weight forward to the
 * next rule instead of settling anything. The heaviest rule wins, and a tie is
 * broken in favour of the later one only above a weight of eight.
 *
 * Answers nought, twenty for a word longer than the buffer, or sixteen where
 * no rule matched at all. */
int16_t ds_EngRulesApplyRule(void *d, const uint8_t *in, uint8_t *out,
                             DictManRules *r, int16_t *accent)
{
    const int16_t *fromPos = (const int16_t *)r->fromPos;
    const int16_t *toPos = (const int16_t *)r->toPos;
    const int16_t *remainPos = (const int16_t *)r->remainPos;
    const int16_t *accentValue = (const int16_t *)r->accentValue;
    const int16_t *accentPos = (const int16_t *)r->accentPos;
    uint8_t  buf[128];
    uint8_t  tail[80];
    uint8_t  capture = 0;
    int16_t  i = 0;
    int16_t  o = 0;
    int16_t  tailLen = 0;
    int16_t  len;
    int16_t  best = 0;
    int16_t  carry = 0;
    int16_t  where = -1;
    int16_t  lastVowel = -1;
    int16_t  matched = 0;
    int16_t  j;

    (void)d;
    buf[0] = ENG_GUARD;
    while (in[i] != '#') {
        buf[i + 1] = in[i];
        i++;
        if (i == ENG_MOST)
            return 0x14;
    }
    len = (int16_t)(i + 1);
    buf[i + 1] = '#';
    buf[i + 2] = '#';

    i = 0;
    while (buf[i] != '#') {
        int16_t rule;

        matched = 0;
        for (rule = 0; rule < (int16_t)r->count - 1 && !matched; rule++) {
            int16_t flen = (int16_t)(fromPos[rule + 1] - fromPos[rule]);
            int16_t saved = i;
            int16_t tlen;
            int16_t star = 0;
            int16_t starAt = -1;

            matched = 1;

            /* An anchored rule matches against the end of the word rather
               than against where the walk has got to. */
            if (r->from[fromPos[rule]] == '!' && len > flen)
                i = (int16_t)(len - flen + 1);

            for (j = 0; j < flen; j++) {
                uint8_t c = r->from[fromPos[rule] + j];

                if (c == '@') {
                    uint8_t k = buf[i + j];

                    if (strchr(ENG_CONSONANTS, (int)k) != NULL && k != 0)
                        capture = k;
                    else
                        matched = 0;
                } else if (c != buf[i + j] && c != '!') {
                    matched = 0;
                }
            }
            i = saved;
            if (matched != 1)
                continue;

            if (r->from[fromPos[rule]] == '!') {
                /* The word ends here: cut it short and keep the replacement
                   to be laid down last of all, after everything in front. */
                len = (int16_t)(len - (flen - 2));
                buf[len] = '#';
                buf[len + 1] = '#';
                tlen = (int16_t)(toPos[rule + 1] - toPos[rule]);
                for (j = 1; j < tlen; j++)
                    tail[tailLen++] = r->to[toPos[rule + 1] - j];
                goto leave;
            }

            if (i - 1 <= *accent && *accent < i + flen - 1)
                where = o;
            i = (int16_t)(i + flen);

            tlen = (int16_t)(toPos[rule + 1] - toPos[rule]);
            for (j = 0; j < tlen; j++) {
                uint8_t c = r->to[toPos[rule] + j];

                if (c == '*') {
                    starAt = (int16_t)(o - 1);
                    star = 1;
                } else {
                    out[o++] = c;
                }
            }

            if (accentValue[rule] != 0) {
                /* No star of its own: the last vowel it wrote will do. */
                if (starAt == -1)
                    for (j = 0; j < tlen; j++) {
                        uint8_t c = out[o - j - 1];

                        if (c == 'a' || c == 'i' || c == 'u' || c == 'e'
                            || c == 'o') {
                            starAt = (int16_t)(o - j - 1);
                            star = 1;
                        }
                    }

                if (star == 1 || r->accentPos != NULL) {
                    int16_t w = accentValue[rule];

                    if (carry > w)
                        w = carry;
                    if (w > best || (w == best && w > 8)) {
                        best = w;
                        switch (accentPos[rule]) {
                        case -1: where = lastVowel; carry = 0; break;
                        case 0:  where = starAt;    carry = 0; break;
                        case 1:  carry = accentValue[rule]; break;
                        default: break;
                        }
                    }
                }
            }
            if (starAt != -1)
                lastVowel = starAt;

        leave:
            /* And what the rule leaves behind, written back over the input so
               that the next position sees it. */
            {
                int16_t rlen = (int16_t)(remainPos[rule + 1]
                                         - remainPos[rule]);

                i = (int16_t)(i - rlen);
                for (j = 0; j < rlen; j++) {
                    uint8_t c = r->remain[remainPos[rule] + j];

                    buf[i + j] = c == '@' ? capture : c;
                }
            }
        }
        if (matched == 0)
            return 0x10;
    }

    for (j = 0; j < tailLen; j++)
        out[o++] = tail[tailLen - j - 1];
    out[o++] = '#';
    out[o++] = '#';
    *accent = where;
    return 0;
}

/* An English word as the engine's own kana codes.
 *
 * Three passes: lowercase it and decide whether it is English at all, then the
 * letters into romaji, then the romaji into kana. What the last pass leaves is
 * three characters per kana -- a row, a column and an accent -- and this turns
 * each triple into the one byte a reading is made of.
 *
 * The `$' in an accent position means the same as the one before it, which is
 * substituted in place before the switch reads it; the switch has a case for
 * `$' all the same, and it can only be reached where the previous one was a
 * `$' as well. IBM's, and left as it is. */
int16_t ds_EngRulesConvert(void *d, const uint8_t *in, uint8_t *out,
                           DictManRules *eng, DictManRules *kana,
                           int16_t *outLen, int16_t *count)
{
    uint8_t lower[128];
    uint8_t roman[256];
    uint8_t kanaBuf[256];
    uint8_t prev = 0;
    int16_t rc;
    int16_t k;

    *count = -1;

    rc = ds_EngRulesNormalize(d, in, lower);
    if (rc == 6)
        rc = ds_EngRulesUppercase(d, in, lower);
    if (rc > 0)
        return rc;

    rc = ds_EngRulesApplyRule(d, lower, roman, eng, count);
    if (rc > 0)
        return rc;
    rc = ds_EngRulesApplyRule(d, roman, kanaBuf, kana, count);
    if (rc > 0)
        return rc;

    *outLen = 0;
    for (k = 0; kanaBuf[k] != '#'; k = (int16_t)(k + 3)) {
        uint8_t v;
        int32_t column;

        switch (kanaBuf[k]) {
        case '0': v = 0x00; break;
        case '1': v = 0x50; break;
        case '2': v = 0xa0; break;
        case '3': v = 0xf0; break;
        default:  return 0x10;
        }

        column = kanaBuf[k + 1] - '0';
        if ((uint32_t)column > 9)
            return 0x10;
        v = (uint8_t)(v + column * 8);

        if (kanaBuf[k + 2] == '$')
            kanaBuf[k + 2] = prev;
        switch (kanaBuf[k + 2]) {
        case '0': break;
        case '1': v = (uint8_t)(v + 1); break;
        case '2': v = (uint8_t)(v + 2); break;
        case '3': v = (uint8_t)(v + 3); break;
        case '4': v = (uint8_t)(v + 4); break;
        case '5': v = (uint8_t)(v + 5); break;
        case '6': v = (uint8_t)(v + 6); break;
        case '7': v = (uint8_t)(v + 7); break;
        case '$': v = (uint8_t)(v + prev); break;
        default:  return 0x10;
        }
        prev = kanaBuf[k + 2];

        out[*outLen] = v;
        (*outLen)++;
    }

    *count = (int16_t)(*count / 3 + 1);
    return 0;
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

/* What a counter record holds, which SetJCC fills in from the number
   dictionary and HandleError reads straight back out. */
#define JC_ACCENT       0        /* int16 */
#define JC_KANALEN      2        /* uint8 */
#define JC_CHARS        3        /* uint8 */
#define JC_KANA         6

/* And what one of that dictionary's own records holds. */
#define JM_KEY          0        /* two bytes, the first character */
#define JM_CHARS        2        /* uint8 */
#define JM_KANALEN      3        /* uint8 */
#define JM_TEXT         4        /* the characters, then the reading */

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
     * candidates still use the two legacy substitution stages. */
    outLen = (int16_t)jp_latin_morae(word, len, kana, &count);
    rc = 0;
    if (!outLen)
        rc = ds_EngRulesConvert(d, word, kana, &dm_EngToRomanRule,
                                &dm_RomanToKanaRule, &outLen, &count);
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

/* Whether the characters at `at' are the ones this number-counter record
   spells. */
int16_t ds_CompareJMD(void *d, uint8_t *p, int16_t at, int16_t n)
{
    uint8_t *in = DS_INPUT(d);
    int16_t  i;

    for (i = 0; i < n; i++, p += 2)
        if (ju_MakeUshort(IC_CHAR(in, at + i)) != ju_MakeUshort((char *)p))
            return 0;
    return 1;
}

/* Keep one counter's reading in the record array, where HandleError will read
   it back. */
void ds_SetJCC(void *d, const uint8_t *m, int16_t slot)
{
    uint8_t       *r = DS_REC_AT(d, slot);
    const uint8_t *kana = m + JM_TEXT + m[JM_CHARS] * 2;
    int16_t        i;

    *(int16_t *)(r + JC_ACCENT) = *(const int16_t *)(m + JM_KEY);
    r[JC_KANALEN] = m[JM_KANALEN];
    r[JC_CHARS] = m[JM_CHARS];
    for (i = 0; i < m[JM_KANALEN]; i++)
        r[JC_KANA + i] = kana[i];
}

/* Every number counter that starts at `at'.
 *
 * The counters are a flat run of self-delimiting records in order of their
 * first character, so the walk stops at the first one past it. The guard of
 * 600 is IBM's own and is what keeps a corrupt record from running away. */
int16_t ds_JoSuusiSearch(void *d, int16_t at)
{
    uint8_t       *in = DS_INPUT(d);
    const uint8_t *p = dm_GetNumJMDPtr();
    int16_t        count = 0;
    int16_t        guard = 1;
    uint16_t       key = ju_MakeUshort(IC_CHAR(in, at));

    for (;;) {
        uint8_t *q = (uint8_t *)p + JM_TEXT;
        uint16_t here = ju_MakeUshort((char *)q);

        if (here == key) {
            if (ds_CompareJMD(d, q, at, (int16_t)p[JM_CHARS]) == 1) {
                ds_SetJCC(d, p, count);
                count++;
            }
        } else if (key <= here) {
            break;
        }
        guard++;
        if (guard > 0x258)
            break;
        p = p + JM_TEXT + p[JM_CHARS] * 2 + p[JM_KANALEN];
    }
    return count;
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

/* A run of digits is not a word any dictionary holds, so it is read by rule
 * instead: this is that rule, and it is the last part of DictSearch that
 * `Do` needs.
 *
 * A Japanese number is spoken by its places rather than by its digits -- the
 * places are ten, hundred, thousand and then the four-digit steps man, oku and
 * chou -- so what the reader must work out is not which digits are there but
 * which place words go with them, and whether what is written is a number at
 * all. Four tables in the counter data say which characters are which: the
 * kanji digits, the full-width digits, the small places and the large ones.
 *
 * The codes these leave behind are not kana. They are the numbers the reading
 * rules further down take: nought to nine for the digits, ten to twelve and
 * nineteen upwards for the places, and 0x1a for the mark that says a place
 * word was left out and must be spoken anyway. */

/* Where each of the four tables sits in the counter data, and how many
 * two-byte entries it has. Read off the four callers rather than guessed. */
#define NUM_KANJI_AT    0x00     /* the kanji digits, zero to nine */
#define NUM_KANJI_N     10
#define NUM_FULL_AT     0x14     /* the full-width digits */
#define NUM_FULL_N      10
#define NUM_KETA_AT     0x28     /* ten, hundred, thousand and the rest */
#define NUM_KETA_N      9
#define NUM_SYMB_AT     0x3c     /* the counters that may follow a number */
#define NUM_SYMB_N      9

/* What the codes mean where they are not a digit. */
#define NUM_MISSING     0x1a     /* a place word that was not written */
#define NUM_SYMB_BASE   0x13     /* what a counter's index is offset by */
#define NUM_COMMA       0x18     /* the two marks a thousands separator
                                    makes */
#define NUM_COMMA2      0x1b

/* Which two-byte character of a table this is, or minus one. */
int16_t ds_IsMember(void *d, uint8_t *p, const uint8_t *table, int16_t n)
{
    int16_t i;

    (void)d;
    for (i = 0; i < n; i++)
        if (ju_DbCmp((const char *)p, (const char *)(table + i * 2)))
            return i;
    return -1;
}

int16_t ds_IsZKNum(void *d, uint8_t *p)
{
    return ds_IsMember(d, p, dm_GetNumberDataPtr() + NUM_KANJI_AT,
                       NUM_KANJI_N);
}

int16_t ds_IsZSNum(void *d, uint8_t *p)
{
    return ds_IsMember(d, p, dm_GetNumberDataPtr() + NUM_FULL_AT, NUM_FULL_N);
}

int16_t ds_IsZKeta(void *d, uint8_t *p)
{
    return ds_IsMember(d, p, dm_GetNumberDataPtr() + NUM_KETA_AT, NUM_KETA_N);
}

int16_t ds_IsZSymb(void *d, uint8_t *p)
{
    return ds_IsMember(d, p, dm_GetNumberDataPtr() + NUM_SYMB_AT, NUM_SYMB_N);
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

    if (slot >= DS_ENTRY_N)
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

    while (take && n < most) {
        if (at + chars > IC_COUNT_AT(in))
            break;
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
                if (!window_length && dm_paUserDict != NULL &&
                    (kind==KIND_LATIN||kind==KIND_ENGWORD))
                    n = (int16_t)(n + ds_LookupUserDict(d, dm_paUserDict,
                                                        IC_CHAR(in, at),
                                                        (int16_t)(slot + n),
                                                        dm_paUserDictIdx,
                                                        at,
                                                        IC_COUNT_AT(in)));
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

/* ---- the function words read backwards -------------------------------- */

/* The four methods here are the other half of the function-word search, and
 * they are the last of DictSearch.
 *
 * A Japanese phrase ends in a run of function words -- particles, endings,
 * auxiliaries -- and which of them may follow which is not free: the
 * dictionary carries a vector per word saying what kind of thing can come
 * next, and a run is only a run where every step agrees with the one before.
 * ds_SearchFuncWordDict walks that forwards from a place a word was found.
 * These walk it from a character nothing was found at, which is what happens
 * when the analyser has to guess where a phrase ends.
 *
 * The two Parsing methods are the same shape: seed the vector, search once,
 * and then keep searching from the end of everything found in the last round
 * until a round finds nothing. What each found is remembered in FZ_MARK as
 * the index of the entry it grew out of, so the chain can be walked back.
 * FzkParsing goes forward through the ordinary dictionary and
 * FzkParsingReverse backwards through the one with the phrase vectors in it.
 *
 * Nothing in the objects read so far calls either Parsing method; they are
 * entry points for a class above that is not written yet.
 */

#define FZ_UW(f, off)      (*(uint16_t *)((uint8_t *)(f) + (off)))

/* The five characters that stop a function word beginning a phrase: the small
 * tsu, the three small y kana and n. Read out of the object rather than
 * decoded from the names MSVC filed them under. */
static const char SMALL_TSU[] = "\x82\xc1";
static const char SMALL_YA[]  = "\x82\xe1";
static const char SMALL_YU[]  = "\x82\xe3";
static const char SMALL_YO[]  = "\x82\xe5";
static const char KANA_N[]    = "\x82\xf1";
static const char HIRAGANA_A[] = "\x82\xa0";

/* One dictionary node against the vector of what may follow, and a candidate
 * function word written for every bit that agrees.
 *
 * The flag it leaves says whether the word may begin a phrase of its own: the
 * dictionary's own bit says it may, and then the character after it is looked
 * at, because none of the five that join the sound before them can start
 * one. */
int16_t ds_HitFuncWordReverse(void *d, const uint8_t *head, int16_t slot,
                              uint16_t at, int16_t count, uint8_t chars,
                              uint8_t hiragana, uint8_t *vec,
                              const uint8_t *base)
{
    uint8_t       *in = DS_INPUT(d);
    const uint8_t *p;
    uint16_t       next;
    int16_t        found = 0;
    int16_t        i, k;

    if (at + 1 < IC_COUNT_AT(in))
        next = ju_MakeUshort(IC_CHAR(in, (int16_t)(at + 1)));
    else
        next = 0;

    p = head + 5;
    for (i = 0; i < count; i++) {
        for (k = 0; k < 14; k++) {
            uint8_t  key = p[1];
            int16_t  row = (int16_t)((key - 1) / 8);
            int16_t  mask;
            uint8_t *f;

            if (row != k)
                continue;
            mask = (int16_t)(0x80 >> ((key - 1) % 8));
            if ((mask & vec[k]) == 0)
                continue;

            f = DS_FZK_AT(d, slot);
            FZ_B(f, FZ_CHARS) = chars;
            FZ_B(f, FZ_HIRAGANA) = hiragana;
            FZ_W(f, FZ_KEY) = p[1];
            FZ_W(f, FZ_WORD) = (int16_t)(p - base);
            FZ_W(f, FZ_AT) = (int16_t)at;
            FZ_W(f, FZ_OFFSET) =
                IC_OFFSET_AT(in, (int16_t)(at - chars + 1));
            if ((p[3] & 0x80)
                && next != ju_MakeUshort(SMALL_TSU)
                && next != ju_MakeUshort(SMALL_YA)
                && next != ju_MakeUshort(SMALL_YU)
                && next != ju_MakeUshort(SMALL_YO)
                && next != ju_MakeUshort(KANA_N))
                FZ_B(f, FZ_FLAGS) = 1;
            else
                FZ_B(f, FZ_FLAGS) = 0;
            found++;
            slot++;
            break;
        }
        p = p + p[0];
    }
    return found;
}

/* Every function word that can begin at a character, following the chain of
 * nodes the dictionary hangs off that character's first byte.
 *
 * The dictionary is indexed by the hiragana itself: a character below the
 * first hiragana has no chain at all, and everything from the last one upward
 * shares one. Each node holds the character it is for, how many words hang off
 * it, and two lengths -- one to the next node for this character and one to
 * the next character's -- so the walk is a comparison and a step. */
int16_t ds_FzkSearchUnknown(void *d, uint8_t *vec, uint16_t at, int16_t slot,
                            const uint8_t *dict, int16_t unused)
{
    uint8_t       *in = DS_INPUT(d);
    const uint8_t *p;
    uint16_t       key;
    uint16_t       off;
    int16_t        found = 0;
    uint8_t        chars = 1;
    uint8_t        hiragana = 0;
    uint8_t        done = 0;

    (void)unused;
    if (slot >= DS_FZK_N)
        return 0;

    key = ju_MakeUshort(IC_CHAR(in, (int16_t)at));
    if (IC_KIND_AT(in, (int16_t)at) == KIND_HIRAGANA)
        hiragana++;

    if (key < ju_MakeUshort(HIRAGANA_A))
        return found;

    if (key < 0x82ff)
        off = ju_MakeUshort((const char *)(dict
                            + (uint16_t)(key - ju_MakeUshort(HIRAGANA_A) + 1)
                              * 2));
    else
        off = ju_MakeUshort((const char *)(dict + 0xa6));

    if (off == 0xffff || off == 0)
        return found;

    p = dict + 0xa8 + off;
    while (!done) {
        uint16_t here = (uint16_t)((p[0] << 8) + p[1]);

        if (key == here) {
            int16_t n = (int16_t)(p[3] >> 4);

            if (n != 0) {
                int16_t got = ds_HitFuncWordReverse(d, p, slot, at, n, chars,
                                                    hiragana, vec, dict);

                slot = (int16_t)(slot + got);
                found = (int16_t)(found + got);
            }
            if (p[2] == 0)
                done = 1;
            else
                p = p + 2 + p[2];
            at++;
            if (at < (uint16_t)IC_COUNT_AT(in)) {
                key = ju_MakeUshort(IC_CHAR(in, (int16_t)at));
                if (IC_KIND_AT(in, (int16_t)at) == KIND_HIRAGANA)
                    hiragana++;
                chars++;
            } else {
                key = 0;
            }
        } else if (key > here) {
            uint16_t step = (uint16_t)(((p[3] & 0xf) << 8) + p[4]);

            if (step == 0)
                done = 1;
            else
                p = p + 3 + step;
        } else {
            done = 1;
        }
    }
    return found;
}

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

    key = dm_GetFuncDict()[0xb1];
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
    DS_P(d, DS_INPUTCHAR) = *(void **)((uint8_t *)analysis + TA_INPUTCHAR_AT);
    return d;
}

void *dsr_destroy(void *d, int32_t freeIt)
{
    if (freeIt & 1)
        cpp_delete(d);
    return d;
}
