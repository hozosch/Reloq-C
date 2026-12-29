/* English character names. Produce ordinary spelling for the English
 * pronunciation planner, which still owns stress and dialect phonetics.
 * The two adapters pass their local text and number modes explicitly. */
#ifndef RELOQ61_ENGLISH_CHARACTERS_H
#define RELOQ61_ENGLISH_CHARACTERS_H

#include <string.h>
#include "delta.h"
#include "delta_rules_c.h"

enum { EN_TEXT, EN_LETTERS, EN_SYMBOLS, EN_RADIO };
enum { EN_INITIAL = 0, EN_NUMERIC = 3, EN_PUNCTUATION = 10, EN_DASH = 13 };
enum { EN_SHORT_YEAR = 3, EN_SIGNED = 6, EN_PHONE = 11, EN_FRACTION = 12, EN_ZIP = 13 };

struct english_character_context {
    int british, mode, number, previous, per;
    int32_t (*separate)(void *, int32_t, int32_t);
};

/* Both English modules expose the same 16-bit grammar fields. The
 * binding test compares these offsets to each adapter's declarations. */
static inline int16_t english_character_field(const void *state, size_t offset)
{
    int16_t value;
    memcpy(&value, (const uint8_t *)state + DG_BASE + offset, sizeof value);
    return value;
}

static inline struct english_character_context english_spelling_context(
    const void *state, int british, int32_t (*separate)(void *, int32_t, int32_t))
{
    return (struct english_character_context){
        .british = british, .separate = separate,
        .mode = english_character_field(state, 1594),
        .number = english_character_field(state, 1674),
        .previous = english_character_field(state, 1462),
        .per = english_character_field(state, 1658) != 0
    };
}

static inline int english_glyph(delta_state *d, int32_t *position, int back,
                                void **record)
{
    for (unsigned i = 0; *position && i < 1024; ++i) {
        int32_t node = vgetsc(d, back, 0, *position, 1);
        if (!node || node == *position) break;
        if (*EVV_AT(const int32_t *, node) & 2) {
            *position = node;
            continue;
        }
        void *fields = TFLDS(EVV_AT(void *, node));
        if (record) *record = fields;
        *position = EVV_AT(const int32_t *, node)[!back] & ~3;
        const delta_fielddesc *alphabet = &vstmtbl[1].fields[0];
        unsigned id = *(const uint8_t *)delta_record_field(&vstmtbl[1], 0, fields);
        if (id >= alphabet->nvalues) break;
        const char *name = ((const char *const *)alphabet->values)[id];
        if (!name || !*name || name[1]) break;
        return (unsigned char)*name;
    }
    return -1;
}

/* Reading commands such as speed or spelling mode can stand between
 * the previous word and A. They also precede the very first word of an
 * address, when its later parts have already updated the token class. */
static inline int english_article_boundary(delta_state *d, int32_t left)
{
    for (unsigned i = 0; i < 8; ++i) {
        void *prior = NULL;
        int last = english_glyph(d, &left, 1, &prior);
        if (last < 0 || last == ')') return 1;
        if (last < '0' || last > '9')
            return *(const uint8_t *)delta_record_field(&vstmtbl[1], 1, prior) == 2;
        unsigned digits = 1;
        while ((last = english_glyph(d, &left, 1, NULL)) >= '0' && last <= '9')
            if (++digits > 10) return 0;
        unsigned letters = 0;
        while (last >= 'a' && last <= 'z') {
            if (++letters > 5) return 0;
            last = english_glyph(d, &left, 1, NULL);
        }
        if (!letters || last != 96) return 0;
        last = english_glyph(d, &left, 1, NULL);
        if (last != ' ') return last < 0;
    }
    return 0;
}

static inline const char *english_letter_name(int letter, int british, int mode)
{
    /* The strings are orthographic cues, not display text. For example
     * "cea" keeps the name of C distinct from the verb "see". */
    static const char *const names[] = {
        "ay", "bea", "cea", "dee", "ee", "eff", "jee", "aitch", "igh",
        "jeigh", "keigh", "ell", "em", "en", "oe", "pea", "kew", "ar",
        "ess", "tea", "yue", "vee", "doubleyou", "eks", "wie", "zee"
    };
    static const char *const radio[] = {
        "alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf",
        "hotel", "india", "juliet", "kilo", "leema", "mike", "november",
        "oscar", "papa", "kaybeck", "romeo", "sierra", "tango", "uniform",
        "victor", "whiskey", "xray", "yankee", "zulu"
    };
    if (mode == EN_RADIO) return radio[letter-'a'];
    return british && letter == 'z' ? "zed" : names[letter-'a'];
}

/* CP1252 letters in the input projection. The accent follows the name
 * of the vowel. Supply it as part of the same single replacement. */
static inline const char *english_accented_letter(int c, const char **accent)
{
    static const char *const marks[] = {" grahv", " acute", " circumflex", " tilda", " umlaut"};
    if (c >= 0xc0 && c <= 0xde && c != 0xd7) c += 32;
    if (c >= 0xe0 && c <= 0xe4) { *accent = marks[c-0xe0]; return "ay"; }
    if (c >= 0xe8 && c <= 0xef) {
        unsigned n = c & 3;
        *accent = marks[n == 3 ? 4 : n];
        return c < 0xec ? "ee" : "eye";
    }
    if (c >= 0xf2 && c <= 0xf6) { *accent = marks[c-0xf2]; return "oh"; }
    if (c >= 0xf9 && c <= 0xfc) {
        *accent = marks[c == 0xfc ? 4 : c-0xf9];
        return "yue";
    }
    switch (c) {
    case 0x8a: case 0x9a: return "ess";
    case 0x8c: case 0x9c: return "oh ee";
    case 0xdf: return "ess tset";
    case 0xe5: return "ay";
    case 0xe6: return "ay ee";
    case 0xe7: return "see cedilla";
    case 0xf0: return "edh";
    case 0xf1: return "enye";
    case 0xf8: return "oh";
    case 0xfd: return "wie acute";
    case 0xfe: return "thorn";
    default: return NULL;
    }
}

static inline const char *english_symbol(int c, int mode, int next, unsigned form)
{
    switch (c) {
    case '!': case 0xa1: return c == '!' ? "exclamation point" : "inverted exclamation point";
    case '?': case 0xbf: return c == '?' ? "question mark" : "inverted question mark";
    case '"': return "quote";
    case '#': return next >= '0' && next <= '9' ? "number" : "pound";
    case '$': return "dollar";
    case '%': return "percent";
    case '&': return mode == EN_TEXT ? "and" : "ampersand";
    case '\'': return form == 4 ? "acute accent" : "apostrophe";
    case '(': return "left parenthesis";
    case ')': return "right parenthesis";
    case '*': return "asterisk";
    case '+': return "plus";
    case ',': return "comma";
    case '-': case 0x96: case 0x97: return "dash";
    case '.': case 0xb7: return "dot";
    case '/': return "slash";
    case ':': return "colon";
    case ';': return "semicolon";
    case '<': return "less than";
    case '=': return "equals";
    case '>': return "greater than";
    case '@': return mode == EN_TEXT ? "at" : "att sign";
    case '[': return "left bracket";
    case '\\': return "backslash";
    case ']': return "right bracket";
    case '^': return "caret";
    case '_': return "underscore";
    case 96: return "backquote";
    case '{': return "left brace";
    case '|': return "bar";
    case '}': return "right brace";
    case '~': return "tilda";
    case 0x80: return "euros";
    case 0x85: return "ellipsis";
    case 0x93: return "open quote";
    case 0x94: return "close quote";
    case 0x95: return "bullet";
    case 0x99: return "trademark";
    case 0xa2: return "cents";
    case 0xa3: return "pounds";
    case 0xa4: case 0xa6: return "symbol";
    case 0xa5: return "yen";
    case 0xa7: return next == c ? NULL : "section";
    case 0xa8: return "dieresis";
    case 0xa9: return "copyright";
    case 0xaa: return "superscript ay";
    case 0xab: return "left double angle bracket";
    case 0xac: return "optional hyphen";
    case 0xae: return "registered";
    case 0xaf: return "macron";
    case 0xb0: case 0xba: return "degrees";
    case 0xb1: return "plus or minus";
    case 0xb2: return "superscript two";
    case 0xb3: return "superscript three";
    case 0xb6: return next == c ? NULL : "paragraph";
    case 0xb8: return "cedilla";
    case 0xb9: return "superscript one";
    case 0xbb: return "right double angle bracket";
    case 0xbc: return "one fourth";
    case 0xbd: return "one half";
    case 0xbe: return "three fourths";
    case 0xd7: return "times";
    case 0xf7: return "divided by";
    default: return NULL;
    }
}

static inline const char *english_name(delta_state *d, int c, void *fields,
                                       int32_t left, int32_t right,
                                       const struct english_character_context *context,
                                       const char **accent)
{
    int mode = context->mode, number = context->number;
    if (mode == EN_LETTERS) {
        unsigned kind = *(const uint8_t *)delta_record_field(&vstmtbl[1], 3, fields);
        if (kind < 1 || kind > 3) return NULL;
    }
    if (c >= '0' && c <= '9') {
        static const char *const digits[] = {
            "zero", "wun", "two", "three", "four", "five", "six", "seven", "eight", "nine"
        };
        if (c == '0' && !context->british &&
            (number == EN_PHONE || number == EN_FRACTION ||
             number == EN_ZIP || number == EN_SHORT_YEAR)) return "o";
        return digits[c-'0'];
    }
    if (c >= 'A' && c <= 'Z') c += 'a'-'A';
    if (c >= 'a' && c <= 'z') {
        /* Leave the article and first-person pronoun to the word grammar.
         * The ordinary scanner folds the letter but keeps the case field. */
        if (mode == EN_TEXT && (c == 'a' || c == 'i')) {
            int upper = *(const uint8_t *)delta_record_field(&vstmtbl[1], 1, fields) == 2;
            int before = english_glyph(d, &left, 1, NULL);
            int after = english_glyph(d, &right, 0, NULL);
            if (c == 'a' && after == ' ') {
                int previous = context->previous;
                if (!upper || previous == EN_INITIAL || previous == EN_NUMERIC ||
                    previous == EN_PUNCTUATION || previous == EN_DASH ||
                    before == '(' || before == '"' || before == 39)
                    return NULL;
                if (before == ' ' && english_article_boundary(d, left)) return NULL;
            }
            if (c == 'i' && upper && !(before == after && (before == '"' || before == 39))) return NULL;
        }
        return english_letter_name(c, context->british, mode);
    }
    if (c == '/' && context->per) return "per";
    if (c == '-' && number == EN_SIGNED) return "minus";
    const char *name = english_accented_letter(c, accent);
    if (name) return name;
    int next = english_glyph(d, &right, 0, NULL);
    if ((c == 0xa7 || c == 0xb6) && next != c && english_glyph(d, &left, 1, NULL) == c)
        return c == 0xa7 ? "sections" : "paragraphs";
    if (c == '#' && next == ' ') next = english_glyph(d, &right, 0, NULL);
    unsigned form = *(const uint8_t *)delta_record_field(&vstmtbl[1], 4, fields);
    return english_symbol(c, mode, next, form);
}

static inline int english_character_replace(delta_state *d, const delta_token *left,
                                            const delta_token *right,
                                            const struct english_character_context *context,
                                            int *space)
{
    if (!left || !right || !left->value || !right->value) return 94;
    int32_t p = EVV_REF(vmover(d, EVV_AT(void *, left->value), 1));
    int32_t end = EVV_REF(vmover(d, EVV_AT(void *, right->value), 1));
    if (!p || !end || p == end) return 94;
    void *record = NULL;
    int c = english_glyph(d, &p, 0, &record);
    if (c < 0 || !p || EVV_REF(vmover(d, EVV_AT(void *, p), 1)) != end) return 94;
    const char *accent = NULL;
    const char *name = english_name(d, c, record, left->value, right->value,
                                    context, &accent);
    if (!name) return 94;
    /* Preserve a joined pound sign in a spelling run. The number
     * prefix still starts a word of its own. */
    *space = c != '#' || strcmp(name, "pound") != 0;

    const delta_fielddesc *alphabet = &vstmtbl[1].fields[0];
    const char *const *glyphs = alphabet->values;
    uint8_t codes[32];
    unsigned count = 0;
    for (unsigned part = 0; part < 2; ++part) {
        for (const char *s = part ? accent : name; s && *s; ++s) {
            unsigned id = 1;
            while (id < alphabet->nvalues &&
                   (!glyphs[id] || glyphs[id][0] != *s || glyphs[id][1])) ++id;
            if (id >= alphabet->nvalues || id > UINT8_MAX || count >= sizeof codes) return 94;
            codes[count++] = (uint8_t)id;
        }
    }
    lpta_rpta_loadp(d, left, right);
    return insert_2pt_s(d, 1, (uint8_t)count, codes, 0) ? 94 : 0;
}

/* The caller can be in the middle of a word scan. Isolate the character
 * edit and register both endpoints so inserting letters moves the caller's
 * marks without changing the enclosing scan or its word boundaries. */
static inline int english_character(delta_state *d, int32_t begin, int32_t end,
                                    const struct english_character_context *context)
{
    if (!d || !d->vars || !begin || !end || deltaErrorThrown(d)) return 94;
    struct character_edit {
        delta_rule_block scope;
        delta_loc left, right;
        int result;
    } *w = evv_frame_push(sizeof *w);
    if (!w) return 94;
    memset(w, 0, sizeof *w);
    w->result = 94;
    volatile int entered = 0;
    if (EVV_LAND_SAVE((intptr_t)w->scope.landing)) goto done;
    if (ventproc(d, &w->scope.rec, w->scope.fence[0], w->scope.fence[1],
                 w->scope.fence[2], w->scope.landing)) goto done;
    entered = 1;
    if (get_parm(d, &w->left, EVV_AT(delta_loc *, begin), DK_SYNC) ||
        get_parm(d, &w->right, EVV_AT(delta_loc *, end), DK_SYNC)) goto done;
    fence(d, 0, NULL);
    EVV_AT(delta_vars *, d->vars)->testing = 0;
    const delta_token left = {0, w->left.value}, right = {0, w->right.value};
    int space = 0;
    w->result = english_character_replace(d, &left, &right, context, &space);
    if (!w->result && space) context->separate(d, 0, EVV_REF(&w->left));
done:
    if (entered && vretproc(d, w->result ? 94 : 1)) w->result = 94;
    int result = w->result;
    evv_land_forget((uintptr_t)w, (uintptr_t)w + sizeof *w);
    evv_frame_pop(w);
    return result;
}
#endif
