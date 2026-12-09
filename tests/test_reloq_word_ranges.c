/* Exercise the actual language adapters with modeled word and character paths. */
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
void forceErrorBacktrack(delta_state *d){(void)d;abort();}
void *TFLDS(void *p){return (unsigned char *)p+8;}
int32_t vgetsc(delta_state *d,int32_t back,int32_t context,int32_t at,uint8_t field)
{
 (void)d;if(back!=1||context!=0)abort();
 return EVV_AT(const int32_t *,at)[3+field]&~3;
}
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
static int fail_left,fail_advance,fail_right,expected_field,wrong_field;
static int32_t context_end;
#define LEFT_HOLDER 10000
#define RIGHT_HOLDER 10400
#define LEFT_SYNC 10800
#define RIGHT_SYNC 11200
#define LEFT_WORD 11600
#define RIGHT_WORD 11800
int setscan_r(delta_state *d,uint8_t field)
{
 delta_vars *v=EVV_AT(delta_vars *,d->vars);v->scan_field=field;v->scan_ptr=LEFT_HOLDER;
 v->scan_rev=1;v->scan_held=1;d->lpta.node=901;
 if(field==1)return 0;
 if(field!=expected_field)wrong_field=1;
 return fail_left;
}
int setscan_l(delta_state *d,uint8_t field)
{
 delta_vars *v=EVV_AT(delta_vars *,d->vars);v->scan_field=field;v->scan_ptr=RIGHT_HOLDER;
 v->scan_rev=0;v->scan_held=1;d->lpta.node=902;
 if(field!=expected_field)wrong_field=1;
 return fail_right;
}
int advance_tok(delta_state *d){(void)d;return fail_advance;}
int test_ptr(delta_state *d){(void)d;return 0;}
int lpta_tstctxtr(delta_state *d,uint8_t f){(void)d;(void)f;return 1;}
int lpta_tstmover(delta_state *d,uint8_t f){(void)d;(void)f;return 1;}
int savetok(delta_state *d,delta_loc *p){(void)d;(void)p;return 1;}
void lpta_ctxtr(delta_state *d,uint8_t f){(void)f;d->lpta.node=context_end;}

typedef int32_t (*single_fn)(void *,int32_t,int32_t,int32_t,int32_t,int32_t);
typedef int32_t (*range_fn)(void *,int32_t,int32_t,int32_t,int32_t);
#define DECLARE(tag) \
 extern int32_t reloq_##tag##_single_chars_count_inp(void *,int32_t,int32_t,int32_t,int32_t,int32_t); \
 extern int32_t reloq_##tag##_num_words_in_range(void *,int32_t,int32_t,int32_t,int32_t); \
 extern int32_t reloq_##tag##_num_tokens_in_range(void *,int32_t,int32_t,int32_t,int32_t)
DECLARE(dede61);DECLARE(enus61);DECLARE(engb61);DECLARE(eses61);DECLARE(esmx61);
DECLARE(fifi);DECLARE(frca61);DECLARE(frfr61);DECLARE(itit61);DECLARE(jajp61);
DECLARE(ptbr);DECLARE(zhcn61);DECLARE(kokr61);
#undef DECLARE
#define ENTRY(tag,a,b,c,d,e) {#tag,reloq_##tag##_single_chars_count_inp,reloq_##tag##_num_words_in_range,reloq_##tag##_num_tokens_in_range,a,b,c,d,e}
/* Chinese keeps its separate syllable-counting token rule for now. */
#define ENTRY_NO_TOKEN(tag,a,b,c,d,e) {#tag,reloq_##tag##_single_chars_count_inp,reloq_##tag##_num_words_in_range,NULL,a,b,c,d,e}
static const struct language {
 const char *name;single_fn single;range_fn words,tokens;
 unsigned through,count,ordinary,mode,word_field;
} languages[]={
 ENTRY(dede61,1260,1212,3358,3382,4),ENTRY(enus61,1356,1308,3450,3474,4),
 ENTRY(engb61,1356,1308,3450,3474,4),ENTRY(eses61,1260,1212,3362,3386,2),
 ENTRY(esmx61,1260,1212,3362,3386,2),ENTRY(fifi,1260,1212,3346,3370,4),
 ENTRY(frca61,1356,1308,3462,3486,4),ENTRY(frfr61,1356,1308,3462,3486,4),
 ENTRY(itit61,1268,1222,3362,3386,4),ENTRY(jajp61,1272,1224,3370,3394,4),
 ENTRY(ptbr,1260,1212,3354,3378,2),ENTRY_NO_TOKEN(zhcn61,1276,1228,3374,3398,4),
 ENTRY(kokr61,1276,1228,3398,3422,4)
};
#undef ENTRY
#undef ENTRY_NO_TOKEN
#define CHECK(condition) do { \
 if(!(condition)){fprintf(stderr,"word range check failed at line %d\n",__LINE__);return 1;} \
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
 for(int field=2;field<=4;field+=2) {
  EVV_AT(int32_t *,LEFT_HOLDER)[3+field]=LEFT_SYNC|1;
  EVV_AT(int32_t *,RIGHT_HOLDER)[3+field]=RIGHT_SYNC|1;
  EVV_AT(int32_t *,LEFT_SYNC)[0]=2;EVV_AT(int32_t *,RIGHT_SYNC)[0]=2;
  EVV_AT(int32_t *,LEFT_SYNC)[3+field]=LEFT_WORD|1;
  EVV_AT(int32_t *,RIGHT_SYNC)[3+field]=RIGHT_WORD|1;
 }
}
static void put32(unsigned char *fields,unsigned off,int32_t value)
{memcpy(fields+off,&value,4);}
static void put16(unsigned char *fields,unsigned off,int16_t value)
{memcpy(fields+off,&value,2);}
static void ordinal(int ref,uint16_t value)
{memcpy(memory+ref+8,&value,2);}
static int expected_words(uint16_t first,uint16_t last)
{
 uint16_t wrapped=(uint16_t)((uint32_t)last-(uint32_t)first+1u);
 return wrapped>0&&wrapped<0x8000?wrapped:0;
}
int main(void)
{
 delta_state *state=(delta_state *)(memory+64);
 delta_vars *vars=(delta_vars *)(memory+16000);
 delta_loc *cells=(delta_loc *)(memory+8192);
 const int32_t first=8192,last=8192+(int32_t)sizeof *cells;
 const int32_t before=8192+2*(int32_t)sizeof *cells,after=8192+3*(int32_t)sizeof *cells;
 unsigned char *fields=(unsigned char *)state+DG_BASE;
 static const uint16_t indices[]={0,1,2,32767,32768,65535};
 static const int16_t seeds[]={INT16_MIN,-1,0,1,INT16_MAX};
 state->vars=16000;vars->fence_count=3;vars->testing=1;
 vars->scan_ptr=1234;vars->scan_field=7;vars->scan_rev=1;vars->scan_held=0;
 state->lpta.node=123;state->lpta.offset=9;state->lpta.flags=4;delta_tpos left=state->lpta;
 build_graph();size_t checks=0;
 for(size_t n=0;n<sizeof languages/sizeof *languages;++n) {
  const struct language *l=&languages[n];expected_field=(int)l->word_field;
  cells[0]=(delta_loc){DK_SYNC,0,bref(2)};cells[1]=(delta_loc){DK_SYNC,0,bref(4)};
  for(size_t a=0;a<sizeof indices/sizeof *indices;++a)for(size_t b=0;b<sizeof indices/sizeof *indices;++b)
   for(int mode=0;mode<=1;++mode)for(size_t s=0;s<sizeof seeds/sizeof *seeds;++s) {
    ordinal(LEFT_WORD,indices[a]);ordinal(RIGHT_WORD,indices[b]);
    put16(fields,l->ordinary,7);put16(fields,l->mode,(int16_t)(mode?8:7));
    cells[2]=(delta_loc){DK_SHORT2,seeds[s],0x12345678};
    CHECK(l->words(state,0,first,last,before)==0);
    CHECK(cells[2].field==expected_words(indices[a],indices[b])&&cells[2].value==0x12345678);++checks;
    if(l->tokens) {
     cells[2].field=seeds[s];
     CHECK(l->tokens(state,0,first,last,before)==0);
     CHECK(cells[2].field==(mode?expected_words(indices[a],indices[b]):seeds[s]));++checks;
    }
   }
  /* Failed scans and missing links leave the corresponding ordinal at zero. */
  ordinal(LEFT_WORD,2);ordinal(RIGHT_WORD,5);put16(fields,l->ordinary,7);put16(fields,l->mode,8);
  for(int failure=0;failure<6;++failure) {
   fail_left=failure==1;fail_advance=failure==2;fail_right=failure==3;
   EVV_AT(int32_t *,RIGHT_SYNC)[3+expected_field]=failure==4?0:RIGHT_WORD|1;
   EVV_AT(int32_t *,LEFT_SYNC)[3+expected_field]=failure==5?0:LEFT_WORD|1;
   cells[2]=(delta_loc){DK_SHORT2,19,0x12345678};
   CHECK(l->words(state,0,first,last,before)==0);
   CHECK(cells[2].field==expected_words(failure==1||failure==2||failure==5?0:2,failure==3||failure==4?0:5));++checks;
  }
  fail_left=fail_advance=fail_right=0;
  EVV_AT(int32_t *,RIGHT_SYNC)[3+expected_field]=RIGHT_WORD|1;
  EVV_AT(int32_t *,LEFT_SYNC)[3+expected_field]=LEFT_WORD|1;
  /* Single-character input counts preserve prior normalized characters and
   * return the number of characters to the end of the current context. */
  for(int base=0;base<=15;base+=15) {
   vars->fence_base=base;put32(fields,l->through,bref(0));put16(fields,l->count,1);
   context_end=bref(6);cells[2]=(delta_loc){DK_SHORT2,11,0x12345678};cells[3]=(delta_loc){DK_SHORT2,12,0x23456789};
   CHECK(l->single(state,0,first,last,before,after)==0);
   CHECK(cells[2].field==3&&cells[3].field==4&&cells[2].value==0x12345678&&cells[3].value==0x23456789);++checks;
   cells[2].field=11;
   CHECK(l->single(state,0,first,last,before,before)==0&&cells[2].field==4);++checks;
  }
  CHECK(wrong_field==0);
  CHECK(!memcmp(&state->lpta,&left,sizeof left));
  CHECK(vars->fence_count==3&&vars->testing==1&&vars->scan_ptr==1234&&vars->scan_field==7&&vars->scan_rev==1&&vars->scan_held==0);
 }
 vars->error_thrown=1;cells[2].field=17;
 CHECK(languages[0].words(state,0,first,last,before)==94&&cells[2].field==17);
 CHECK(languages[0].tokens(state,0,first,last,before)==94&&cells[2].field==17);
 CHECK(languages[0].single(state,0,first,last,before,after)==94&&cells[2].field==17);
 printf("Word and single-character ranges: %zu adapter, mode and boundary checks passed\n",checks+3);
 return 0;
}
