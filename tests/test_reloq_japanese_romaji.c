#include "reloq_japanese_romaji.h"
#include <stdio.h>
#include <string.h>

#define CHECK(x) do { if(!(x)) { \
    fprintf(stderr,"Japanese romaji check failed at %s:%d\n",__FILE__,__LINE__); \
    return 1; \
} } while(0)

static int word(const char *input,const char *expected)
{
    unsigned char output[512];size_t written=0;
    return reloq_japanese_romaji((const unsigned char *)input,strlen(input),
        output,sizeof output,&written)==1 && written==strlen(expected) &&
        !memcmp(output,expected,written+1);
}

int main(void)
{
    CHECK(word("konnichiwa","コンニチワ"));
    CHECK(word("SUSHI","スシ"));
    CHECK(word("nihongo","ニホンゴ"));
    CHECK(word("tokyo","トウキョウ"));
    CHECK(word("kanji","カンジ"));
    CHECK(word("shinjuku","シンジュク"));
    CHECK(word("ryokou","リョコウ"));
    CHECK(word("Windows","ウィンドウス"));
    CHECK(word("hello","ヘッロ"));
    CHECK(word("NVDA","エヌブイディーエー"));
    CHECK(word("qzx","クズクス"));
    CHECK(word("Microsoft","マイクロソフト"));
    CHECK(word("DropBox","ドロップボックス"));

    for(size_t i=0;i<5;++i) {
        const char *const romaji[]={"konnichiwa","arigatou","nihongo","niwatori","KAWAII"};
        CHECK(reloq_japanese_is_romaji((const unsigned char *)romaji[i],strlen(romaji[i])));
    }
    for(size_t i=0;i<6;++i) {
        const char *const other[]={"screenreader","nvdajp","fretzblab","GPT","abc1",""};
        CHECK(!reloq_japanese_is_romaji((const unsigned char *)other[i],strlen(other[i])));
    }
    unsigned char spelled[128];size_t spelled_n=0;
    CHECK(reloq_japanese_spell_latin((const unsigned char *)"GPT",3,spelled,sizeof spelled,&spelled_n)==1);
    CHECK(!strcmp((const char *)spelled,"ジーピーティー"));
    CHECK(reloq_japanese_spell_latin((const unsigned char *)"GPt",3,spelled,sizeof spelled,&spelled_n)==0);
    CHECK(reloq_japanese_spell_latin((const unsigned char *)"W",1,spelled,5,&spelled_n)==-1);
    CHECK(!spelled_n);

    /* A separate unambiguous English loanword list sits behind the custom
       dictionary; it does not change direct romaji conversion. */
    unsigned char loan[128];size_t loan_n=0;
    const char *variants[]={"Windows", "windows", "WINDOWS"};
    for(size_t i=0;i<3;++i) {
        CHECK(reloq_japanese_loanword_lookup((const unsigned char *)variants[i],
              strlen(variants[i]),loan,sizeof loan,&loan_n)==1);
        CHECK(loan_n==strlen("ウインドーズ") && !strcmp((char *)loan,"ウインドーズ"));
        CHECK(reloq_japanese_canonical_family_lookup((const unsigned char *)variants[i],
              strlen(variants[i]),loan,sizeof loan,&loan_n)==1);
        CHECK(!strcmp((char *)loan,"`[.0u.1iN.0dO.0zu]"));
    }
    CHECK(reloq_japanese_canonical_family_lookup((const unsigned char *)"Window",6,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.0u.1iN.0dO]"));
    CHECK(reloq_japanese_canonical_family_lookup((const unsigned char *)"hello",5,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_canonical_family_lookup((const unsigned char *)"windows",7,
          loan,5,&loan_n)==-1 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kanakana",8,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1ka.0na.0ka.0na]"));
    CHECK(loan_n==strlen((char *)loan));
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kasitoza",8,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1ka.0Si.0to.0za]"));
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"sadato",6,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1sa.0da.0to]"));
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kamupaki",8,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1ka.0ma.0pa.0ki]"));
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kamupaki",8,
          loan,19,&loan_n)==-1 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kamupaki",8,
          loan,20,&loan_n)==1 && loan_n==19);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"karumaki",8,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1ka.0ru.0ma.0ki]"));
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"pukupu",6,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1pu.0ka.0pu]"));
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"nabuna",6,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"nabuba",6,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"sumika",6,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kamusu",6,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"tika",4,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"dika",4,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"zika",4,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"nomaka",6,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"KAMAKA",6,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kamuka",6,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1ka.0mu.0ka]"));
    CHECK(reloq_japanese_simple_latin_cv((const unsigned char *)"kanakana",8,
          loan,8,&loan_n)==-1 && !loan_n);
    const unsigned char embedded_nul[]={'b','a',0,'a'};
    CHECK(reloq_japanese_simple_latin_cv(embedded_nul,sizeof embedded_nul,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"panda",5,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1paN.0da]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"kamon",5,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1ka.0moN]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"santo",5,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"binda",5,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1ba.0iN.0da]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"kinto",5,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1kiN.0to]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"man",3,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1maN]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"in",2,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1iN]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"can",3,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1kyaN]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"sun",3,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"`[.1saN]"));
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"fan",3,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"win",3,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"son",3,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"man",3,
          loan,8,&loan_n)==-1 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"man",3,
          loan,9,&loan_n)==1 && loan_n==8);
    const unsigned char short_nul[]={0,'a','n'};
    CHECK(reloq_japanese_simple_latin_nasal(short_nul,sizeof short_nul,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"banna",5,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"koran",5,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"boron",5,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"PANDA",5,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_simple_latin_nasal((const unsigned char *)"panda",5,
          loan,12,&loan_n)==-1 && !loan_n);
    CHECK(reloq_japanese_loanword_lookup((const unsigned char *)"github",6,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"ギットハブ"));
    CHECK(reloq_japanese_loanword_lookup((const unsigned char *)"browser",7,
          loan,sizeof loan,&loan_n)==0 && !loan_n); /* ambiguous */
    CHECK(reloq_japanese_loanword_lookup((const unsigned char *)"low",3,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"ロウ"));
    CHECK(reloq_japanese_loanword_lookup((const unsigned char *)"software",8,
          loan,sizeof loan,&loan_n)==1 && !strcmp((char *)loan,"ソフトウエア"));
    CHECK(reloq_japanese_loanword_lookup((const unsigned char *)"abc1",4,
          loan,sizeof loan,&loan_n)==0 && !loan_n);
    CHECK(reloq_japanese_loanword_lookup((const unsigned char *)"windows",7,
          loan,5,&loan_n)==-1 && !loan_n);

    unsigned char output[12];size_t written=999;
    CHECK(reloq_japanese_romaji((const unsigned char *)"abc1",4,output,sizeof output,&written)==0);
    CHECK(written==0);
    CHECK(reloq_japanese_romaji((const unsigned char *)"kana",4,output,6,&written)==-1);
    CHECK(written==0);
    CHECK(reloq_japanese_romaji((const unsigned char *)"kana",4,output,7,&written)==1);
    CHECK(written==6 && !strcmp((const char *)output,"カナ"));
    CHECK(reloq_japanese_romaji(NULL,4,output,sizeof output,&written)==0);
    CHECK(reloq_japanese_romaji((const unsigned char *)"a",1,NULL,0,&written)==0);
    puts("Japanese romaji: whole words, unknown words, case and bounds passed");
    return 0;
}
