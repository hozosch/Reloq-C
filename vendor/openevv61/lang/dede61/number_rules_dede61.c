/* Number policies shared by native token normalization and sentence input. */
#include "delta.h"
#include "delta_rules_dede61.h"
#include "reloq61_rule_calls_dede61.h"
#include <string.h>

static int input_next(delta_state *d,int32_t *at)
{
    static const unsigned char alphabet[]={
#include "reloq61_german_alphabet.inc"
    };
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

/* These three boundaries must follow the input as the name of the
 * separator and the words for the digits replace their source records. */
struct fraction {
    delta_rule_block scope;
    delta_loc separator, digits, end;
    int status;
};

enum {
    INPUT = 1, NAME = 0, CLASS = 3, DIGIT = 2,
    ZERO = 53, COMMA = 64, PERIOD = 65,
    NUMBER_MODE = 1370, NUMBER_DONE = 1398,
    CHARACTER_MODE = 1582, SEPARATOR_NAME = 1630
};

static void select_mode(delta_state *d, unsigned field, unsigned source)
{
    unsigned char *globals = (unsigned char *)d + DG_BASE;
    memcpy(globals + field, globals + source, sizeof(int16_t));
}

static int read_fraction(delta_state *d, struct fraction *f)
{
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    delta_token start = {.value = f->separator.value};
    lpta_loadp(d, &start);
    if (setscan_r(d, INPUT)) return 94;
    int comma = !testFldeq(d, INPUT, NAME, COMMA);
    if (!comma && testFldeq(d, INPUT, NAME, PERIOD)) return 94;
    if (advance_tok(d)) return 94;

    f->digits.value = v->scan_ptr;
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
    int32_t owner = EVV_REF(d), digits = EVV_REF(&f->digits), end = EVV_REF(&f->end);
    select_mode(d, CHARACTER_MODE, SEPARATOR_NAME);
    reloq_call_dede61_ger_char_name(d, owner, EVV_REF(&f->separator), digits);
    if (pair)
        reloq_call_dede61_convert_ger_double(d, owner, digits, end);
    else
        reloq_call_dede61_single_chars(d, owner, digits, end);
    select_mode(d, NUMBER_MODE, NUMBER_DONE);
    return 0;
}

int32_t reloq_dede61_add_ger_point_digits(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    delta_state *d = state;
    if (!d || !d->vars || !p1 || !p2 || deltaErrorThrown(d)) return 94;
    struct fraction *f = evv_frame_push(sizeof *f);
    if (!f) return 94;
    memset(f, 0, sizeof *f);
    f->status = 94;
    volatile int entered = 0;
    if (EVV_LAND_SAVE((intptr_t)f->scope.landing)) goto done;
    if (ventproc(d, &f->scope.rec, f->scope.fence[0], f->scope.fence[1],
                 f->scope.fence[2], f->scope.landing)) goto done;
    entered = 1;
    if (get_parm(d, &f->separator, EVV_AT(delta_loc *, p1), DK_SYNC) ||
        get_parm(d, &f->end, EVV_AT(delta_loc *, p2), DK_SYNC)) goto done;
    push_ptr_init(d, &f->digits);
    fence(d, 0, NULL);
    EVV_AT(delta_vars *, d->vars)->testing = 0;
    f->status = read_fraction(d, f);
    if (!f->status) EVV_AT(delta_loc *, p2)->value = f->end.value;
done:
    if (entered && vretproc(d, f->status ? 94 : 1)) f->status = 94;
    int status = f->status;
    evv_land_forget((uintptr_t)f, (uintptr_t)f + sizeof *f);
    evv_frame_pop(f);
    return status;
}
