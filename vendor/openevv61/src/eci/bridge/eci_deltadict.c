/* Looking a span of the spine up in the language's own tables.
 *
 * Two questions get asked of a language: is this run of characters one of my
 * sets, and what does my dictionary say about it. Both are answered the same
 * way -- pull the characters out of the spine into a flat buffer, then search
 * a sorted block for them.
 *
 * The block is one run of nul-terminated strings laid end to end, in order.
 * A set is searched by halving the block itself and then backing up to the
 * start of whichever entry the middle landed inside, which is why the search
 * has to remember where it last looked: without that it would sit on the same
 * entry for ever. A dictionary has an index of offsets in front of it, so
 * halving the index needs no backing up, and what comes back is a pointer
 * just past the key, which is where the value starts.
 *
 * Keys compare as unsigned, nul-terminated byte strings.
 */

#include <stdint.h>
#include <string.h>
#include "delta.h"
#include "reloq_packed_set.h"
#include "reloq_indexed_dict.h"
#include "reloq61_spelling.h"
#include "reloq61_calendar.h"
#include "reloq61_cjk_words.h"
#include "reloq61_english_phrase.h"
#include "reloq61_numerals.h"
#include "reloq61_word_actions.h"

/* What a set or an action entry keeps. The record is the language's own data
   and is the shape the language wrote it, so the store it names is four bytes
   whatever the host is. */
#define E_STORE(e)   EVV_AT(const uint8_t *, \
                            *(const evv_ref *)((const char *)(e) + 0x04))
#define E_STMT(e)    (*(const uint8_t *)((const char *)(e) + 0x08))
#define E_ACTN(e)    (*(const int32_t *)((const char *)(e) + 0x0c))
#define E_SETN(e)    (*(const int32_t *)((const char *)(e) + 0x10))
#define E_WIDTH(e)   (*(const uint8_t *)((const char *)(e) + 0x18))

/* How much of a run this carries, and how much it says it will. */
#define BUF_BYTES 0x108
#define BUF_ROOM  0xfe

/* Pull the run between two nodes out flat, one field's worth at a time.
   Stops at the end of the spine, at the far node, or when the buffer holds
   as much as it was said to. */
static int32_t extract(delta_state *d, int32_t l, int32_t r, uint8_t field,
                       uint8_t *out, int32_t room, int32_t width)
{
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    int32_t     f = v->fence_base + field;
    uint16_t field_offset;
    int32_t     most = room / width;
    int32_t     n = 0;

    /* Both ends have to be fenced on this field or there is no run. */
    if (!((EVV_AT(int32_t *, l))[f] & 1)
     || !((EVV_AT(int32_t *, r))[f] & 1))
        return 0;

    field_offset = vstmtbl[field].field_offset[0];

    while (l != EVV_AT(delta_stack *, d->stack)->spine_r && l != r && n < most) {
        int32_t at = (EVV_AT(int32_t *, l))[f] & ~3;

        if (at != 0 && (*EVV_AT(int32_t *, at) & 2)) {
            /* Nothing of its own here; step over it. */
            l = at;
        } else {
            const uint8_t *value = delta_record_at(field_offset, EVV_AT(uint8_t *, at) + 8);
            if (width == 1)
                *out++ = *value;
            else {
                memcpy(out, value, (size_t)width);
                out += width;
            }
            l = *EVV_AT(int32_t *, (at + 4)) & ~3;
        }
        n++;
    }

    *out = 0;
    return 1;
}

/* Is the run between the two registers one of this set's entries? Only a
   field that compares as the narrowest kind is searched this way. */
int setdlookup(delta_state *d, int32_t from, int32_t to, void *set,
               int32_t arg)
{
    uint8_t buf[BUF_BYTES];

    if (vstmtbl[E_STMT(set)].fields->kind != -1)
        return 0;

    if (!extract(d, from, to, (uint8_t)arg, buf, BUF_ROOM, E_WIDTH(set)))
        return 0;

    int32_t bytes = E_WIDTH(set) * E_SETN(set);
    return bytes > 0 && reloq_packed_set_contains(E_STORE(set), (size_t)bytes, buf);
}

/* Extract the whole run before applying the length bound. A prefix of
   a longer input must never satisfy a shorter word request. The
   alphabet belongs to the current grammar, including its CP1252 glyphs. */
static size_t word_bytes(delta_state *d, uint8_t key[BUF_BYTES], size_t capacity)
{
    const delta_fielddesc *alphabet = &vstmtbl[1].fields[0];
    const char *const *names = alphabet->values;
    if (!names || alphabet->kind != -1 ||
        !extract(d, d->lpta.node, d->rpta.node, 1, key, BUF_ROOM, 1)) return 0;
    size_t i = 0;
    for (; key[i]; ++i) {
        if (i + 1 >= capacity || key[i] >= alphabet->nvalues) return 0;
        const char *s = names[key[i]];
        if (!s || !s[0] || s[1]) return 0;
        key[i] = (uint8_t)s[0];
    }
    return i;
}

static int text_word(delta_state *d, wchar_t *word, size_t capacity)
{
    uint8_t key[BUF_BYTES];
    size_t length = word_bytes(d, key, capacity);
    if (!length) return 0;
    for (size_t i = 0; i < length; ++i)
        word[i] = (wchar_t)reloq_spelling_unicode(key[i]);
    word[length] = 0;
    return 1;
}

int reloq61_word_lookup(delta_state *d, int16_t slot, int32_t field)
{
    if (field != 1) return 0;
    int language = delta_lang_now()->id;
    if (cjk_word_request(language, slot)) {
        /* The longest Korean topic + emphasis combination has 24 symbols. */
        wchar_t key[25];
        return text_word(d, key, sizeof key / sizeof *key) &&
               cjk_word_matches(language, slot, key);
    }
    enum calendar_class calendar = calendar_request(language, slot);
    enum numeral_class number = numeral_request(language, slot);
    enum english_stress stress = english_stress_request(language, slot);
    wchar_t word[24];
    int phrase = english_phrase_request(language, slot);
    if ((calendar == CAL_NONE && number == NUM_NONE && stress == EN_STRESS_NONE && !phrase) ||
        !text_word(d, word, sizeof word / sizeof *word)) return 0;
    if (phrase) return english_phrase_matches(phrase, word);
    if (stress != EN_STRESS_NONE) return english_stress_matches(language, stress, word);
    return calendar != CAL_NONE ? calendar_word(calendar, word) : numeral_word(number, word);
}

int reloq61_native_action(delta_state *d, int16_t slot, uint8_t *split)
{
    int language = delta_lang_now()->id;
    *split = 0;
    if (language == RELOQ_ECI_KOREAN || language == RELOQ_ECI_ENGLISH ||
        language == RELOQ_ECI_ENGLISH_BRITAIN) {
        uint8_t key[BUF_BYTES];
        if (!word_bytes(d, key, 24)) return 0;
        return word_action(language, slot, (const char *)key, split);
    }
    wchar_t word[24];
    if (!text_word(d, word, sizeof word / sizeof *word)) return 0;
    return numeral_action(language, slot, word);
}

/* Spelling actions only select a pronunciation case. Use the same fenced
   field as the other searches. Keep the full extraction limit so skipped
   markers cannot turn a multi-character span into a one-character match. */
int reloq61_spelling_lookup(delta_state *d, int16_t slot)
{
    const struct reloq_spelling *s = reloq_spelling_for(delta_lang_now()->id, slot);
    if (!s) return -1;
    const delta_fielddesc *alphabet = &vstmtbl[1].fields[0];
    uint8_t key[BUF_BYTES];
    if (alphabet->kind != -1 ||
        !extract(d, d->lpta.node, d->rpta.node, 1, key, BUF_ROOM, 1) ||
        !key[0] || key[1] || key[0] >= alphabet->nvalues) return 0;
    const char *const *names = alphabet->values;
    return reloq_spelling_case(s, key[0], names[key[0]]);
}

/* And what does the dictionary say about it? Nought for not found. */
const uint8_t *actdlookup(delta_state *d, int32_t l, int32_t r,
                          const void *entry)
{
    uint8_t        buf[BUF_BYTES];

    if (vstmtbl[E_STMT(entry)].fields->kind != -1)
        return 0;

    if (!extract(d, l, r, E_STMT(entry), buf, BUF_ROOM, E_WIDTH(entry)))
        return 0;

    int32_t count = E_ACTN(entry);
    if (count <= 0)
        return 0;
    const uint8_t *index = E_STORE(entry);
    return reloq_indexed_dict_find(index, index + (size_t)count * 2,
                                   (size_t)count, buf);
}
