#include "reloq_japanese_english.h"
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if(!(x)) { \
    fprintf(stderr,"Japanese US kana check failed at %s:%d\n",__FILE__,__LINE__); \
    return 1; \
} } while(0)

static int convert(const char *word,const char *spr,const char *expected)
{
    unsigned char out[256];size_t written=0;
    return reloq_japanese_us_kana((const unsigned char *)word,strlen(word),
        (const unsigned char *)spr,strlen(spr),out,sizeof out,&written)==1 &&
        written==strlen(expected) && !memcmp(out,expected,written+1);
}

int main(void)
{
    CHECK(reloq_japanese_us_word((const unsigned char *)"windows",7));
    CHECK(reloq_japanese_us_word((const unsigned char *)"WINDOWS",7));
    CHECK(reloq_japanese_us_word((const unsigned char *)"banana",6));
    CHECK(!reloq_japanese_us_word((const unsigned char *)"kanakana",8));
    CHECK(!reloq_japanese_us_word((const unsigned char *)"nihongo",7));
    CHECK(!reloq_japanese_us_word((const unsigned char *)"nvdaz",5));
    CHECK(!reloq_japanese_us_word((const unsigned char *)"wind0ws",7));
    CHECK(convert("windows","`[.1wIn.2doz]","ウインドーズ"));
    CHECK(convert("computer","`[.0kxm.1pyu.0FR]","コンピューター"));
    CHECK(convert("zoom","`[.1zum]","ズーム"));
    CHECK(convert("google","`[.1gu.0gxl]","グーグル"));
    CHECK(convert("test","`[.1tEst]","テスト"));
    CHECK(convert("apple","`[.1A.0pxl]","アップル"));
    CHECK(convert("happy","`[.1hA.0pi]","ハッピー"));
    CHECK(convert("english","`[.1IG.0glIS]","イングリッシュ"));
    CHECK(convert("keyboard","`[.1ki.2bcrd]","キーボード"));
    CHECK(convert("special","`[.1spE.0Sxl]","スペシャル"));
    CHECK(convert("television","`[.1tEl.0X.2vI.0Zxn]","テレビジョン"));
    CHECK(convert("technology","`[.2tEk.1nal.0x.0Ji]","テクノロジー"));
    unsigned char output[4];size_t written=100;
    CHECK(reloq_japanese_us_kana((const unsigned char *)"windows",7,
        (const unsigned char *)"`[.1wIn.2doz]",13,output,sizeof output,&written)==-1);
    CHECK(written==0);
    const char *spelled="`[.1en] `[.1vi]";
    CHECK(reloq_japanese_us_kana((const unsigned char *)"NV",2,
        (const unsigned char *)spelled,strlen(spelled),output,sizeof output,&written)==0);
    puts("Japanese US-to-kana: whole words, case, phonemes and bounds passed");
    return 0;
}
