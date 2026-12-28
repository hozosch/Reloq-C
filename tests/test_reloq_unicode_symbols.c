#include "reloq_unicode.h"
#include "reloq_character.h"
#include "reloq_cp1252.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

int main(void)
{
    const int languages[]={0x10000,0x10001,0x20000,0x20001,0x30000,0x30001,
        0x40000,0x50000,0x60000,0x60001,0x70000,0x80000,0x90000,0xa0000,0x120000,0x130000,0x140000};
    char name[1024];
    for(size_t i=0;i<sizeof languages/sizeof *languages;++i) {
        memset(name,0,sizeof name);
        assert(reloq_unicode_symbol_name('*',languages[i],name,sizeof name)==1);
        assert(*name);
    }
    assert(reloq_unicode_symbol_name('*',0x40000,name,sizeof name)==1);
    assert(!strcmp(name,"Sternchen"));
    assert(reloq_unicode_symbol_name('*',0x10000,name,sizeof name)==1);
    assert(!strcmp(name,"asterisk"));
    assert(reloq_unicode_symbol_name('*',0x40000,name,2)==0);
    /* All printable bytes belong to the Catalan spelling inventory. */
    for(unsigned i=32;i<256;++i) {
        uint32_t cp=reloq_cp1252_scalar((unsigned char)i);
        if(!cp||cp==127)continue;
        assert(reloq_character_native_available_language(cp,0x140000));
        assert(reloq_unicode_symbol_name(cp,0x140000,name,sizeof name)==1&&*name);
    }
    assert(!reloq_character_native_available_language(0x1f600,0x140000));
    assert(reloq_unicode_symbol_name(0xd7,0x140000,name,sizeof name)==1);
    assert(!strcmp(name,u8"signe de multiplicació"));
    assert(reloq_unicode_symbol_name(0xdf,0x140000,name,sizeof name)==1);
    assert(!strcmp(name,"essa doble alemanya"));
    assert(reloq_unicode_symbol_name('1',0x140000,name,sizeof name)==1);
    assert(!strcmp(name,"u"));
    assert(reloq_unicode_symbol_name(0xf6,0x140000,name,sizeof name)==1);
    assert(!strcmp(name,u8"o amb dièresi"));
    assert(!reloq_unicode_symbol_name(0xf6,0x140000,name,strlen(name)));
    assert(reloq_unicode_symbol_name('%',0x140000,name,sizeof name)==1);
    assert(!strcmp(name,"per cent"));
    assert(reloq_unicode_symbol_name(0x141,0x140000,name,sizeof name)==1);
    assert(!strcmp(name,"ela barrada"));
    assert(!reloq_unicode_is_emoji('*'));
    assert(reloq_unicode_is_emoji(0x1f600));
    puts("Unicode symbol labels: all Android dialects and emoji classification passed");
    return 0;
}
