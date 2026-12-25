/* Accessors for retained Japanese grammar and phrase data.
 * The former Japanese lexical banks and their indexes are no longer used. */

#include "jprom.h"

#include "reloq_japanese_function_index.h"

struct jfw_entry {
    uint16_t spelling, reading;
    uint8_t length, variants;
};
#include "reloq_japanese_functions.inc"
_Static_assert(sizeof jfw_features / sizeof *jfw_features == JP_FUNCTION_END - JP_FUNCTION_FIRST,
               "Japanese function categories must cover their assigned class range");

/* The phrase planner stores a signed 16-bit offset into this pool.
 * Both search directions now share the same origin. */
const uint8_t *dm_GetFuncDict(void) { return jfw_readings; }
const uint8_t *dm_GetFuncDictEx(void) { return jfw_readings; }

struct jfw_cursor jfw_begin(int reverse)
{
    size_t count = reverse ? sizeof jfw_reverse / sizeof *jfw_reverse :
                             sizeof jfw_forward / sizeof *jfw_forward;
    return (struct jfw_cursor){0, (uint16_t)count, 0, reverse};
}

/* The strings in [first, limit) share the prefix consumed so far. The
 * next character is therefore ordered, even for the suffix search. */
static unsigned bound(const struct jfw_cursor *c, const struct jfw_entry *index,
                      unsigned first, unsigned target)
{
    unsigned limit = c->limit;
    while (first < limit) {
        unsigned mid = first + (limit - first) / 2;
        const struct jfw_entry *e = &index[mid];
        unsigned at = c->reverse ? e->length - 1 - c->depth : c->depth;
        if (jfw_letters[e->spelling + at] < target)
            first = mid + 1;
        else
            limit = mid;
    }
    return first;
}

unsigned jfw_consume(struct jfw_cursor *c, uint16_t key, uint16_t *offset)
{
    const struct jfw_entry *index = c->reverse ? jfw_reverse : jfw_forward;
    c->first = (uint16_t)bound(c, index, c->first, key);
    c->limit = (uint16_t)bound(c, index, c->first, (unsigned)key + 1);
    ++c->depth;
    /* An exact spelling sorts before its extensions. Consume that entry
     * only once, leaving the longer matches for the next character. */
    if (c->first == c->limit || index[c->first].length != c->depth)
        return 0;
    const struct jfw_entry *match = &index[c->first++];
    *offset = match->reading;
    return match->variants;
}

/* ---- what the path search scores with ------------------------------ */

const uint8_t *dm_GetAccentAt(uint16_t i)
{
    return jajp_s_aAccentTable + (uint32_t)i * 3;
}

uint8_t dm_GetKakariAt(uint16_t i)
{
    return jajp_s_aKakariTable[i];
}

uint8_t dm_GetPhrVectorAt(uint16_t i)
{
    return jajp_s_aPhrVectorTable[i];
}

uint8_t dm_GetPenaltyAt(uint16_t i)
{
    return jajp_s_aPenaltyTable[i];
}

/* A standalone function word has already passed the dictionary's
 * eligibility filter. An unrecognized pair falls back to a plain noun. */
uint8_t jfw_standalone_class(uint8_t category, uint8_t attachment)
{
    unsigned family = jfw_family[attachment & 63];
    if (!family || category >= sizeof jfw_position[0]) return 0;
    return jfw_position[family - 1][category];
}

const uint8_t *dm_GetTGAt(uint8_t row)
{
    static const uint8_t empty[4] = {0};
    /* Keep lexical rows in three ranges. The gaps are unassigned
     * classes or function words whose features come from the grammar. */
    if (row < 86) return jajp_s_aLexicalClasses + 4 * row;
    if (row >= 117 && row < 127) return jajp_s_aLexicalClasses + 4 * (86 + row - 117);
    if (row >= JP_FUNCTION_FIRST && row < JP_FUNCTION_END)
        return jfw_features[row - JP_FUNCTION_FIRST];
    if (row >= JP_FUNCTION_END && row < JP_CLASS_COUNT)
        return jajp_s_aLexicalClasses + 4 * (96 + row - JP_FUNCTION_END);
    return empty;
}

uint8_t dm_GetTGAt2(uint8_t row, uint8_t col)
{
    return dm_GetTGAt(row)[col];
}
