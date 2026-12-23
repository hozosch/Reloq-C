/* Check the language adapters, record boundaries, aliases and scan state. */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "delta.h"

static _Alignas(max_align_t) unsigned char memory[32000];
unsigned char *evv_arena_base = memory;
size_t evv_arena_size = sizeof memory;
__thread const delta_language *delta_lang_current;
void delta_lang_none(void) { abort(); }
int32_t deltaErrorThrown(delta_state *d) { return EVV_AT(delta_vars *, d->vars)->error_thrown; }
int32_t evv_ref_checked(const void *p) {
    if (!p) return 0;
    ptrdiff_t n = (const unsigned char *)p - memory;
    return n >= 0 && (size_t)n < sizeof memory ? (int32_t)n : 0;
}
void *TFLDS(void *p) { return (unsigned char *)p + 8; }

static uint16_t name_offset;
static void put_name(void *dst, const void *value) {
    ((uint8_t *)dst)[name_offset] = *(const uint8_t *)value;
}
static void (*const writers[])(void *, const void *) = {put_name};
static delta_stmt table[2];
static delta_language language = {.stmtbl = table};
void vinitflds(delta_state *d, uint8_t type, void *dst, const void *value) {
    (void)d;
    if (type != 1) abort();
    memcpy(dst, table[1].deflt, (size_t)table[1].length);
    put_name(dst, value);
}
int get_parm(delta_state *d, delta_loc *out, delta_loc *input, int16_t kind) {
    (void)d;
    if (kind == DK_LONG) {
        out->kind = kind;
        if (input->kind == DK_SHORT2) out->value = input->field;
        else if (input->kind == DK_LONG) out->value = input->value;
        else if (input->kind == DK_FIXED) out->value = delta_fixed_int(input->value);
        else if (input->kind >= 0) {
            out->value = (int16_t)input->value;
            input->field = -1;
        } else return 1;
        return 0;
    }
    if (kind != DK_SHORT2) abort();
    out->kind = kind;
    if (input->kind == DK_SHORT2) out->field = input->field;
    else if (input->kind == DK_LONG) out->field = (int16_t)input->value;
    else if (input->kind == DK_FIXED) out->field = (int16_t)delta_fixed_int(input->value);
    else if (input->kind >= 0) {
        memcpy(&out->field, (const uint8_t *)input + 4, sizeof out->field);
        input->field = -1;
    } else return 1;
    return 0;
}
void lpta_loadp(delta_state *d, const delta_token *input) {
    d->lpta.flags = 1; d->lpta.node = input->value; d->lpta.offset = 0;
}
int setscan_l(delta_state *d, uint8_t field) {
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    if (field != 1 || !d->lpta.node) return 1;
    v->scan_ptr = d->lpta.node; v->scan_field = field;
    v->scan_rev = 0; v->scan_held = 1;
    return 0;
}
enum { RANGE_START = 4000, TOKEN_SIZE = 64 };
int advance_tok(delta_state *d) {
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    if (v->fence_count || v->scan_ptr <= RANGE_START) return 1;
    v->scan_ptr -= TOKEN_SIZE;
    v->scan_held = 0;
    return 0;
}
static int has_sync, can_advance;
int32_t vgetsc(delta_state *d, int32_t back, int32_t context, int32_t at, uint8_t field) {
    (void)d;
    if (back != 1 || context || field != 1) abort();
    if (at > RANGE_START) {
        if ((at - RANGE_START) % TOKEN_SIZE == 0) return at - (has_sync ? 16 : 32);
        return at - 16;
    }
    if (at == 3000) return has_sync ? 3100 : 3200;
    if (at == 3100) return 3200;
    return 0;
}
int vscanadv(delta_state *d, int32_t step, int32_t use_fence) {
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    if (step != 1 || use_fence != 1 || !can_advance) return 0;
    int32_t next = vgetsc(d, 1, 0, v->scan_ptr, 1);
    if (!next) return 0;
    v->scan_ptr = next; v->scan_held = 0;
    return 1;
}

typedef int32_t (*rule_fn)(void *, int32_t, int32_t, int32_t);
typedef int32_t (*ternary_fn)(void *, int32_t, int32_t, int32_t, int32_t);
#define ENTRY_NAME(tag, suffix) reloq_##tag##_##suffix
#define DECLARE(tag) \
 extern int32_t ENTRY_NAME(tag,token_to_number)(void *,int32_t,int32_t,int32_t); \
 extern int32_t ENTRY_NAME(tag,modulus)(void *,int32_t,int32_t,int32_t,int32_t); \
 extern int32_t ENTRY_NAME(tag,strip_last_digit)(void *,int32_t,int32_t,int32_t); \
 extern int32_t ENTRY_NAME(tag,string_to_number)(void *,int32_t,int32_t,int32_t,int32_t); \
 extern int32_t ENTRY_NAME(tag,string_to_short)(void *,int32_t,int32_t,int32_t,int32_t); \
 extern int32_t ENTRY_NAME(tag,token_to_digit)(void *,int32_t,int32_t,int32_t)
DECLARE(dede61); DECLARE(enus61); DECLARE(engb61); DECLARE(eses61); DECLARE(esmx61);
DECLARE(fifi); DECLARE(frca61); DECLARE(frfr61); DECLARE(itit61); DECLARE(jajp61);
DECLARE(ptbr); DECLARE(zhcn61); DECLARE(kokr61);
#undef DECLARE

static const uint8_t german[5] = {0,0,0,0,1};
static const uint8_t spanish[6] = {0,0,0,1,0,1};
static const uint8_t common6[6] = {0,0,0,0,0,1};
static const uint8_t italian[7] = {0,0,0,1,0,0,1};
#define ENTRY(tag, bytes, offset) {#tag, ENTRY_NAME(tag,token_to_number), \
    ENTRY_NAME(tag,token_to_digit), ENTRY_NAME(tag,strip_last_digit), \
    ENTRY_NAME(tag,modulus), ENTRY_NAME(tag,string_to_number), \
    ENTRY_NAME(tag,string_to_short), bytes, sizeof bytes, offset}
static const struct entrypoints {
    const char *name;
    rule_fn number, digit, split;
    ternary_fn remainder, read_long, read_short;
    const uint8_t *defaults;
    size_t length; uint16_t offset;
} languages[] = {
    ENTRY(dede61,german,3), ENTRY(enus61,german,3), ENTRY(engb61,german,3),
    ENTRY(eses61,spanish,4), ENTRY(esmx61,spanish,4), ENTRY(fifi,german,3),
    ENTRY(frca61,common6,4), ENTRY(frfr61,common6,4), ENTRY(itit61,italian,5),
    ENTRY(jajp61,common6,4), ENTRY(ptbr,common6,4), ENTRY(zhcn61,german,3),
    ENTRY(kokr61,common6,4)
};
#undef ENTRY
#define CHECK(test) do { if (!(test)) { \
 fprintf(stderr,"digit input check failed at %s:%d\n",__FILE__,__LINE__);return 1; \
} } while (0)

/* Each token contributes one character between two boundaries. Optional
 * synchronization records sit between a boundary and the character. */
static int32_t range_end(const char *text) {
    int32_t pos = RANGE_START;
    while (*text) {
        pos += TOKEN_SIZE;
        if (pos >= 8000) abort();
        memory[pos - 16] = 2;
        memory[pos - 32] = 0;
        memory[pos - 32 + 8 + name_offset] = *text >= '0' && *text <= '9'
            ? (uint8_t)(53 + *text - '0') : 7;
        ++text;
    }
    return pos;
}

static int check_decimals(delta_state *state, size_t language_index) {
    const struct entrypoints *lang = &languages[language_index];
    delta_vars *vars = EVV_AT(delta_vars *, state->vars);
    const int32_t a = 8200, b = 8240, c = 8280;
    delta_loc *x = EVV_AT(delta_loc *, a);
    delta_loc *y = EVV_AT(delta_loc *, b);
    delta_loc *out = EVV_AT(delta_loc *, c);
    int german_scale = strcmp(lang->name, "dede61") == 0;
    for (int n = INT16_MIN; n <= INT16_MAX; ++n) {
        *x = (delta_loc){DK_SHORT2, (int16_t)n, 17};
        *y = (delta_loc){DK_LONG, 23, -10};
        *out = (delta_loc){DK_LONG, 29, 0};
        CHECK(lang->remainder(state, 0, a, b, c) == 0);
        CHECK(out->value == n % -10 && out->field == 29);
        CHECK(lang->split(state, 0, a, b) == 0);
        CHECK(x->value == n / 10 && y->value == n % 10);
        CHECK(x->field == n && x->kind == DK_SHORT2 && y->field == 23);
    }
    static const struct { int32_t input, ordinary, german; } large[] = {
        {214748, 21474, 21474}, {214749, 21474, -21474}, {-214749, -21474, 21474},
        {2147484, -214748, 0}, {268435456, 214748, 0},
        {INT32_MIN, 0, 0}, {INT32_MAX, 0, 0}
    };
    for (size_t i = 0; i < sizeof large / sizeof *large; ++i) {
        *x = (delta_loc){DK_LONG, 0, large[i].input};
        CHECK(lang->split(state, 0, a, b) == 0);
        CHECK(x->value == (german_scale ? large[i].german : large[i].ordinary));
        CHECK(y->value == large[i].input % 10);
    }
    *x = (delta_loc){DK_FIXED, 0, -123459};
    CHECK(lang->split(state, 0, a, a) == 0 && x->value == -2);
    *x = (delta_loc){DK_LONG, 0, INT32_MIN};
    *y = (delta_loc){DK_LONG, 0, -1};
    CHECK(lang->remainder(state, 0, a, b, b) == 0 && y->value == 0);
    CHECK(lang->remainder(state, 0, a, b, a) == 94 && x->value == INT32_MIN);
    *x = (delta_loc){1, 0, 127};
    CHECK(lang->split(state, 0, a, b) == 0 && x->field == -1 && x->value == 12 && y->value == 7);

    static const struct { const char *text; int32_t expected; } cases[] = {
        {"", 0}, {"007", 7}, {"12039", 12039}, {"1x3", 133}, {"12x", 120},
        {"32768", 32768}, {"65536", 65536}, {"2147483648", INT32_MIN},
        {"4294967295", -1}, {"4294967296", 0}, {"10000000000000000000000000000000005", 5}
    };
    delta_tpos old_left = state->lpta, old_right = state->rpta;
    vars->scan_ptr = 357; vars->scan_field = 2; vars->scan_rev = 1; vars->scan_held = 1;
    vars->fence_count = 3; vars->compared_equal = -1;
    for (has_sync = 0; has_sync < 2; ++has_sync) {
        for (size_t i = 0; i < sizeof cases / sizeof *cases; ++i) {
            *x = (delta_loc){DK_SYNC, 0, RANGE_START};
            *y = (delta_loc){DK_SYNC, 0, range_end(cases[i].text)};
            *out = (delta_loc){DK_LONG, 91, -15};
            CHECK(lang->read_long(state, 0, a, b, c) == 0);
            CHECK(out->value == cases[i].expected && out->field == 91);
            *out = (delta_loc){DK_SHORT2, 91, -15};
            CHECK(lang->read_short(state, 0, a, b, c) == 0);
            CHECK(out->field == (int16_t)cases[i].expected && out->value == -15);
            CHECK(lang->read_long(state, 0, a, b, b) == 0 && y->value == cases[i].expected);
            CHECK(!memcmp(&state->lpta, &old_left, sizeof old_left));
            CHECK(!memcmp(&state->rpta, &old_right, sizeof old_right));
            CHECK(vars->scan_ptr == 357 && vars->scan_field == 2 && vars->scan_rev && vars->scan_held);
            CHECK(vars->fence_count == 3 && vars->compared_equal == -1);
        }
    }
    x->value = RANGE_START + TOKEN_SIZE;
    y->value = range_end("01234");
    CHECK(lang->read_long(state, 0, a, b, c) == 0 && out->value == 1234);
    x->value = RANGE_START - TOKEN_SIZE;
    CHECK(lang->read_long(state, 0, a, b, c) == 94 && out->value == 1234);
    CHECK(vars->scan_ptr == 357 && vars->fence_count == 3);
    vars->error_thrown = 1;
    CHECK(lang->split(state, 0, a, b) == 94 && y->value == RANGE_START + 5 * TOKEN_SIZE);
    CHECK(lang->read_long(state, 0, a, b, c) == 94 && out->value == 1234);
    vars->error_thrown = 0;
    return 0;
}

int main(void) {
    delta_state *state = (delta_state *)(memory + 64);
    delta_vars *vars = (delta_vars *)(memory + 16000);
    delta_loc *input = (delta_loc *)(memory + 8192);
    delta_loc *output = (delta_loc *)(memory + 8224);
    const int32_t input_ref = 8192, output_ref = 8224;
    state->vars = 16000; delta_lang_current = &language;
    table[1].field_offset = &name_offset; table[1].put = writers;
    *(int32_t *)(memory + 3100) = 2; *(int32_t *)(memory + 3200) = 0;
    size_t checks = 0;
    for (size_t l = 0; l < sizeof languages / sizeof *languages; ++l) {
        table[1].length = (int32_t)languages[l].length;
        table[1].deflt = languages[l].defaults;
        name_offset = languages[l].offset;
        for (int code = 0; code < 256; ++code) {
            memset(input, 0, 16); input->kind = 1; input->field = -1;
            memcpy((uint8_t *)input + 4, table[1].deflt, languages[l].length);
            ((uint8_t *)input + 4)[name_offset] = (uint8_t)code;
            *output = (delta_loc){DK_SHORT2, 77, 0x12345678};
            int expected = code >= 53 && code <= 62 && languages[l].length != 7;
            int status = languages[l].number(state, 0, input_ref, output_ref);
            if (status != (expected ? 0 : 94) ||
                output->field != (expected ? code - 53 : 77) || output->value != 0x12345678) {
                fprintf(stderr,"record %s code %d status %d value %d\n",languages[l].name,code,status,output->field);
                return 1;
            }
            ++checks;
            for (int sync = 0; sync < 2; ++sync) {
                *input = (delta_loc){DK_SYNC,0,3000};
                *output = (delta_loc){DK_SHORT2,77,0x12345678};
                memset(memory + 3208, 0xa5, 8); memory[3208 + name_offset] = (uint8_t)code;
                has_sync = sync; can_advance = 1;
                state->lpta = (delta_tpos){.node=1234,.flags=3,.offset=17,.field=2};
                state->rpta = (delta_tpos){.node=987,.flags=1,.offset=9,.field=4};
                delta_tpos old_left = state->lpta;
                delta_tpos old_right = state->rpta;
                vars->scan_ptr=456;vars->scan_field=3;vars->scan_rev=1;vars->scan_held=1;
                vars->fence_count=2;vars->compared_equal=-1;state->unknown_3c=5;vars->unknown_11e8=7;
                status=languages[l].digit(state,0,input_ref,output_ref);
                expected=code>=53&&code<=62;
                if(status!=(expected?0:94)||output->field!=(expected?code-53:77)||
                   memcmp(&old_left,&state->lpta,sizeof old_left)||
                   memcmp(&old_right,&state->rpta,sizeof old_right)||vars->scan_ptr!=456||
                   vars->scan_field!=3||vars->scan_rev!=1||vars->scan_held!=1||
                   vars->fence_count!=2||vars->compared_equal!=-1||state->unknown_3c||vars->unknown_11e8) {
                    fprintf(stderr,"stream %s code %d sync %d status %d value %d\n",languages[l].name,code,sync,status,output->field);return 1;
                }
                ++checks;
            }
        }
        for(int code=53;code<=62;++code) for(size_t field=0;field<languages[l].length && field<6;++field) {
            memset(input,0,16);input->kind=1;input->field=-1;
            memcpy((uint8_t *)input+4,table[1].deflt,languages[l].length);
            ((uint8_t *)input+4)[name_offset]=(uint8_t)code;
            ((uint8_t *)input+4)[field]^=0x80;
            *output=(delta_loc){DK_SHORT2,77,0};
            CHECK(languages[l].number(state,0,input_ref,output_ref)==94 && output->field==77);
            ++checks;
        }
        *input=(delta_loc){DK_SYNC,0,3000};*output=(delta_loc){DK_SHORT2,77,0};
        memory[3208+name_offset]=53;has_sync=0;can_advance=0;
        CHECK(languages[l].digit(state,0,input_ref,output_ref)==94&&output->field==77);
        input->value=0;can_advance=1;
        CHECK(languages[l].digit(state,0,input_ref,output_ref)==94&&output->field==77);
        CHECK(languages[l].digit(state,0,0,output_ref)==94);
        CHECK(languages[l].number(state,0,input_ref,0)==94);
        /* An argument can also be the result cell; its record bytes and
         * token position must be read before the output is written. */
        memset(input,0,16);input->kind=1;input->field=-1;
        memcpy((uint8_t *)input+4,table[1].deflt,languages[l].length);
        ((uint8_t *)input+4)[name_offset]=53;
        int alias_status=languages[l].number(state,0,input_ref,input_ref);
        CHECK(alias_status==(languages[l].length==7?94:0));
        CHECK(input->field==(languages[l].length==7?-1:0));
        *input=(delta_loc){DK_SYNC,19,3000};can_advance=1;
        CHECK(languages[l].digit(state,0,input_ref,input_ref)==0);
        CHECK(input->kind==DK_SYNC&&input->field==0&&input->value==3000);
        checks+=2;
        vars->error_thrown=1;CHECK(languages[l].digit(state,0,input_ref,output_ref)==94);
        vars->error_thrown=0;
        CHECK(check_decimals(state, l) == 0);
    }
    printf("Decimal ranges, remainders and stress digits passed in %zu adapters.\n",
           sizeof languages / sizeof *languages);
    printf("Digit conversion: %zu record, stream, boundary and state checks passed\n",checks);
    return 0;
}
