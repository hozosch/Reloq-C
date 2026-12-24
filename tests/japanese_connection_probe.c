/* Verify which connection features can affect the real Japanese planner.
 * Keep this independent of the POS ranges used by the source generator. */
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include "jprom.h"
#include "jpath.h"
#include "dictsearch.h"
#include "rom_tables_jajp.h"

/* Minimum features retained for the transition checks below. Word-level
 * attributes (in particular the conditional 0x80) are checked separately. */
static const uint8_t keep[][2]={
    {0xf8,0xff}, {0x58,0xef}, {0x40,0xff}, {0x40,0xff},
    {0xf8,0x45}, {0xf8,0x45}, {0xf8,0x45}, {0x58,0xef},
    {0x40,0xef}, {0xf8,0xff}, {0xf8,0xff}
};

static void transition(int i, int j, const uint8_t *lt, const uint8_t *rt,
                       const uint8_t *left, const uint8_t *right)
{
    const uint8_t a[]={left[0]&keep[i][0],left[1]&keep[i][1]};
    const uint8_t b[]={right[0]&keep[j][0],right[1]&keep[j][1]};
    int original=jp_CheckAdFlag(NULL,lt,rt,left,right,20);
    assert(original==jp_CheckAdFlag(NULL,lt,rt,a,b,20));
}

int main(void)
{
    /* Include representatives of every branch in jp_CheckType, including
     * classes absent from a particular dictionary snapshot. */
    static const uint8_t types[][4]={
        {0,0,0,128},{0},{0,0,2,0},{0,0,1,0},{0,0,0,1},
        {0,0,2,1},{0,0,1,1},{0,0,16,0},{0,0,0,8},{0,0,2,16},{0,0,0,16}
    };
    static const uint8_t pairs[][2]={{0,0},{0xff,0xff},{8,1},{2,0x40},{0x41,0x10}};
    const int count=sizeof types/sizeof *types;
    unsigned transitions=0,groupings=0;
    for(int i=0;i<count;++i) {
        assert(jp_CheckType(NULL,types[i])==i);
        for(int j=0;j<count;++j) {
            for(unsigned k=0;k<sizeof pairs/sizeof *pairs;++k) {
                for(unsigned l=0;l<=255;++l)for(unsigned r=0;r<=255;++r) {
                    const uint8_t left[]={(uint8_t)l,pairs[k][0]};
                    const uint8_t right[]={(uint8_t)r,pairs[k][1]};
                    const uint8_t left2[]={pairs[k][0],(uint8_t)l};
                    const uint8_t right2[]={pairs[k][1],(uint8_t)r};
                    transition(i,j,types[i],types[j],left,right);
                    transition(i,j,types[i],types[j],left2,right2);
                    transitions+=2;
                }
            }
        }
    }

    /* Read the generator's first-byte mask and reduced second byte for
     * every grammar row. Check both outcomes of the short hiragana rule. */
    assert(jajp_s_aTGTable_n==4*180);
    for(int pos=0;pos<jajp_s_aTGTable_n/4;++pos) {
        int kind=jp_CheckType(NULL,dm_GetTGAt((uint8_t)pos));
        assert(kind>=0 && kind<count);
        uint8_t entry[DS_ENTRY_SIZE]={0},word[JS_ATTR+1]={0};
        entry[DE_POS]=(uint8_t)pos;
        for(int mode=0;mode<=(pos==0?3:0);++mode) {
            int added=mode==3?0x41:0;
            for(int b=0;b<=255;++b) {
                int mask=getchar(),reduced=getchar();
                assert(mask>=0 && reduced>=0);
                assert((mask&keep[kind][0])==keep[kind][0]);
                assert((reduced&~b)==0 && !((b^reduced)&keep[kind][1]));
                /* Pruning, phrase end, katakana analysis, singleton cost. */
                assert(!((b^reduced)&0x45));
                if(kind==1)assert(!((b^reduced)&2));
                for(int a=0;a<=255;++a) {
                    entry[DE_ATTR]=(uint8_t)a;
                    entry[DE_ATTR2]=(uint8_t)(b|added);
                    jp_SetWordAttr(NULL,word,entry);
                    int original=word[JS_ATTR];
                    entry[DE_ATTR]&=mask;
                    entry[DE_ATTR2]=(uint8_t)(reduced|added);
                    jp_SetWordAttr(NULL,word,entry);
                    assert(original==word[JS_ATTR]);
                    ++groupings;
                }
            }
        }
    }
    assert(getchar()==EOF && !ferror(stdin));
    printf("Japanese connection features: %u transitions and %u word attributes match\n",
           transitions,groupings);
    return 0;
}
