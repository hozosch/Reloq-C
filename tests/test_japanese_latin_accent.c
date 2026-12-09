#include "japanese_latin_accent.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if(!(x)) { fprintf(stderr,"accent check failed: %d\n",__LINE__);return 1; } } while(0)
int main(void)
{
    const char *input="`[.0ka.0ki.1ku.0ke]";
    char out[128];size_t n=999;
    CHECK(reloq_japanese_latin_accent(input,strlen(input),1,out,sizeof out,&n)==1);
    CHECK(n==strlen(input) && !strcmp(out,"`[.0ka.1ki.0ku.0ke]"));
    CHECK(reloq_japanese_latin_accent(out,n,0,out,sizeof out,&n)==1);
    CHECK(!strcmp(out,"`[.1ka.0ki.0ku.0ke]"));
    CHECK(reloq_japanese_latin_accent(out,n,SIZE_MAX,out,sizeof out,&n)==1);
    CHECK(!strcmp(out,"`[.0ka.0ki.0ku.0ke]"));
    const char *secondary="`[.2ka.1ki.0ku]";
    CHECK(reloq_japanese_latin_accent(secondary,strlen(secondary),2,out,sizeof out,&n)==1);
    CHECK(!strcmp(out,"`[.2ka.0ki.1ku]"));
    CHECK(reloq_japanese_latin_accent(input,strlen(input),4,out,sizeof out,&n)==0 && !n);
    CHECK(reloq_japanese_latin_accent(input,strlen(input),0,out,strlen(input),&n)==-1 && !n);
    const char *invalid[]={"", "`[.0]", "`[.9ba]", "`[.0ba] `[.0ca]", "`[.0ba`p1]", "`[.0ba"};
    for(size_t i=0;i<sizeof invalid/sizeof *invalid;++i)
        CHECK(reloq_japanese_latin_accent(invalid[i],strlen(invalid[i]),0,out,sizeof out,&n)==0 && !n);
    puts("Japanese Latin accent transport: validation, alias and bounds passed");
    return 0;
}
