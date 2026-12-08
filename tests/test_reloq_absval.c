/* Exercise every real language entrypoint and every signed 16-bit input. */
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "delta.h"

static _Alignas(max_align_t) unsigned char memory[32000];
unsigned char *evv_arena_base=memory;
size_t evv_arena_size=sizeof memory;

int32_t deltaErrorThrown(delta_state *state)
{return EVV_AT(delta_vars *,state->vars)->error_thrown;}

/* The provider's inline argument kinds, without record traversal. Live
 * speech comparisons exercise the record-backed arguments separately. */
int get_parm(delta_state *state,delta_loc *out,delta_loc *in,int16_t kind)
{
    (void)state;
    out->kind=kind;
    if(kind!=DK_SHORT2)return 1;
    if(in->kind==DK_SHORT2)out->field=in->field;
    else if(in->kind==DK_LONG)out->field=(int16_t)in->value;
    else if(in->kind==DK_FIXED)out->field=(int16_t)delta_fixed_int(in->value);
    else return 1;
    return 0;
}

typedef int32_t (*rule_fn)(void *,int32_t,int32_t,int32_t);
#define DECLARE(tag) extern int32_t reloq_##tag##_absval(void *,int32_t,int32_t,int32_t)
DECLARE(dede61);DECLARE(enus61);DECLARE(engb61);DECLARE(eses61);DECLARE(esmx61);
DECLARE(fifi);DECLARE(frca61);DECLARE(frfr61);DECLARE(itit61);DECLARE(jajp61);
DECLARE(ptbr);DECLARE(zhcn61);DECLARE(kokr61);
#undef DECLARE
static const struct {const char *name;rule_fn rule;} languages[]={
    {"de",reloq_dede61_absval},{"en-US",reloq_enus61_absval},
    {"en-GB",reloq_engb61_absval},{"es-ES",reloq_eses61_absval},
    {"es-MX",reloq_esmx61_absval},{"fi",reloq_fifi_absval},
    {"fr-CA",reloq_frca61_absval},{"fr-FR",reloq_frfr61_absval},
    {"it",reloq_itit61_absval},{"ja",reloq_jajp61_absval},
    {"pt-BR",reloq_ptbr_absval},{"zh",reloq_zhcn61_absval},
    {"ko",reloq_kokr61_absval}
};

#define CHECK(condition) do { \
    if(!(condition)){fprintf(stderr,"absolute value check failed at line %d\n",__LINE__);return 1;} \
} while(0)

int main(void)
{
    delta_state *state=(delta_state *)(memory+64);
    delta_loc *cells=(delta_loc *)(memory+8192);
    delta_vars *vars=(delta_vars *)(memory+16000);
    state->vars=16000;
    const int32_t input=8192,output=8192+(int32_t)sizeof *cells;
    size_t checks=0;
    for(size_t language=0;language<sizeof languages/sizeof *languages;++language) {
        rule_fn rule=languages[language].rule;
        for(int number=INT16_MIN;number<=INT16_MAX;++number) {
            uint16_t expected=(uint16_t)(number<0?-number:number);
            cells[0]=(delta_loc){DK_SHORT2,(int16_t)number,0x11223344};
            cells[1]=(delta_loc){DK_SHORT2,-11,0x12345678};
            state->unknown_3c=5;vars->unknown_11e8=7;
            int32_t status=rule(state,0,input,output);
            if(status||(uint16_t)cells[1].field!=expected||cells[1].kind!=DK_SHORT2||
               cells[1].value!=0x12345678||cells[0].field!=number||
               state->unknown_3c||vars->unknown_11e8) {
                fprintf(stderr,"absolute value %s: input %d produced %u, status %d\n",
                    languages[language].name,number,(unsigned)(uint16_t)cells[1].field,status);
                return 1;
            }
            ++checks;
            /* The same cell can be both input and output. */
            cells[0]=(delta_loc){DK_SHORT2,(int16_t)number,0x11223344};
            CHECK(rule(state,0,input,input)==0);
            CHECK((uint16_t)cells[0].field==expected&&cells[0].value==0x11223344);
            ++checks;
        }
        cells[0]=(delta_loc){DK_LONG,0,-32768};
        cells[1]=(delta_loc){DK_SHORT2,-11,42};
        CHECK(rule(state,0,input,output)==0&&(uint16_t)cells[1].field==0x8000);
        cells[0]=(delta_loc){DK_FIXED,0,-12345};
        CHECK(rule(state,0,input,output)==0&&cells[1].field==1);
        /* The legacy rule writes the 16-bit field even for a long cell. */
        cells[0]=(delta_loc){DK_SHORT2,-9,0};
        cells[1]=(delta_loc){DK_LONG,-11,0x12345678};
        CHECK(rule(state,0,input,output)==0&&cells[1].field==9&&cells[1].value==0x12345678);
        /* Failed inline conversions leave the zero-initialized input at zero. */
        cells[0]=(delta_loc){DK_SYNC,99,0};
        CHECK(rule(state,0,input,output)==0&&cells[1].field==0);
        vars->error_thrown=1;cells[1].field=17;
        CHECK(rule(state,0,input,output)==94&&cells[1].field==17);
        vars->error_thrown=0;
        CHECK(rule(state,0,0,output)==94&&cells[1].field==17);
    }
    printf("Scalar absolute values: %zu signed inputs, alias and language checks passed\n",checks);
    return 0;
}
