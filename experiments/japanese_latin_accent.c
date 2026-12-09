/* Independently written experimental ECI accent-marker transport. */
#include "japanese_latin_accent.h"
#include <stdint.h>
#include <string.h>

static int phone_character(unsigned char c)
{
    return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||
        (c>='0'&&c<='9')||c=='\''||c=='?'||c=='@'||c=='-';
}

int reloq_japanese_latin_accent(const char *input,size_t length,
                                size_t syllable,char *output,
                                size_t capacity,size_t *written)
{
    if(written)*written=0;
    if(!input||!output||!written||length<6||input[0]!='`'||input[1]!='['||
       input[length-1]!=']')return 0;
    size_t i=2,count=0;
    while(i<length-1) {
        if(i+2>=length-1||input[i]!='.'||input[i+1]<'0'||input[i+1]>'2')return 0;
        i+=2;size_t first=i;
        while(i<length-1&&input[i]!='.') {
            if(!phone_character((unsigned char)input[i]))return 0;
            ++i;
        }
        if(i==first)return 0;
        ++count;
    }
    if(!count||(syllable!=SIZE_MAX&&syllable>=count))return 0;
    if(capacity<=length)return -1;
    memmove(output,input,length);
    output[length]=0;
    size_t ordinal=0;
    for(i=2;i<length-1;++i)if(output[i]=='.') {
        if(ordinal==syllable)output[i+1]='1';
        else if(output[i+1]=='1')output[i+1]='0';
        ++ordinal;
        ++i;
    }
    *written=length;
    return 1;
}
