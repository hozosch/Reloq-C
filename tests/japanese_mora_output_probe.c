/* Compare the new output writer to the unmodified release writer.
 * Only this test executable links the release utility and data. */
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "reloq_japanese_mora_output.h"

int32_t ju_WriteRomajiStrBuf(uint8_t code, uint8_t *out);

static void compare(const char *prefix, const uint8_t *codes, size_t count, size_t accent)
{
    uint8_t expected[64], actual[64];
    assert(strlen(prefix)+3*count+2 <= sizeof actual);
    strcpy((char *)expected,prefix);
    strcpy((char *)actual,prefix);
    for(size_t i=0;i<=count;++i) {
        if(i && i==accent)strcat((char *)expected,"'");
        if(i<count && !ju_WriteRomajiStrBuf(codes[i],expected))break;
    }
    jp_append_reading(actual,codes,count,accent);
    if(strcmp((const char *)expected,(const char *)actual)) {
        fprintf(stderr,"Japanese output mismatch after '%s', accent %zu, codes:",prefix,accent);
        for(size_t i=0;i<count;++i)fprintf(stderr," %02x",codes[i]);
        fputc('\n',stderr);
        assert(0);
    }
}

int main(void)
{
    const char *heads[]={""," index ","ka","a'","N","N'","Q","Q'"};
    unsigned pairs=0;
    for(unsigned a=0;a<256;++a)for(unsigned b=0;b<256;++b) {
        const uint8_t codes[]={(uint8_t)a,(uint8_t)b};
        for(unsigned lead=0;lead<sizeof heads/sizeof *heads;++lead)
            for(unsigned accent=0;accent<=2;++accent) {
                compare(heads[lead],codes,2,accent);
                ++pairs;
            }
    }
    /* A long vowel, a geminated onset, the nasal and a terminator. */
    const uint8_t chain[]={0x08,0xf0,0xfd,0x29,0xfe,0x12,0xff,0x00};
    for(size_t n=0;n<=sizeof chain;++n)
        for(size_t where=0;where<=n+1;++where)
            compare("index ",chain,n,where);
    printf("Japanese mora output: %u pairs with context and accent matched\n",pairs);
    return 0;
}
