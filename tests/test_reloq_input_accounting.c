/* Exercise the language adapters for normalized and original-input counts. */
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
{(void)d;(void)out;(void)in;(void)kind;return 1;}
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
/* Model the record layer's possible search outcomes. Each helper also moves
 * the read cursor so the caller's save/restore contract is tested. */
static int failed_step,complete,original_index;
static void move_cursor(delta_state *d)
{
 delta_vars *v=EVV_AT(delta_vars *,d->vars);
 d->lpta.node=901;v->scan_ptr=902;v->scan_field=3;v->scan_rev=1;v->scan_held=1;
}
int setscan_r(delta_state *d,uint8_t field)
{(void)field;move_cursor(d);return failed_step==1;}
int test_ptr(delta_state *d)
{move_cursor(d);return !complete;}
int lpta_tstctxtr(delta_state *d,uint8_t field)
{(void)field;move_cursor(d);return failed_step==2;}
int lpta_tstmover(delta_state *d,uint8_t field)
{(void)field;move_cursor(d);return failed_step==2;}
int setscan_l(delta_state *d,uint8_t field)
{(void)field;move_cursor(d);return failed_step==3;}
int savetok(delta_state *d,delta_loc *out)
{move_cursor(d);if(failed_step==4)return 1;out->value=original_index;return 0;}
int advance_tok(delta_state *d)
{move_cursor(d);return failed_step==5;}

typedef int32_t (*normalized_fn)(void *,int32_t);
typedef int32_t (*unnormalized_fn)(void *,int32_t,int32_t,int32_t);
typedef int32_t (*total_fn)(void *,int32_t,int32_t);
#define DECLARE(tag) \
 extern int32_t reloq_##tag##_count_normalized_inp(void *,int32_t); \
 extern int32_t reloq_##tag##_count_unnormalized_inp(void *,int32_t,int32_t,int32_t); \
 extern int32_t reloq_##tag##_count_input(void *,int32_t,int32_t)
DECLARE(dede61);DECLARE(enus61);DECLARE(engb61);DECLARE(eses61);DECLARE(esmx61);
DECLARE(fifi);DECLARE(frca61);DECLARE(frfr61);DECLARE(itit61);DECLARE(jajp61);
DECLARE(ptbr);DECLARE(zhcn61);DECLARE(kokr61);
#undef DECLARE
#define ENTRY(tag,a,b,c,d) {#tag,reloq_##tag##_count_normalized_inp,reloq_##tag##_count_unnormalized_inp,reloq_##tag##_count_input,a,b,c,d}
static const struct language {
 const char *name;normalized_fn normalized;unnormalized_fn unnormalized;total_fn total;
 unsigned end,through,input,count;
} languages[]={
 ENTRY(dede61,1252,1260,1200,1212),ENTRY(enus61,1348,1356,1296,1308),
 ENTRY(engb61,1348,1356,1296,1308),ENTRY(eses61,1252,1260,1200,1212),
 ENTRY(esmx61,1252,1260,1200,1212),ENTRY(fifi,1252,1260,1200,1212),
 ENTRY(frca61,1348,1356,1296,1308),ENTRY(frfr61,1348,1356,1296,1308),
 ENTRY(itit61,1260,1268,1210,1222),ENTRY(jajp61,1264,1272,1212,1224),
 ENTRY(ptbr,1252,1260,1200,1212),ENTRY(zhcn61,1268,1276,1216,1228),
 ENTRY(kokr61,1268,1276,1216,1228)
};
#undef ENTRY
#define CHECK(condition) do { \
 if(!(condition)){fprintf(stderr,"accounting check failed at line %d\n",__LINE__);return 1;} \
} while(0)
static int32_t bref(int n){return 2048+n*128;}
static int32_t cref(int n){return 4096+n*16;}
static void build_graph(void)
{
 for(int i=0;i<9;++i) {
  int32_t *boundary=EVV_AT(int32_t *,bref(i));boundary[0]=2;
  if(i<8) {
   int32_t *character=EVV_AT(int32_t *,cref(i));
   character[0]=0;character[1]=bref(i+1);
   for(int base=0;base<=15;base+=15)boundary[base+1]=cref(i)|1;
  }
 }
}
static void put32(unsigned char *fields,unsigned off,int32_t value)
{memcpy(fields+off,&value,4);}
static void put16(unsigned char *fields,unsigned off,int16_t value)
{memcpy(fields+off,&value,2);}
static int32_t get32(const unsigned char *fields,unsigned off)
{int32_t value;memcpy(&value,fields+off,4);return value;}
static int16_t get16(const unsigned char *fields,unsigned off)
{int16_t value;memcpy(&value,fields+off,2);return value;}
int main(void)
{
 delta_state *state=(delta_state *)(memory+64);
 delta_vars *vars=(delta_vars *)(memory+16000);
 delta_loc *cells=(delta_loc *)(memory+8192);
 const int32_t position=8192,output=8192+(int32_t)sizeof *cells;
 unsigned char *fields=(unsigned char *)state+DG_BASE;
 static const int16_t seeds[]={INT16_MIN,-1,0,1,INT16_MAX};
 state->vars=16000;vars->fence_count=3;vars->testing=1;
 vars->scan_ptr=1234;vars->scan_field=7;vars->scan_rev=1;vars->scan_held=0;
 state->lpta.node=123;state->lpta.offset=9;state->lpta.flags=4;
 delta_tpos left=state->lpta;
 build_graph();size_t checks=0;
 for(int base=0;base<=15;base+=15) {
  vars->fence_base=base;
  for(size_t n=0;n<sizeof languages/sizeof *languages;++n) {
   const struct language *l=&languages[n];
   for(int start=0;start<=8;++start)for(int end=start;end<=8;++end)
    for(size_t s=0;s<sizeof seeds/sizeof *seeds;++s) {
     put32(fields,l->through,bref(start));put32(fields,l->end,bref(end));
     put16(fields,l->count,seeds[s]);
     CHECK(l->normalized(state,0)==0);
     CHECK(get32(fields,l->through)==bref(end));
     CHECK((uint16_t)get16(fields,l->count)==(uint16_t)(seeds[s]+end-start));
     ++checks;
    }
   /* The selected start has no character projection: the old cumulative
    * reader leaves the count alone but still advances the normalized cursor. */
   put32(fields,l->through,bref(8));put32(fields,l->end,bref(0));put16(fields,l->count,23);
   CHECK(l->normalized(state,0)==0&&get16(fields,l->count)==23&&get32(fields,l->through)==bref(0));++checks;
   cells[0]=(delta_loc){DK_SYNC,0,bref(1)};
   for(int partial=0;partial<=1;++partial)for(int failure=0;failure<=5;++failure)
    for(size_t s=0;s<sizeof seeds/sizeof *seeds;++s) {
     put16(fields,l->count,(int16_t)partial);put16(fields,l->input,17);
     cells[1]=(delta_loc){DK_SHORT2,seeds[s],0x12345678};
     failed_step=failure;complete=0;original_index=4;
     int token_was_saved=failure<=1||failure==5;
     uint16_t expected=17;
     if(partial)expected=(uint16_t)(expected-(token_was_saved?4:0)+(uint16_t)seeds[s]);
     else if(failure<=1)expected=(uint16_t)(expected-4);
     CHECK(l->unnormalized(state,0,position,output)==0);
     if((uint16_t)cells[1].field!=expected) {
      fprintf(stderr,"%s partial=%d step=%d seed=%d got=%d expected=%d\n",l->name,partial,failure,seeds[s],cells[1].field,(int16_t)expected);return 1;
     }
     CHECK(cells[1].value==0x12345678);++checks;
    }
   failed_step=0;complete=1;cells[1]=(delta_loc){DK_SHORT2,-8,0x12345678};
   CHECK(l->unnormalized(state,0,position,output)==0&&cells[1].field==-8);++checks;
   /* Three new characters plus a previous count of two. In the unfinished
    * path, 17 input chars minus original index 4 leaves 13 further chars. */
   for(complete=0;complete<=1;++complete) {
    put32(fields,l->through,bref(1));put32(fields,l->end,bref(4));
    put16(fields,l->count,2);put16(fields,l->input,17);
    cells[1]=(delta_loc){DK_SHORT2,99,0x12345678};
    CHECK(l->total(state,0,output)==0);
    CHECK(get16(fields,l->count)==5&&get32(fields,l->through)==bref(4));
    CHECK(cells[1].field==(complete?5:18)&&cells[1].value==0x12345678);++checks;
   }
   CHECK(!memcmp(&state->lpta,&left,sizeof left));
   CHECK(vars->fence_count==3&&vars->testing==1&&vars->scan_ptr==1234&&vars->scan_field==7&&vars->scan_rev==1&&vars->scan_held==0);
  }
 }
 vars->error_thrown=1;cells[1].field=17;
 CHECK(languages[0].normalized(state,0)==94);
 CHECK(languages[0].unnormalized(state,0,position,output)==94&&cells[1].field==17);
 CHECK(languages[0].total(state,0,output)==94&&cells[1].field==17);
 printf("Input accounting: %zu language, range and search-outcome checks passed\n",checks+3);
 return 0;
}
