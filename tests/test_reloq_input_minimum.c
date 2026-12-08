/* Exercise the real language adapters and their shared minimum selection.
 * This uses inline short values; the full engine tests cover record-backed
 * parameters and the surrounding language pipeline. */
#include <assert.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "delta.h"

static _Alignas(max_align_t) unsigned char memory[32000];
unsigned char *evv_arena_base=memory;
size_t evv_arena_size=sizeof memory;

int32_t deltaErrorThrown(delta_state *state)
{return EVV_AT(delta_vars *,state->vars)->error_thrown;}
int get_parm(delta_state *state,delta_loc *out,delta_loc *in,int16_t kind)
{(void)state;(void)out;(void)in;(void)kind;abort();}

typedef int32_t (*rule_fn)(void *,int32_t,int32_t,int32_t,int32_t);
#define DECLARE(tag) extern int32_t reloq_##tag##_set_min_token_vals(void *,int32_t,int32_t,int32_t,int32_t)
DECLARE(dede61);DECLARE(enus61);DECLARE(engb61);DECLARE(eses61);DECLARE(esmx61);
DECLARE(fifi);DECLARE(frca61);DECLARE(frfr61);DECLARE(itit61);DECLARE(jajp61);DECLARE(ptbr);
DECLARE(zhcn61);DECLARE(kokr61);
#undef DECLARE
extern int32_t reloq_zhcn61_set_chi_min_syll_vals(void *,int32_t,int32_t,int32_t,int32_t);
extern int32_t reloq_kokr61_set_kor_min_token_vals(void *,int32_t,int32_t,int32_t,int32_t);

struct language {
    const char *name;rule_fn rule;
    unsigned selected,ordinary,configured_first,configured_last;
    int policy;unsigned special_mode;rule_fn special;
};
static const struct language languages[]={
    {"de",reloq_dede61_set_min_token_vals,3366,3358,1928,1932,0,0,NULL},
    {"en-US",reloq_enus61_set_min_token_vals,3458,3450,2020,2024,0,0,NULL},
    {"en-GB",reloq_engb61_set_min_token_vals,3458,3450,2020,2024,0,0,NULL},
    {"es-ES",reloq_eses61_set_min_token_vals,3370,3362,1924,1928,1,0,NULL},
    {"es-MX",reloq_esmx61_set_min_token_vals,3370,3362,1924,1928,1,0,NULL},
    {"fi",reloq_fifi_set_min_token_vals,3354,3346,1924,1928,0,0,NULL},
    {"fr-CA",reloq_frca61_set_min_token_vals,3470,3462,2024,2028,0,0,NULL},
    {"fr-FR",reloq_frfr61_set_min_token_vals,3470,3462,2024,2028,0,0,NULL},
    {"it",reloq_itit61_set_min_token_vals,3370,3362,1932,1936,0,0,NULL},
    {"ja",reloq_jajp61_set_min_token_vals,3378,3370,1942,1946,0,0,NULL},
    {"pt-BR",reloq_ptbr_set_min_token_vals,3362,3354,1924,1928,0,0,NULL},
    {"zh",reloq_zhcn61_set_min_token_vals,3382,3374,1946,1950,2,3398,reloq_zhcn61_set_chi_min_syll_vals},
    {"ko",reloq_kokr61_set_min_token_vals,3406,3398,1952,1956,3,3426,reloq_kokr61_set_kor_min_token_vals}
};
static void put_short(delta_state *state,unsigned offset,int16_t value)
{memcpy((unsigned char *)state+DG_BASE+offset,&value,sizeof value);}

int main(void)
{
    delta_state *state=(delta_state *)(memory+64);
    delta_loc *cells=(delta_loc *)(memory+8192);
    delta_vars *vars=(delta_vars *)(memory+16000);
    state->vars=16000;
    const int32_t a=8192,b=8192+(int32_t)sizeof *cells,c=8192+2*(int32_t)sizeof *cells;
    size_t checks=0;
    for(size_t language=0;language<sizeof languages/sizeof *languages;++language) {
        const struct language *spec=languages+language;
        for(int equal=0;equal<=1;++equal)
        for(int special=0;special<=(spec->policy>=2);++special)
        for(int mode=INT16_MIN;mode<=INT16_MAX;++mode) {
            int16_t configured_first=-123,configured_last=321;
            int16_t expected_first=-111,expected_last=222;
            put_short(state,spec->selected,equal?7:8);
            put_short(state,spec->ordinary,7);
            put_short(state,spec->configured_first,configured_first);
            put_short(state,spec->configured_last,configured_last);
            if(spec->policy>=2)put_short(state,spec->special_mode,special?7:9);
            cells[0]=(delta_loc){DK_SHORT2,(int16_t)mode,0};
            cells[1]=(delta_loc){DK_SHORT2,expected_first,0};
            cells[2]=(delta_loc){DK_SHORT2,expected_last,0};
            if(mode==1){expected_first=1;expected_last=0;}
            else if(spec->policy==1&&equal) {
                if(mode>3){expected_first=3;expected_last=4;}
                else {expected_first=configured_first;expected_last=configured_last;}
            } else if(spec->policy>=2&&special) {
                if(spec->policy==2) {
                    if(mode==2||mode==3)expected_first=expected_last=7;
                    if(mode==4)expected_first=expected_last=8;
                } else {
                    if(mode==2){expected_first=configured_first;expected_last=configured_last;}
                    if(mode==3){expected_first=3;expected_last=2;}
                    if(mode==4){expected_first=4;expected_last=3;}
                }
            } else if(spec->policy!=1&&!equal) {
                if(mode==2){expected_first=configured_first;expected_last=configured_last;}
                if(mode==3){expected_first=4;expected_last=5;}
                if(mode==4){expected_first=6;expected_last=6;}
            }
            int32_t status=spec->rule(state,0,a,b,c);
            if(status||cells[1].field!=expected_first||cells[2].field!=expected_last) {
                fprintf(stderr,"minimum %s: mode %d equal %d gave %d/%d status %d, expected %d/%d\n",
                    spec->name,mode,equal,cells[1].field,cells[2].field,status,
                    expected_first,expected_last);
                return 1;
            }
            ++checks;
        }
        if(spec->special)for(int mode=INT16_MIN;mode<=INT16_MAX;++mode) {
            int16_t expected_first=-111,expected_last=222;
            cells[0]=(delta_loc){DK_SHORT2,(int16_t)mode,0};
            cells[1]=(delta_loc){DK_SHORT2,expected_first,0};
            cells[2]=(delta_loc){DK_SHORT2,expected_last,0};
            if(spec->policy==2) {
                if(mode==2||mode==3)expected_first=expected_last=7;
                if(mode==4)expected_first=expected_last=8;
            } else {
                if(mode==2){expected_first=-123;expected_last=321;}
                if(mode==3){expected_first=3;expected_last=2;}
                if(mode==4){expected_first=4;expected_last=3;}
            }
            assert(spec->special(state,0,a,b,c)==0);
            assert(cells[1].field==expected_first&&cells[2].field==expected_last);
            ++checks;
        }
        vars->error_thrown=1;
        cells[1].field=17;cells[2].field=19;
        assert(spec->rule(state,0,a,b,c)==94);
        assert(cells[1].field==17&&cells[2].field==19);
        vars->error_thrown=0;
        /* Parameters can also arrive as long or fixed values. */
        cells[0]=(delta_loc){DK_LONG,0,1};
        cells[1]=(delta_loc){DK_SHORT2,17,0};
        cells[2]=(delta_loc){DK_SHORT2,19,0};
        assert(spec->rule(state,0,a,b,c)==0);
        assert(cells[1].field==1&&cells[2].field==0);
        cells[0]=(delta_loc){DK_FIXED,0,10000};
        cells[1].field=17;cells[2].field=19;
        assert(spec->rule(state,0,a,b,c)==0);
        assert(cells[1].field==1&&cells[2].field==0);
        /* Outputs may refer to the same cell; the last result wins. */
        cells[0]=(delta_loc){DK_SHORT2,1,0};
        cells[1].field=17;
        assert(spec->rule(state,0,a,b,b)==0&&cells[1].field==0);
        cells[1].field=17;cells[2].field=19;
        assert(spec->rule(state,0,0,b,c)==94);
        assert(cells[1].field==17&&cells[2].field==19);
    }
    printf("Token minimums: %zu full 16-bit mode and language-policy checks passed\n",checks);
    return 0;
}
