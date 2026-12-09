/* Exercise the actual language adapters on modeled character/syllable paths. */
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "delta.h"

static _Alignas(max_align_t) unsigned char memory[32000];
unsigned char *evv_arena_base=memory;
size_t evv_arena_size=sizeof memory;
int32_t evv_ref_checked(const void *p)
{
 if(!p)return 0;
 ptrdiff_t offset=(const unsigned char *)p-memory;
 if(offset<0||(size_t)offset>=sizeof memory)return 0;
 return (int32_t)offset;
}
int32_t deltaErrorThrown(delta_state *d)
{return EVV_AT(delta_vars *,d->vars)->error_thrown;}
int get_parm(delta_state *d,delta_loc *out,delta_loc *in,int16_t kind)
{
 (void)d;
 if(kind==DK_SHORT2&&in->kind==5){out->kind=kind;out->field=-7;in->field=-1;return 0;}
 return 1;
}
/* In the actual runtime a projection moves across consecutive time points
 * before it reaches a record. The test data uses this documented shape. */
int32_t *vmover(delta_state *d,int32_t *at,uint8_t projection)
{
 int32_t base=EVV_AT(delta_vars *,d->vars)->fence_base;
 for(int steps=0;steps<16;++steps) {
  int32_t next=at[base+projection]&~3;
  if(!next||!(*EVV_AT(const int32_t *,next)&2))return at;
  at=EVV_AT(int32_t *,next);
 }
 return at;
}
typedef int32_t (*rule_fn)(void *,int32_t,int32_t,int32_t,int32_t);
#define DECLARE(tag) \
 extern int32_t reloq_##tag##_count_chars(void *,int32_t,int32_t,int32_t,int32_t); \
 extern int32_t reloq_##tag##_count_cumulative_chars(void *,int32_t,int32_t,int32_t,int32_t); \
 extern int32_t reloq_##tag##_count_sylls(void *,int32_t,int32_t,int32_t,int32_t)
DECLARE(dede61);DECLARE(enus61);DECLARE(engb61);DECLARE(eses61);DECLARE(esmx61);
DECLARE(fifi);DECLARE(frca61);DECLARE(frfr61);DECLARE(itit61);DECLARE(jajp61);
DECLARE(ptbr);DECLARE(zhcn61);DECLARE(kokr61);
#undef DECLARE
#define ENTRY(tag) {#tag,{reloq_##tag##_count_chars,reloq_##tag##_count_cumulative_chars,reloq_##tag##_count_sylls}}
static const struct {const char *name;rule_fn rules[3];} languages[]={
 ENTRY(dede61),ENTRY(enus61),ENTRY(engb61),ENTRY(eses61),ENTRY(esmx61),ENTRY(fifi),
 ENTRY(frca61),ENTRY(frfr61),ENTRY(itit61),ENTRY(jajp61),ENTRY(ptbr),ENTRY(zhcn61),ENTRY(kokr61)
};
#undef ENTRY
#define CHECK(condition) do { \
 if(!(condition)){fprintf(stderr,"projection check failed at line %d\n",__LINE__);return 1;} \
} while(0)

static int32_t bref(int n){return 2048+n*128;}
static int32_t cref(int n){return 4096+n*16;}
static int32_t sref(int n){return 5000+n*16;}
static void build_graph(void)
{
 for(int i=0;i<9;++i) {
  int32_t *boundary=EVV_AT(int32_t *,bref(i));boundary[0]=2;
  if(i<8) {
   int32_t *character=EVV_AT(int32_t *,cref(i));
   character[0]=0;character[1]=bref(i+1);
   if(i%2==0) {
    int32_t *syllable=EVV_AT(int32_t *,sref(i/2));
    syllable[0]=0;syllable[1]=bref(i+2);
   }
   for(int base=0;base<=15;base+=15) {
    boundary[base+1]=cref(i)|1;
    boundary[base+7]=i%2==0?sref(i/2)|1:bref(i+1);
   }
  }
 }
}
int main(void)
{
 delta_state *state=(delta_state *)(memory+64);
 delta_vars *vars=(delta_vars *)(memory+16000);
 delta_loc *cells=(delta_loc *)(memory+8192);
 const int32_t p1=8192,p2=8192+(int32_t)sizeof *cells,p3=8192+2*(int32_t)sizeof *cells;
 static const int16_t seeds[]={INT16_MIN,-1,0,1,INT16_MAX};
 state->vars=16000;vars->fence_count=3;vars->testing=1;
 vars->scan_ptr=1234;vars->scan_field=7;vars->scan_rev=1;
 build_graph();size_t checks=0;
 for(int base=0;base<=15;base+=15) {
 vars->fence_base=base;
 for(size_t language=0;language<sizeof languages/sizeof *languages;++language)
  for(int start=0;start<=8;++start)for(int end=start;end<=8;++end)
   for(int kind=0;kind<3;++kind)for(size_t n=0;n<sizeof seeds/sizeof *seeds;++n) {
    cells[0]=(delta_loc){DK_SYNC,0,bref(start)};cells[1]=(delta_loc){DK_SYNC,0,bref(end)};
    cells[2]=(delta_loc){DK_SHORT2,seeds[n],0x12345678};
    uint16_t expected=(uint16_t)(kind==2?(((end+1)&~1)-((start+1)&~1))/2:end-start);
    if(kind==1)expected=(uint16_t)(expected+(uint16_t)seeds[n]);
    int32_t status=languages[language].rules[kind](state,0,p1,p2,p3);
    if(status||(uint16_t)cells[2].field!=expected||cells[2].value!=0x12345678) {
     fprintf(stderr,"projection %s kind=%d range=%d..%d seed=%d: got=%u expected=%u status=%d\n",
      languages[language].name,kind,start,end,seeds[n],(unsigned)(uint16_t)cells[2].field,(unsigned)expected,status);
     return 1;
    }
    CHECK(vars->fence_count==3&&vars->testing==1&&vars->scan_ptr==1234&&vars->scan_field==7&&vars->scan_rev==1);
    ++checks;
   }
 for(size_t language=0;language<sizeof languages/sizeof *languages;++language) {
  cells[0]=(delta_loc){DK_SYNC,0,bref(0)};cells[1]=(delta_loc){DK_SYNC,0,bref(8)};
  cells[2]=(delta_loc){DK_LONG,99,-3};
  CHECK(languages[language].rules[1](state,0,p1,p2,p3)==0);
  CHECK(cells[2].kind==DK_LONG&&cells[2].field==5&&cells[2].value==-3);
  cells[2]=(delta_loc){5,3,0x12345678};
  CHECK(languages[language].rules[1](state,0,p1,p2,p3)==0);
  CHECK(cells[2].kind==5&&cells[2].field==1&&cells[2].value==0x12345678);
  checks+=2;
 }
 /* The legacy cumulative/syllable rules refuse a nonempty span without a
  * first projection. The outer character-count rule retains its zero. */
 for(int tagged=0;tagged<=1;++tagged) {
  int32_t *last=EVV_AT(int32_t *,bref(8));last[base+1]=tagged;last[base+7]=tagged;
  for(size_t language=2;language<sizeof languages/sizeof *languages;++language) {
   cells[0]=(delta_loc){DK_SYNC,0,bref(8)};cells[1]=(delta_loc){DK_SYNC,0,bref(0)};
   for(int kind=1;kind<=2;++kind) {
    cells[2]=(delta_loc){DK_SHORT2,19,0x12345678};
    int status=languages[language].rules[kind](state,0,p1,p2,p3);
    CHECK(status==(tagged?0:94));
    CHECK(cells[2].field==(tagged&&kind==2?0:19)&&cells[2].value==0x12345678);
   }
   cells[2]=(delta_loc){5,3,0x12345678};
   CHECK(languages[language].rules[1](state,0,p1,p2,p3)==(tagged?0:94));
   CHECK(cells[2].kind==5&&cells[2].field==(tagged?-7:-1)&&cells[2].value==0x12345678);
   cells[2]=(delta_loc){DK_SHORT2,19,0x12345678};
   CHECK(languages[language].rules[0](state,0,p1,p2,p3)==0&&cells[2].field==0);
   checks+=4;
   cells[1]=(delta_loc){DK_SYNC,0,bref(8)};
   cells[2]=(delta_loc){DK_SHORT2,19,0x12345678};
   CHECK(languages[language].rules[1](state,0,p1,p2,p3)==0&&cells[2].field==19);
   cells[2].field=19;
   CHECK(languages[language].rules[2](state,0,p1,p2,p3)==0&&cells[2].field==0);
   checks+=2;
  }
  /* The already-migrated German and US English readers keep their existing
   * handling of this unusual span during this migration. */
  for(size_t language=0;language<2;++language) {
   cells[0]=(delta_loc){DK_SYNC,0,bref(8)};cells[1]=(delta_loc){DK_SYNC,0,bref(0)};
   cells[2]=(delta_loc){DK_SHORT2,19,0x12345678};
   CHECK(languages[language].rules[1](state,0,p1,p2,p3)==0&&cells[2].field==19);
   cells[2].field=19;
   CHECK(languages[language].rules[2](state,0,p1,p2,p3)==0&&cells[2].field==0);
   checks+=2;
  }
 }
 }
 vars->error_thrown=1;cells[2].field=17;
 CHECK(languages[0].rules[0](state,0,p1,p2,p3)==94&&cells[2].field==17);
 vars->error_thrown=0;
 CHECK(languages[0].rules[0](state,0,0,p2,p3)==94&&cells[2].field==17);
 checks+=2;
 printf("Character and syllable paths: %zu language, range and overflow checks passed\n",checks);
 return 0;
}
