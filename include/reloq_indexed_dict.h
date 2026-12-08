#ifndef RELOQ_INDEXED_DICT_H
#define RELOQ_INDEXED_DICT_H

#include <stddef.h>
#include <stdint.h>
#include <string.h>

/* A sorted index of signed 16-bit offsets points into zero-terminated keys,
 * each followed by its associated data. Both arrays and complete keys must
 * remain valid for the duration of the search. An empty key must also be
 * followed by zero-terminated data, to preserve the established search
 * behaviour. Offsets use the host's native byte order. No data is copied. */
static inline const uint8_t *reloq_indexed_dict_find(const uint8_t *index,
    const uint8_t *entries,size_t count,const uint8_t *key)
{
    size_t lower=0,upper=count;
    while(lower<upper) {
        /* Use the lower middle entry. This preserves which value is selected
         * when a table contains duplicate keys. */
        size_t middle=lower+(upper-lower-1)/2;
        int16_t offset;
        memcpy(&offset,index+middle*sizeof offset,sizeof offset);
        const uint8_t *entry=entries+(ptrdiff_t)offset;
        int order;
        if(*key!=*entry)order=*key<*entry?-1:1;
        else if(*key==0)order=0;
        else order=strcmp((const char *)key+1,(const char *)entry+1);
        if(order<0)upper=middle;
        else if(order>0)lower=middle+1;
        else {
            /* Keep the established empty-key behaviour too: the first byte
             * is stepped over before looking for the terminating zero. */
            do ++entry; while(*entry!=0);
            return entry+1;
        }
    }
    return NULL;
}
#endif
