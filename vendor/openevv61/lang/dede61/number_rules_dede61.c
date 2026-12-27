/* Number policies shared by native token normalization and sentence input. */
#include "delta.h"
#include "delta_rules_dede61.h"
#include "reloq61_rule_calls_dede61.h"
#include <string.h>

static const unsigned char alphabet[]={
#include "reloq61_german_alphabet.inc"
};

static int input_next(delta_state *d,int32_t *at)
{
    if(!*at)return -1;
    int32_t node=vgetsc(d,0,0,*at,1);
    for(unsigned steps=0;node&&(*EVV_AT(int32_t *,node)&2)&&steps<16;++steps)
        node=vgetsc(d,0,0,node,1);
    if(!node)return -1;
    unsigned name=*(const unsigned char *)delta_record_field(&vstmtbl[1],0,TFLDS(EVV_AT(void *,node)));
    *at=EVV_AT(const int32_t *,node)[1]&~3;
    return name<sizeof alphabet?alphabet[name]:-1;
}
static int letter(int c)
{return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>=0xc0&&c<=0xff&&c!=0xd7&&c!=0xf7);}

/* Ordinary comma fractions name each digit. Euro/cent quantities keep their
 * amount reading. Inspect the existing input projection without replacing,
 * inserting or rescanning a text string, and without changing its cursor. */
static int individual_digits(delta_state *d,int32_t after)
{
    int c=-1;
    for(unsigned spaces=0;spaces<32;++spaces) {
        c=input_next(d,&after);
        if(c!=0&&c!=' '&&c!='\t'&&c!=0xa0)break;
    }
    if(c==0x80)return 0;
    if(c!='e'&&c!='E')return 1;
    c=input_next(d,&after);if(c!='u'&&c!='U')return 1;
    c=input_next(d,&after);if(c!='r'&&c!='R')return 1;
    c=input_next(d,&after);
    if(c=='o'||c=='O')c=input_next(d,&after);
    return letter(c);
}

/* Register all three boundaries so they follow the text as it expands. */
struct number_span {
    delta_rule_block scope;
    delta_loc start, middle, end;
    int status;
};

enum {
    INPUT = 1, NAME = 0, CLASS = 3, DIGIT = 2,
    ZERO = 53, COMMA = 64, PERIOD = 65,
    NUMBER_MODE = 1370, NUMBER_DONE = 1398,
    CHARACTER_MODE = 1582, ORDINAL_MODE = 1594, ORDINAL_DONE = 1606,
    SEPARATOR_NAME = 1630, NUMBER_TOKEN = 2264, ORDINAL_FLAG = 9
};

static void select_mode(delta_state *d, unsigned field, unsigned source)
{
    unsigned char *globals = (unsigned char *)d + DG_BASE;
    memcpy(globals + field, globals + source, sizeof(int16_t));
}

static int read_fraction(delta_state *d, struct number_span *f)
{
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    delta_token start = {.value = f->start.value};
    lpta_loadp(d, &start);
    if (setscan_r(d, INPUT)) return 94;
    int comma = !testFldeq(d, INPUT, NAME, COMMA);
    if (!comma && testFldeq(d, INPUT, NAME, PERIOD)) return 94;
    if (advance_tok(d)) return 94;

    f->middle.value = v->scan_ptr;
    int leading_zero = !testFldeq(d, INPUT, NAME, ZERO);
    size_t count = 0;
    while (!testFldeq(d, INPUT, CLASS, DIGIT)) {
        int32_t before = v->scan_ptr;
        if (advance_tok(d) || v->scan_ptr == before) return 94;
        f->end.value = v->scan_ptr;
        ++count;
    }
    if (!count) return 94;

    /* Only a two-digit quantity without a leading zero can use the tens
     * reader. A comma in an ordinary decimal always spells the digits. */
    int pair = count == 2 && !leading_zero && (!comma || !individual_digits(d, f->end.value));
    int32_t owner = EVV_REF(d), digits = EVV_REF(&f->middle), end = EVV_REF(&f->end);
    select_mode(d, CHARACTER_MODE, SEPARATOR_NAME);
    reloq_call_dede61_ger_char_name(d, owner, EVV_REF(&f->start), digits);
    if (pair)
        reloq_call_dede61_convert_ger_double(d, owner, digits, end);
    else
        reloq_call_dede61_single_chars(d, owner, digits, end);
    select_mode(d, NUMBER_MODE, NUMBER_DONE);
    return 0;
}

/* Use the reader's alphabet so ü and ß stay one input character each. */
static int encode_word(const char *word, uint8_t *codes, size_t capacity)
{
    size_t n = 0;
    for (; *word; ++word) {
        const unsigned char *p = memchr(alphabet, (unsigned char)*word, sizeof alphabet);
        if (!p || n == capacity) return -1;
        codes[n++] = (uint8_t)(p - alphabet);
    }
    return (int)n;
}

static int write_part(delta_state *d, const delta_loc *begin, const delta_loc *end,
                      const char *word)
{
    uint8_t codes[12];
    int n = encode_word(word, codes, sizeof codes);
    if (n < 0) return 94;
    delta_token left = {.value = begin->value}, right = {.value = end->value};
    lpta_rpta_loadp(d, &left, &right);
    if (n) return insert_2pt_s(d, INPUT, (uint8_t)n, codes, 0) ? 94 : 0;
    if (delete_2pt(d, INPUT, 0)) return 94;
    right.value = end->value;
    lpta_loadp(d, &right);
    delete_1pt(d, INPUT);
    return 0;
}

/* The date and ordinal recognizer tracks the point separately from the
 * last digit. Keep both positions until all letters have been inserted. */
static int ordinal(delta_state *d, struct number_span *f)
{
    return !reloq_call_dede61_test_for_ger_ordinal(d, EVV_REF(d), EVV_REF(&f->start),
                                                   EVV_REF(&f->end), EVV_REF(&f->middle));
}

static void finish_ordinal(delta_state *d, struct number_span *f)
{
    unsigned char *fields = (unsigned char *)d + DG_BASE;
    int16_t mode, expected;
    memcpy(&mode, fields + CHARACTER_MODE, sizeof mode);
    memcpy(&expected, fields + ORDINAL_MODE, sizeof expected);
    if (mode == expected) return;
    f->end.value = f->middle.value;
    delta_loc *token = (delta_loc *)(fields + NUMBER_TOKEN);
    npush_s(d, 1);
    token->field = ORDINAL_FLAG;
    npop(d, token);
}

/* Cardinals still use the language's digit names. Ordinal stems include
 * the ending -e, with the inflection supplied by the surrounding text. */
static int read_unit(delta_state *d, struct number_span *f)
{
    static const char *const forms[] = {
        NULL, "erste", "zweite", "dritte", "vierte", "f\374nfte",
        "sechste", "siebte", "achte", "neunte"
    };
    if (!ordinal(d, f))
        return reloq_call_dede61_ger_char_name(d, EVV_REF(d), EVV_REF(&f->start), EVV_REF(&f->end));
    int32_t at = f->start.value;
    unsigned unit = (unsigned)(input_next(d, &at) - '0');
    if (unit > 9) return 94;
    if (forms[unit] && write_part(d, &f->start, &f->end, forms[unit])) return 94;
    finish_ordinal(d, f);
    return 0;
}

static int read_teen(delta_state *d, struct number_span *f)
{
    static const char *const forms[] = {
        "zehn", "elf", "zw\366lf", "dreizehn", "vierzehn",
        "f\374nfzehn", "sechzehn", "siebzehn", "achtzehn", "neunzehn"
    };
    int32_t at = f->start.value;
    if (input_next(d, &at) != '1') return 94;
    unsigned unit = (unsigned)(input_next(d, &at) - '0');
    if (unit > 9 || write_part(d, &f->start, &f->end, forms[unit])) return 94;
    if (reloq_call_dede61_insert_space(d, EVV_REF(d), EVV_REF(&f->start))) return 94;
    if (ordinal(d, f)) {
        /* Insert the two letters before the tracked end. The point and
         * any reading index at that boundary remain separate. */
        uint8_t suffix[2];
        if (encode_word("te", suffix, sizeof suffix) != 2) return 94;
        delta_token right = {.value = f->end.value};
        rpta_loadp(d, &right);
        if (!vrange_l(d, &d->rpta, &d->lpta, INPUT, 0) ||
            !ins_tokens_s(d, INPUT, suffix, sizeof suffix, 0)) return 94;
        finish_ordinal(d, f);
        select_mode(d, CHARACTER_MODE, ORDINAL_DONE);
    }
    return 0;
}

static int read_pair(delta_state *d, struct number_span *f)
{
    static const char *const prefix[] = {
        "", "einund", "zweiund", "dreiund", "vierund", "f\374nfund",
        "sechsund", "siebenund", "achtund", "neunund"
    };
    static const char *const tens[] = {
        "zwanzig", "drei\337ig", "vierzig", "f\374nfzig",
        "sechzig", "siebzig", "achtzig", "neunzig"
    };
    int32_t at = f->start.value;
    int high = input_next(d, &at) - '0';
    f->middle.value = at;
    int low = input_next(d, &at) - '0';
    if ((unsigned)high > 9 || (unsigned)low > 9) return 94;
    int32_t owner = EVV_REF(d), start = EVV_REF(&f->start), end = EVV_REF(&f->end);
    if (high == 1) return reloq_call_dede61_convert_ger_teens(d, owner, start, end);
    if (high == 0) {
        if (reloq_call_dede61_convert_ger_single_digit(d, owner, EVV_REF(&f->middle), end))
            return 94;
    } else {
        /* German says the unit first. Keep each side of the source
         * boundary separate so indices survive the reversed word order. */
        if (write_part(d, &f->middle, &f->end, tens[high-2]) ||
            write_part(d, &f->start, &f->middle, prefix[low])) return 94;
    }
    return reloq_call_dede61_insert_space(d, owner, start);
}

static int32_t expand_number(delta_state *d, int32_t p1, int32_t p2,
                             int (*read)(delta_state *, struct number_span *))
{
    if (!d || !d->vars || !p1 || !p2 || deltaErrorThrown(d)) return 94;
    struct number_span *f = evv_frame_push(sizeof *f);
    if (!f) return 94;
    memset(f, 0, sizeof *f);
    f->status = 94;
    volatile int entered = 0;
    if (EVV_LAND_SAVE((intptr_t)f->scope.landing)) goto done;
    if (ventproc(d, &f->scope.rec, f->scope.fence[0], f->scope.fence[1],
                 f->scope.fence[2], f->scope.landing)) goto done;
    entered = 1;
    if (get_parm(d, &f->start, EVV_AT(delta_loc *, p1), DK_SYNC) ||
        get_parm(d, &f->end, EVV_AT(delta_loc *, p2), DK_SYNC)) goto done;
    push_ptr_init(d, &f->middle);
    fence(d, 0, NULL);
    EVV_AT(delta_vars *, d->vars)->testing = 0;
    f->status = read(d, f);
    if (!f->status) EVV_AT(delta_loc *, p2)->value = f->end.value;
done:
    if (entered && vretproc(d, f->status ? 94 : 1)) f->status = 94;
    int status = f->status;
    evv_land_forget((uintptr_t)f, (uintptr_t)f + sizeof *f);
    evv_frame_pop(f);
    return status;
}

int32_t reloq_dede61_add_ger_point_digits(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    return expand_number(state, p1, p2, read_fraction);
}

int32_t reloq_dede61_convert_ger_double(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    return expand_number(state, p1, p2, read_pair);
}

int32_t reloq_dede61_convert_ger_single_digit(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    return expand_number(state, p1, p2, read_unit);
}

int32_t reloq_dede61_convert_ger_teens(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    return expand_number(state, p1, p2, read_teen);
}
