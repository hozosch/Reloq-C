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
static void numbers(int language,const char *input,int mode,int threshold,const char *expected)
{
    size_t n=strlen(input),length=0,*map=NULL;
    unsigned char *out=NULL;
    struct reloq_repeat_options opts=repeat_options(0,0);
    opts.number_reading=mode;opts.digit_threshold=threshold;
    assert(!reloq_unicode_admit_repeats((const unsigned char *)input,n,NULL,language,1,0,
        opts,&out,&length,&map));
    for(size_t p=0;p<n;p++)assert(map[p]<=map[p+1]);
    assert(map[n]==length);
    if(strcmp((const char *)out,expected)){
        fprintf(stderr,"%s: got '%s', wanted '%s'\n",input,out,expected);abort();
    }
    free(map);free(out);
}
static void check_numbers(void)
{
    int de=0x40000;
    numbers(de,"12345",0,5,"12345");
    numbers(de,"1234 01234",1,5,"1234 0 1 2 3 4");
    numbers(de,"1.234.567",1,7,"1 2 3 4 5 6 7");
    numbers(de,"1.234.567",1,8,"1.234.567");
    numbers(0x10000,"1,234,567",1,5,"1 2 3 4 5 6 7");
    numbers(0x30000,"12 345",1,5,"1 2 3 4 5");
    numbers(de,"12345678901234567890",1,20,"1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0");
    numbers(de,"Bestellnummer: 123456",2,5,"Bestellnummer: 1 2 3 4 5 6");
    numbers(0x10000,"Order Number 123456",2,5,"Order Number 1 2 3 4 5 6");
    numbers(de,"123456 Leute",2,5,"123456 Leute");
    numbers(de,"PIN 123",2,20,"PIN 1 2 3");
    numbers(de,"Spin 12345",2,5,"Spin 12345");
    numbers(de,"12345 EUR",1,1,"12345 EUR");
    numbers(de,"12.345,67 €",1,1,"12.345,67 €");
    numbers(0x10000,"$12,345.67",1,1,"$12,345.67");
    numbers(de,"20261219 19.12.2026 12:34:56 2026-12-19",1,1,"20261219 19.12.2026 12:34:56 2026-12-19");
    numbers(de,"`ts1 1234 `ts0 5678 `p123 `[.12345]",1,1,"`ts1 1234 `ts0 5 6 7 8 `p123 `[.12345]");
    puts("Number modes, digit thresholds, protected values and source offsets passed");
}

int main(void)
{
    check_numbers();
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
