/* Exercise the language adapters, including 16-bit boundaries and modes. */
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "delta.h"
static _Alignas(max_align_t) unsigned char memory[32000];
unsigned char *evv_arena_base=memory;
size_t evv_arena_size=sizeof memory;
int32_t deltaErrorThrown(delta_state *s){return EVV_AT(delta_vars *,s->vars)->error_thrown;}
typedef int32_t (*rule_fn)(void *,int32_t);
typedef int32_t (*token_fn)(void *,int32_t,int32_t);
#define DECLARE(tag) \
 extern int32_t reloq_##tag##_set_voice_param_constants(void *,int32_t); \
 extern int32_t reloq_##tag##_set_f0_wind_and_base(void *,int32_t); \
 extern int32_t reloq_##tag##_increment_output_file_number(void *,int32_t); \
 extern int32_t reloq_##tag##_init_syll_acoustic_vars(void *,int32_t); \
 extern int32_t reloq_##tag##_init_current_word_ptrs(void *,int32_t); \
 extern int32_t reloq_##tag##_init_symbolic_vars(void *,int32_t)
#define DECLARE_STREAM(tag) extern int32_t reloq_##tag##_set_syll_stream_word_ptrs(void *,int32_t)
#define DECLARE_TOKEN(tag) extern int32_t reloq_##tag##_reset_token_vars(void *,int32_t,int32_t)
DECLARE(engb61);DECLARE_STREAM(engb61);DECLARE_TOKEN(engb61);
DECLARE(eses61);DECLARE_STREAM(eses61);DECLARE_TOKEN(eses61);
DECLARE(esmx61);DECLARE_STREAM(esmx61);DECLARE_TOKEN(esmx61);
DECLARE(fifi);DECLARE_STREAM(fifi);
DECLARE(frca61);DECLARE_TOKEN(frca61);
DECLARE(frfr61);DECLARE_TOKEN(frfr61);
DECLARE(itit61);DECLARE_STREAM(itit61);
DECLARE(jajp61);DECLARE_STREAM(jajp61);DECLARE_TOKEN(jajp61);
DECLARE(ptbr);DECLARE_STREAM(ptbr);DECLARE_TOKEN(ptbr);
DECLARE(zhcn61);DECLARE_STREAM(zhcn61);DECLARE_TOKEN(zhcn61);
DECLARE(kokr61);DECLARE_STREAM(kokr61);DECLARE_TOKEN(kokr61);

struct layout {
 const char *name;rule_fn voice,pitch,file,acoustics,word,symbolic,stream;token_fn token;
 unsigned voice_at,inflection,midline,window,base,file_at,word_origin;
 unsigned sym_flag,sym_first,sym_second,sym_extra,sym_mode,sym_ordinary,sym_policy;
 unsigned stream_mode,stream_ordinary;
 unsigned first,active,carry,pending,previous,clear[11],clear_count;
};
static const struct layout languages[]={
 {"engb61",reloq_engb61_set_voice_param_constants,reloq_engb61_set_f0_wind_and_base,reloq_engb61_increment_output_file_number,reloq_engb61_init_syll_acoustic_vars,reloq_engb61_init_current_word_ptrs,reloq_engb61_init_symbolic_vars,reloq_engb61_set_syll_stream_word_ptrs,reloq_engb61_reset_token_vars,3670,3224,3232,3620,3612,2622,2144,2514,2576,2592,0,0,0,0,3462,3450,1758,1762,1766,1466,1462,{1466,1522,1550,1750,1674,1390,1642,1470,1378,1658},10},
 {"eses61",reloq_eses61_set_voice_param_constants,reloq_eses61_set_f0_wind_and_base,reloq_eses61_increment_output_file_number,reloq_eses61_init_syll_acoustic_vars,reloq_eses61_init_current_word_ptrs,reloq_eses61_init_symbolic_vars,reloq_eses61_set_syll_stream_word_ptrs,reloq_eses61_reset_token_vars,3586,3136,3144,3536,3528,2534,2048,2426,2488,2504,0,0,0,0,3374,3362,1662,1666,1670,1370,1366,{1370,1426,1454,1654,1578,1294,1546,1374,1282,1562},10},
 {"esmx61",reloq_esmx61_set_voice_param_constants,reloq_esmx61_set_f0_wind_and_base,reloq_esmx61_increment_output_file_number,reloq_esmx61_init_syll_acoustic_vars,reloq_esmx61_init_current_word_ptrs,reloq_esmx61_init_symbolic_vars,reloq_esmx61_set_syll_stream_word_ptrs,reloq_esmx61_reset_token_vars,3586,3136,3144,3536,3528,2534,2048,2426,2488,2504,0,0,0,0,3374,3362,1662,1666,1670,1370,1366,{1370,1426,1454,1654,1578,1294,1546,1374,1282,1562},10},
 {"fifi",reloq_fifi_set_voice_param_constants,reloq_fifi_set_f0_wind_and_base,reloq_fifi_increment_output_file_number,reloq_fifi_init_syll_acoustic_vars,reloq_fifi_init_current_word_ptrs,reloq_fifi_init_symbolic_vars,reloq_fifi_set_syll_stream_word_ptrs,NULL,3558,3120,3128,3508,3500,2518,2048,2410,2472,2488,0,0,0,0,3358,3346,0,0,0,0,0,{},0},
 {"frca61",reloq_frca61_set_voice_param_constants,reloq_frca61_set_f0_wind_and_base,reloq_frca61_increment_output_file_number,reloq_frca61_init_syll_acoustic_vars,reloq_frca61_init_current_word_ptrs,reloq_frca61_init_symbolic_vars,NULL,reloq_frca61_reset_token_vars,3686,3236,3244,3636,3628,2634,2148,2526,2588,2604,4128,3474,3462,2,0,0,1762,1766,1770,1466,1462,{1466,1522,1550,1754,1678,1390,1642,1470,1378,1658,1670},11},
 {"frfr61",reloq_frfr61_set_voice_param_constants,reloq_frfr61_set_f0_wind_and_base,reloq_frfr61_increment_output_file_number,reloq_frfr61_init_syll_acoustic_vars,reloq_frfr61_init_current_word_ptrs,reloq_frfr61_init_symbolic_vars,NULL,reloq_frfr61_reset_token_vars,3686,3236,3244,3636,3628,2634,2148,2526,2588,2604,4128,3474,3462,2,0,0,1762,1766,1770,1466,1462,{1466,1522,1550,1754,1678,1390,1642,1470,1378,1658,1670},11},
 {"itit61",reloq_itit61_set_voice_param_constants,reloq_itit61_set_f0_wind_and_base,reloq_itit61_increment_output_file_number,reloq_itit61_init_syll_acoustic_vars,reloq_itit61_init_current_word_ptrs,reloq_itit61_init_symbolic_vars,reloq_itit61_set_syll_stream_word_ptrs,NULL,3578,3136,3144,3528,3520,2534,2056,2426,2488,2504,0,0,0,0,3374,3362,0,0,0,0,0,{},0},
 {"jajp61",reloq_jajp61_set_voice_param_constants,reloq_jajp61_set_f0_wind_and_base,reloq_jajp61_increment_output_file_number,reloq_jajp61_init_syll_acoustic_vars,reloq_jajp61_init_current_word_ptrs,reloq_jajp61_init_symbolic_vars,reloq_jajp61_set_syll_stream_word_ptrs,reloq_jajp61_reset_token_vars,3590,3144,3152,3540,3532,2542,2064,2434,2496,2512,0,0,0,0,3382,3370,1674,1678,1682,1382,1378,{1382,1438,1466,1666,1590,1306,1558,1386,1294,1574},10},
 {"ptbr",reloq_ptbr_set_voice_param_constants,reloq_ptbr_set_f0_wind_and_base,reloq_ptbr_increment_output_file_number,reloq_ptbr_init_syll_acoustic_vars,reloq_ptbr_init_current_word_ptrs,reloq_ptbr_init_symbolic_vars,reloq_ptbr_set_syll_stream_word_ptrs,reloq_ptbr_reset_token_vars,3574,3136,3128,3524,3516,2526,2048,2418,2480,2496,0,0,0,0,3366,3354,1662,1666,1670,1370,1366,{1370,1426,1454,1654,1578,1294,1546,1374,1282,1562},10},
 {"zhcn61",reloq_zhcn61_set_voice_param_constants,reloq_zhcn61_set_f0_wind_and_base,reloq_zhcn61_increment_output_file_number,reloq_zhcn61_init_syll_acoustic_vars,reloq_zhcn61_init_current_word_ptrs,reloq_zhcn61_init_symbolic_vars,reloq_zhcn61_set_syll_stream_word_ptrs,reloq_zhcn61_reset_token_vars,3594,3148,3156,3544,3536,2546,2068,2438,2500,2516,4016,0,0,1,3386,3374,1678,1682,1686,1386,1382,{1386,1442,1470,1670,1594,1310,1562,1390,1298,1578},10},
 {"kokr61",reloq_kokr61_set_voice_param_constants,reloq_kokr61_set_f0_wind_and_base,reloq_kokr61_increment_output_file_number,reloq_kokr61_init_syll_acoustic_vars,reloq_kokr61_init_current_word_ptrs,reloq_kokr61_init_symbolic_vars,reloq_kokr61_set_syll_stream_word_ptrs,reloq_kokr61_reset_token_vars,3634,3172,3180,3584,3576,2570,2076,2462,2524,2540,0,0,0,0,3410,3398,1678,1682,1686,1386,1382,{1386,1442,1470,1670,1594,1310,1562,1390,1298,1578},10},
};
static void put16(unsigned char *p,unsigned n,int16_t v){memcpy(p+n,&v,2);}
static int16_t get16(unsigned char *p,unsigned n){int16_t v;memcpy(&v,p+n,2);return v;}
static void put32(unsigned char *p,unsigned n,int32_t v){memcpy(p+n,&v,4);}
static int32_t get32(unsigned char *p,unsigned n){int32_t v;memcpy(&v,p+n,4);return v;}
#define CHECK(x) do{if(!(x)){fprintf(stderr,"initialization %s failed at line %d\n",l->name,__LINE__);return 1;}}while(0)
static const int16_t voices[80]={
 0,65,50,92,50,30,0,0,0,69,50,92,50,30,0,0,1,81,50,100,50,30,0,50,
 1,93,50,90,22,35,0,0,0,61,50,90,30,44,18,20,1,68,50,90,45,30,3,40,
 0,56,50,93,86,47,0,0,0,69,70,92,50,34,0,0,1,89,70,95,56,35,0,40,
 0,74,50,92,50,35,0,0
};
int main(void)
{
 delta_state *state=(delta_state *)(memory+64);delta_vars *vars=(delta_vars *)(memory+16000);
 state->vars=16000;unsigned char *p=(unsigned char *)state+DG_BASE;size_t checks=0;
 for(size_t n=0;n<sizeof languages/sizeof *languages;++n){const struct layout *l=&languages[n];
  memset(p,0xa5,4600);CHECK(l->voice(state,0)==0);
  for(int i=0;i<80;++i){CHECK(get16(p,l->voice_at+4*i)==voices[i]);CHECK((uint16_t)get16(p,l->voice_at+4*i+2)==0xa5a5);++checks;}
  for(int16_t inf=0;inf<=100;inf+=25){
   put16(p,l->inflection,inf);put32(p,l->midline,1000000);
   CHECK(l->pitch(state,0)==0);CHECK(get32(p,l->window)==inf*10000);CHECK(get32(p,l->base)==1000000-inf*9000);++checks;
  }
  /* Every possible 16-bit file number is tested, including signed wrap. */
  for(unsigned value=0;value<=UINT16_MAX;++value){
   put16(p,l->file_at,(int16_t)value);CHECK(l->file(state,0)==0);
   unsigned expected=(value>=32768||(value>=1&&value<=998)||(value>=1001&&value<=1998))?(value+1)&65535:value;
   if((uint16_t)get16(p,l->file_at)!=expected){fprintf(stderr,"file %s value=%u expected=%u actual=%u\n",l->name,value,expected,(uint16_t)get16(p,l->file_at));return 1;}++checks;
  }
  put16(p,386,INT16_MIN);CHECK(l->acoustics(state,0)==0&&get16(p,362)==INT16_MIN);
  put32(p,l->word_origin,0x12345678);CHECK(l->word(state,0)==0);
  CHECK(get32(p,584)==0x12345678&&get32(p,592)==0x12345678&&get32(p,744)==0x12345678&&get32(p,752)==0x12345678);
  for(int equal=0;equal<2;++equal){
   put32(p,536,0x11223344);put16(p,l->sym_flag,9);put32(p,l->sym_first,2);put32(p,l->sym_second,3);
   if(l->sym_extra)put32(p,l->sym_extra,4);
   if(l->sym_policy==2){put16(p,l->sym_mode,1);put16(p,l->sym_ordinary,equal?1:2);}
   CHECK(l->symbolic(state,0)==0);CHECK(get16(p,l->sym_flag)==0&&get32(p,l->sym_first)==0x11223344&&get32(p,l->sym_second)==0x11223344);
   if(l->sym_extra)CHECK(get32(p,l->sym_extra)==((l->sym_policy==1||equal)?0x11223344:4));
   ++checks;
  }
  if(l->stream)for(int equal=0;equal<2;++equal){
   put16(p,l->stream_mode,1);put16(p,l->stream_ordinary,equal?1:2);put32(p,160,20);put32(p,168,21);put32(p,176,22);put32(p,184,23);
   CHECK(l->stream(state,0)==0);CHECK(get32(p,176)==(equal?22:20)&&get32(p,184)==(equal?23:21));++checks;
  }
  if(l->token){static const int16_t seeds[]={-1,0,1,2};
   for(int a=0;a<4;++a)for(int c=0;c<4;++c)for(int q=0;q<4;++q){
    memset(p,0xa5,4600);put16(p,l->first,9);put16(p,l->active,seeds[a]);put16(p,l->carry,seeds[c]);put16(p,l->pending,seeds[q]);put16(p,l->previous,99);
    CHECK(l->token(state,0,0)==0);CHECK(get16(p,l->first)==0&&get16(p,l->active)==0);
    CHECK(get16(p,l->carry)==(seeds[a]==1||(seeds[c]==1&&seeds[q]==0)));
    CHECK(get16(p,l->previous)==(seeds[q]?seeds[q]:99));
    for(unsigned i=0;i<l->clear_count;++i)CHECK(get16(p,l->clear[i])==0);
    ++checks;
   }
  }
  vars->error_thrown=1;CHECK(l->voice(state,0)==94);vars->error_thrown=0;
 }
 printf("Language initialization: %zu boundary and state checks passed\n",checks);
 return 0;
}
