/* Check the actual case adapters against the former language pair tables. */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "delta.h"

static _Alignas(max_align_t) unsigned char memory[32000];
unsigned char *evv_arena_base=memory;
size_t evv_arena_size=sizeof memory;
__thread const delta_language *delta_lang_current;
void delta_lang_none(void){abort();}
int32_t evv_ref_checked(const void *p){if(!p)return 0;ptrdiff_t n=(const unsigned char *)p-memory;return n>=0&&(size_t)n<sizeof memory?(int32_t)n:0;}
int32_t deltaErrorThrown(delta_state *d){return EVV_AT(delta_vars *,d->vars)->error_thrown;}
void *TFLDS(void *p){return (unsigned char *)p+8;}
int32_t *vmover(delta_state *d,int32_t *at,uint8_t projection)
{(void)d;(void)projection;return at;}
int32_t vgetsc(delta_state *d,int32_t back,int32_t context,int32_t at,uint8_t field)
{(void)d;if(back||context)abort();return EVV_AT(const int32_t *,at)[field]&~3;}
static void write_name(void *record,const void *value){*(uint8_t *)record=*(const uint8_t *)value;}
static const uint16_t offsets[]={0,1,2,3};
static void (*const writers[])(void *,const void *)={write_name};
static delta_stmt table[2];
static const delta_language language={.stmtbl=table};
typedef int32_t (*rule_fn)(void *,int32_t,int32_t,int32_t);
#define DECLARE(tag) extern int32_t reloq_##tag##_convert_to_lowercase(void *,int32_t,int32_t,int32_t)
DECLARE(dede61);DECLARE(enus61);DECLARE(engb61);DECLARE(eses61);DECLARE(esmx61);
DECLARE(fifi);DECLARE(frca61);DECLARE(frfr61);DECLARE(itit61);DECLARE(jajp61);
DECLARE(ptbr);DECLARE(zhcn61);DECLARE(kokr61);
#undef DECLARE
#define ENTRY(tag) {#tag,reloq_##tag##_convert_to_lowercase}
static const struct {const char *name;rule_fn rule;} languages[]={
 ENTRY(dede61),ENTRY(enus61),ENTRY(engb61),ENTRY(eses61),ENTRY(esmx61),ENTRY(fifi),
 ENTRY(frca61),ENTRY(frfr61),ENTRY(itit61),ENTRY(jajp61),ENTRY(ptbr),ENTRY(zhcn61),ENTRY(kokr61)
};
static const uint8_t common[][2]={{6,1}, {7,2}, {8,3}, {9,4}, {10,5}, {32,11}, {33,12}, {34,13}, {35,14}, {36,15}, {37,16}, {38,17}, {39,18}, {40,19}, {41,20}, {42,21}, {43,22}, {44,23}, {45,24}, {46,25}, {47,26}, {48,27}, {49,28}, {50,29}, {51,30}, {52,31}, {102,97}, {103,98}, {104,99}, {105,100}, {106,101}, {112,107}, {113,108}, {114,109}, {115,110}, {116,111}, {122,117}, {123,118}, {124,119}, {125,120}, {126,121}, {129,127}, {130,128}, {136,131}, {137,132}, {138,133}, {139,134}, {140,135}, {142,141}, {144,143}, {146,145}, {148,147}, {150,149}, {152,151}, {154,153}, {156,155}, {158,157}};
static const uint8_t finnish[][2]={{7,1}, {8,2}, {9,3}, {10,4}, {11,5}, {12,6}, {33,13}, {34,14}, {35,15}, {36,16}, {37,17}, {38,18}, {39,19}, {40,20}, {41,21}, {42,22}, {43,23}, {44,24}, {45,25}, {46,26}, {47,27}, {48,28}, {49,29}, {50,30}, {51,31}, {52,32}, {102,97}, {103,98}, {104,99}, {105,100}, {106,101}, {112,107}, {113,108}, {114,109}, {115,110}, {116,111}, {122,117}, {123,118}, {124,119}, {125,120}, {126,121}, {129,127}, {130,128}, {136,131}, {137,132}, {138,133}, {139,134}, {140,135}, {142,141}, {144,143}, {146,145}, {148,147}, {150,149}, {152,151}, {154,153}, {156,155}, {158,157}};
#define CHECK(x) do{if(!(x)){fprintf(stderr,"case check failed at line %d\n",__LINE__);return 1;}}while(0)
static int32_t boundary(int n){return 3000+n*128;}
static int32_t record(int n){return 4000+n*32;}
static void graph(void)
{
 for(int n=0;n<3;++n){int32_t *b=EVV_AT(int32_t *,boundary(n));b[0]=2;b[1]=record(n);int32_t *r=EVV_AT(int32_t *,record(n));r[0]=0;r[1]=boundary(n+1);}
 EVV_AT(int32_t *,boundary(3))[0]=2;
}
int main(void)
{
 delta_state *state=(delta_state *)(memory+64);delta_vars *vars=(delta_vars *)(memory+16000);
 delta_owner *owner=(delta_owner *)(memory+14000);delta_loc *cells=(delta_loc *)(memory+8192);
 state->vars=16000;state->owner=14000;delta_lang_current=&language;table[1].field_offset=offsets;table[1].put=writers;table[1].length=4;
 graph();size_t checks=0;
 for(size_t l=0;l<sizeof languages/sizeof *languages;++l){
  uint8_t expected[256];for(int c=0;c<256;++c)expected[c]=(uint8_t)c;
  const uint8_t (*pairs)[2]=l==5?finnish:common;
  size_t count=l==5?sizeof finnish/sizeof *finnish:sizeof common/sizeof *common;
  for(size_t i=0;i<count;++i)expected[pairs[i][0]]=pairs[i][1];
  for(int c=0;c<256;++c)for(int mode=0;mode<3;++mode){
   uint8_t *left=TFLDS(EVV_AT(void *,record(0))),*middle=TFLDS(EVV_AT(void *,record(1))),*right=TFLDS(EVV_AT(void *,record(2)));
   memcpy(left,(uint8_t[]){42,2,77,1},4);memcpy(right,(uint8_t[]){43,2,78,1},4);
   memcpy(middle,(uint8_t[]){(uint8_t)c,mode==1?0:2,99,mode==2?0:1},4);
   cells[0]=(delta_loc){DK_SYNC,0,boundary(1)};cells[1]=(delta_loc){DK_SYNC,0,boundary(2)};
   owner->changed=0;state->unknown_3c=5;vars->unknown_11e8=7;
   int status=languages[l].rule(state,0,8192,8200);
   int wanted=mode?c:expected[c];
   if(status||middle[0]!=wanted||middle[1]!=(mode==1?0:2)||middle[2]!=99||middle[3]!=(mode==2?0:1)||
      left[0]!=42||right[0]!=43||owner->changed!=(wanted!=c)||state->unknown_3c||vars->unknown_11e8){
     fprintf(stderr,"case %s code=%d mode=%d got=%d want=%d status=%d\n",languages[l].name,c,mode,middle[0],wanted,status);return 1;
   }++checks;
  }
  /* Empty ranges do not touch input; invalid arguments and prior errors fail. */
  cells[0]=(delta_loc){DK_SYNC,0,boundary(1)};cells[1]=(delta_loc){DK_SYNC,0,boundary(1)};owner->changed=0;
  CHECK(languages[l].rule(state,0,8192,8200)==0&&owner->changed==0);
  cells[0].kind=DK_LONG;CHECK(languages[l].rule(state,0,8192,8200)==94);
  CHECK(languages[l].rule(state,0,0,8200)==94);
  vars->error_thrown=1;CHECK(languages[l].rule(state,0,8192,8200)==94);vars->error_thrown=0;
 }
 printf("Case normalization: %zu inputs, flags, spans and language checks passed\n",checks);
 return 0;
}
