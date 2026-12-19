#include "reloq_unicode.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../src/reloq_repeat_rules.h"

static void check(int lang,const char *s,int bits,int context,int spelling,int changed)
{
    size_t n=strlen(s),len=0,base_len=0,*map=NULL,*original_map=NULL;
    unsigned char *out=NULL,*base=NULL,*modes=malloc(n+1);
    memset(modes,spelling,n);
    assert(!reloq_unicode_admit_language((const unsigned char *)s,n,modes,lang,1,
                                         &base,&base_len,&original_map));
    assert(!reloq_unicode_admit_repeats((const unsigned char *)s,n,modes,lang,1,0,
           repeat_options(bits,context),&out,&len,&map));
    for(size_t p=0;p<n;++p)assert(map[p]<=map[p+1]);
    assert(map[n]==len);
    if(changed) {
        if(!strstr((char *)out," 2 ")){fprintf(stderr,"%x: %s => %s\n",lang,s,out);abort();}
    } else {
        assert(len==base_len&&!memcmp(base,out,len));
        assert(!memcmp(map,original_map,(n+1)*sizeof *map));
    }
    free(base);free(original_map);free(modes);free(out);free(map);
}
int main(void)
{
    const int languages[]={0x10000,0x10001,0x20000,0x20001,0x30000,0x30001,
        0x40000,0x50000,0x60000,0x60001,0x70000,0x80000,0x90000,0xa0000,0x120000,0x130000};
    for(size_t i=0;i<sizeof languages/sizeof *languages;++i) {
        int l=languages[i];
        check(l,"Text,, Test... Wirklich??? Ja!!! 42!!",3,0,0,0);
        check(l,"Text … … — — ―― 。。 、、 ？？ ！！ ，， ：： ；； ‼‼",3,0,0,0);
        check(l,"https://example.org/a//b",3,0,0,0);
        check(l,"aabb 1122",3,0,0,0);
        check(l,"Text ** Test",1,1,0,1);
        check(l,"Test !!Test",1,0,0,0);
        check(l,"Test...Test",1,0,0,0);
        if(l!=0x80000)check(l,"Test (,,) Test",1,0,0,1);
        if(l!=0x80000&&(l>>16)!=6)check(l,"Test!!Test",1,0,0,1);
        check(l,"Text ** Test",2,0,0,0);
        check(l,"Text 😀😀 Test",2,1,0,1);
        check(l,",,",1,1,0,0);
        check(l,",,",1,0,1,0);
        check(l,",,",0,0,0,0);
        check(l," \t, , ",1,0,0,1);
    }
    check(0x40000,"Text (,,) und Ende",1,0,0,1);
    check(0x40000,"Text ,, und Ende",1,0,0,0);
    check(0x40000,"Text •• Ende",1,0,0,0);
    check(0x40000,"*\n*",1,0,0,0);
    check(0x40000,"`ts2 ** 😀😀 `ts0 Test",3,0,0,0);
    check(0x40000,"`[.1a**] !!",3,0,0,0);
    check(0x10000,"👩🏽‍💻👩🏻‍💻",3,0,0,0);
    check(0x10000,"Text ❤︎❤︎",3,0,0,0);
    check(0x10000,"Text ❤️❤️",2,0,0,1);
    check(0x10000,"🇩🇪🇩🇪",2,0,0,1);
    check(0x10000,"1️⃣1️⃣",2,0,0,1);
    puts("Native repeat counts, contexts and source offsets passed for 16 dialects");
    return 0;
}
