/* Compile twice, once against the pinned source and once against the new
 * parser. Keep raw Shift-JIS output, including any accent and tag bytes. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "jprom.h"

void *cpp_new(uint32_t n) { return malloc(n); }
void cpp_delete(void *ptr) { free(ptr); }

static void check(const char *text, int money)
{
    uint32_t cap=4;
    char *out=calloc(1,cap+1);
    if (!out) exit(1);
    uint32_t size=(uint32_t)strlen(text);
    int status=money?mr_normalizeCurrency(NULL,text,size,&out,&cap,0):
                     mr_convertSPR(NULL,text,size,&out,&cap);
    printf("%s\t%d\t%s\n",text,status,status?"":out);
    free(out);
}

void probe_japanese_tokens(void);

int main(void)
{
    const char *special[]={"", "a","Si","N","S","*","H","Q","tte","'1","ka1.i.N",
        "ka1.tte.a",".1.2.kyo..","i'k.1ka","kya.tyu.dyu.tCa.dZe.1fyu",
        "aNaQeH","ki1.gyO.2Sya","tSig.ak.ka","\x81\x40" "1a","\x82\xa0.kyu",
        "kkkkkkkkkkkkkkkkkkkk","1.Q.S.g.1Ni","A1.N.S.i","1..sI.H.kyo"};
    for (size_t i=0; i<sizeof special/sizeof *special; ++i) check(special[i],0);
    for (unsigned n=78; n<=83; ++n) {
        char x[100]; memset(x,'a',n); x[n]='A'; x[n+1]=0; check(x,0);
    }
    const char *units[]={"ARS","CLP","COP","MXN","USD","JPY"};
    for (unsigned i=0;i<sizeof units/sizeof *units;++i) {
        char x[24];
        snprintf(x,sizeof x,"%s125",units[i]); check(x,1);
        snprintf(x,sizeof x,"12.34%s",units[i]); check(x,1);
    }
    const char alphabet[]="abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ*";
    for (const char *a=alphabet; *a; ++a)
        for (const char *b=alphabet; *b; ++b) {
            char form[8]={*a,*b,0};
            check(form,0); form[2]='H'; check(form,0);
            for (const char *c=alphabet; *c; ++c) {
                form[2]=*c; form[3]=0; check(form,0);
                form[3]='H'; check(form,0);
            }
        }
    probe_japanese_tokens();
    return ferror(stdout) ? 1 : 0;
}
