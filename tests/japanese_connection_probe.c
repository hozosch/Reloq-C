/* Exercise the production cost and phrase-attribute functions, including
 * cases where two different flags have to intersect to lower the cost. */
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include "jprom.h"
#include "jpath.h"
#include "dictsearch.h"
#include "rom_tables_jajp.h"

int main(void)
{
    /* Include representatives of every branch in jp_CheckType, including
     * classes absent from a particular dictionary snapshot. */
    static const uint8_t types[][4]={
        {0,0,0,128},{0},{0,0,2,0},{0,0,1,0},{0,0,0,1},
        {0,0,2,1},{0,0,1,1},{0,0,16,0},{0,0,0,8},{0,0,2,16},{0,0,0,16}
    };
    static const uint8_t second[][2]={{0,0},{0xff,0xff},{8,1},{2,0x40},{0x41,0x10}};
    const int count=sizeof types/sizeof *types;
    unsigned transitions=0,groupings=0;
    for(int i=0;i<count;++i) {
        assert(jp_CheckType(NULL,types[i])==i);
        for(int j=0;j<count;++j) {
            for(unsigned k=0;k<sizeof second/sizeof *second;++k) {
                for(int l=0;l<=255;++l)for(int r=0;r<=255;++r) {
                    const uint8_t left[]={(uint8_t)l,second[k][0]};
                    const uint8_t right[]={(uint8_t)r,second[k][1]};
                    const uint8_t a[]={(uint8_t)(l&0xf8),left[1]};
                    const uint8_t b[]={(uint8_t)(r&0xf8),right[1]};
                    int original=jp_CheckAdFlag(NULL,types[i],types[j],left,right,20);
                    assert(original==jp_CheckAdFlag(NULL,types[i],types[j],a,b,20));
                    ++transitions;
                }
            }
        }
    }

    /* Every grammar row, both full 8-bit fields, including the 0x41
     * short-kana condition applied after the dictionary lookup. */
    assert(jajp_s_aTGTable_n==4*180);
    for(int pos=0;pos<jajp_s_aTGTable_n/4;++pos) {
        uint8_t entry[DS_ENTRY_SIZE]={0},word[JS_ATTR+1]={0};
        entry[DE_POS]=(uint8_t)pos;
        for(int a=0;a<=255;++a)for(int b=0;b<=255;++b) {
            entry[DE_ATTR]=(uint8_t)a;
            entry[DE_ATTR2]=(uint8_t)b;
            jp_SetWordAttr(NULL,word,entry);
            int original=word[JS_ATTR];
            entry[DE_ATTR]&=0xf8;
            jp_SetWordAttr(NULL,word,entry);
            assert(original==word[JS_ATTR]);
            ++groupings;
        }
    }
    printf("Japanese connection features: %u transitions and %u word attributes match\n",
           transitions,groupings);
    return 0;
}
