#include "reloq_indexed_dict.h"
#include <stdio.h>
#include <string.h>

#define CHECK(condition) do { \
    if (!(condition)) { \
        fprintf(stderr,"indexed dictionary check failed at line %d\n",__LINE__); \
        return 1; \
    } \
} while(0)

int main(void)
{
    /* The two identical keys have different values. The previous binary
     * search chose the lower middle index, here selecting the second one. */
    static const uint8_t entries[]={
        0,'V',0, 'a',0,'A',0, 'a',0,'B',0, 'b',0,'C',0,
        0x80,0,'D',0
    };
    const int16_t offsets[]={0,3,7,11,15};
    uint8_t unaligned[sizeof offsets+1];
    memcpy(unaligned+1,offsets,sizeof offsets);
    const uint8_t *index=unaligned+1;

    CHECK(reloq_indexed_dict_find(index,entries,5,(const uint8_t *)"a")==entries+9);
    CHECK(reloq_indexed_dict_find(index,entries,5,(const uint8_t *)"b")==entries+13);
    CHECK(reloq_indexed_dict_find(index,entries,5,(const uint8_t *)"\x80")==entries+17);
    CHECK(!reloq_indexed_dict_find(index,entries,5,(const uint8_t *)"aa"));
    CHECK(!reloq_indexed_dict_find(index,entries,5,(const uint8_t *)"z"));
    CHECK(!reloq_indexed_dict_find(NULL,NULL,0,(const uint8_t *)"a"));
    /* For an empty key the old code advances through the next zero. */
    CHECK(reloq_indexed_dict_find(index,entries,5,(const uint8_t *)"")==entries+3);

    /* An offset is signed and may address an earlier byte in the same store. */
    uint8_t block[24]={0};
    memcpy(block+4,"neg\0v\0",6);
    const int16_t negative=-4;
    uint8_t negative_index[sizeof negative+1];
    memcpy(negative_index+1,&negative,sizeof negative);
    CHECK(reloq_indexed_dict_find(negative_index+1,block+8,1,(const uint8_t *)"neg")==block+8);
    puts("Indexed dictionaries: duplicate, empty, unaligned and signed-offset checks passed");
    return 0;
}
