/* Japanese character names at the final, romanized input stage.
 * Kana normally carry a complete reading. A standalone nasal or stop
 * cannot form an audible syllable there. Use the same letter names as
 * Japanese spelling, without expanding sounds inside normal words. */
#include "delta.h"
#include "delta_rules_c.h"
#include "reloq61_scalar_state.h"

static int input_glyph(delta_state *d, int32_t point, int32_t *next)
{
    if (!point) return 0;
    int32_t at = EVV_REF(vmover(d, EVV_AT(int32_t *, point), 1));
    int32_t node = at ? vgetsc(d, 0, 0, at, 1) : 0;
    if (!node || (*EVV_AT(const int32_t *, node) & 2)) return 0;
    if (next) *next = *EVV_AT(const int32_t *, node + 4) & ~3;
    const delta_fielddesc *alphabet = &vstmtbl[1].fields[0];
    const char *const *glyph = alphabet->values;
    unsigned key = *(const uint8_t *)delta_record_field(&vstmtbl[1], 0,
                                                       TFLDS(EVV_AT(void *, node)));
    if (key >= alphabet->nvalues || !glyph[key] || !glyph[key][0] || glyph[key][1]) return 0;
    return (unsigned char)glyph[key][0];
}

/* The scanner works on romanized names. Accent is marked after the vowel.
 * A leading space keeps two successive names in separate word groups.
 * Long E and I are vowel sounds unless read in an alphanumeric run. */
static const char *spelling(delta_state *d, int c, int32_t next)
{
    switch (c) {
    case 'N': return " e'nu";
    case 'Q': return " kyU'";
    case '1': return " itSi";
    case '.': return " dotto";
    case '/': return " sura'SSu";
    case 39:  return " apo'sutorofi";
    case 'E': case 'I':
        if (input_glyph(d, next, NULL) == '1')
            return c == 'E' ? " I'" : " a'i";
        break;
    }
    return NULL;
}

static int32_t read_character(delta_state *d, const delta_token *left, const delta_token *right)
{
    if (!left || !right || !left->value || !right->value || left->value == right->value)
        return 94;
    int32_t next = 0;
    int c = input_glyph(d, left->value, &next);
    if (!c || !next || vmover(d, EVV_AT(int32_t *, next), 1) !=
                       vmover(d, EVV_AT(int32_t *, right->value), 1)) return 94;
    const char *name = spelling(d, c, next);
    if (!name) return 94;
    const delta_fielddesc *alphabet = &vstmtbl[1].fields[0];
    const char *const *glyph = alphabet->values;
    uint8_t codes[16];
    size_t count = strlen(name);
    if (count > sizeof codes) return 94;
    for (size_t i = 0; i < count; ++i) {
        unsigned j = 1;
        while (j < alphabet->nvalues && (!glyph[j] || glyph[j][0] != name[i] || glyph[j][1])) ++j;
        if (j >= alphabet->nvalues || j > UINT8_MAX) return 94;
        codes[i] = (uint8_t)j;
    }
    lpta_rpta_loadp(d, left, right);
    return insert_2pt_s(d, 1, (uint8_t)count, codes, 0) ? 94 : 0;
}

int32_t reloq_jajp61_jap_char_name(void *state, int32_t owner, int32_t begin, int32_t end)
{
    (void)owner;
    if (!reloq_scalar_begin(state)) return 94;
    int32_t status = read_character(state, EVV_AT(const delta_token *, begin),
                                  EVV_AT(const delta_token *, end));
    return reloq_scalar_finish(state, status);
}
