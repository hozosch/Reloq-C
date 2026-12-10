/* Source-independent word selection: CMUdict first, general model second. */
#include "independent_japanese_word.h"
#include "reloq_japanese_romaji.h"
#include <stdlib.h>
#include <string.h>

int rjp_english_word_arpabet(const RjpCmuIndex *index,const RjpOovModel *model,
                            const char *word,size_t length,char *output,
                            size_t capacity,size_t *written,int *source)
{
    if(!written||!source)return 0;
    *written=0;*source=RJP_WORD_NONE;
    if(!word||!length||!output)return 0;
    for(size_t i=0;i<length;++i) {
        unsigned char c=(unsigned char)word[i];
        if(!((c>='a'&&c<='z')||(c>='A'&&c<='Z')||
             (c=='\''&&i>0&&i+1<length)))return 0;
    }
    RjpCmuMatch match;
    if(index&&rjp_cmu_find(index,word,length,&match)) {
        unsigned variant=0;
        int status=rjp_cmu_variant(index,match,0,output,capacity,written,&variant);
        if(status)*source=RJP_WORD_CMUDICT;
        return status;
    }
    if(!model)return 0;
    int result=rjp_oov_predict(model,word,length,output,capacity,written);
    if(result)*source=RJP_WORD_MODEL;
    return result;
}

int rjp_independent_latin_word(const RjpCmuIndex *index,const RjpOovModel *model,
                               const char *word,size_t length,unsigned flags,
                               char *output,size_t capacity,size_t *written,
                               int *source,int *kind)
{
    if(!written||!source||!kind)return 0;
    *written=0;*source=RJP_WORD_NONE;*kind=0;
    if(!word||!length||!output||(flags&~127u)||
       ((flags&RJP_GENERAL_FIRST_ACCENT)&&(flags&RJP_GENERAL_ANTEPENULTIMATE_ACCENT)))return 0;
    size_t n=0;
    unsigned char canonical[256];
    int status=reloq_japanese_canonical_family_lookup((const unsigned char *)word,
        length,canonical,sizeof canonical,&n);
    if(status==1) {
        *written=n;*source=RJP_WORD_CANONICAL;*kind=RJP_WORD_PHONETIC;
        if(capacity<=n)return -1;
        memcpy(output,canonical,n+1);return 1;
    }
    if(status<0)return 0;
    if(length>(SIZE_MAX-1)/8)return 0;
    size_t size=length*8+1;if(size<256)size=256;
    char *arpa=malloc(size);
    if(!arpa)return 0;
    int origin=RJP_WORD_NONE;
    status=rjp_english_word_arpabet(index,model,word,length,arpa,size,&n,&origin);
    if(status==-1&&n<SIZE_MAX) {
        char *larger=realloc(arpa,n+1);
        if(!larger){free(arpa);return 0;}
        arpa=larger;size=n+1;
        status=rjp_english_word_arpabet(index,model,word,length,arpa,size,&n,&origin);
    }
    if(status==1) {
        status=rjp_arpabet_to_japanese(word,length,arpa,n,flags,output,capacity,written);
        if(status){*source=origin;*kind=RJP_WORD_PHONETIC;}
        free(arpa);return status;
    }
    free(arpa);
    /* A model may assign no phones at all. Retain the independent romaji
     * fallback for valid words rather than spelling each letter separately. */
    if(length>(SIZE_MAX-1)/12)return 0;
    size_t kana_capacity=length*12+1;unsigned char *kana=malloc(kana_capacity);
    if(!kana)return 0;
    n=0;status=reloq_japanese_romaji((const unsigned char *)word,length,
                                      kana,kana_capacity,&n);
    if(status==1) {
        *written=n;*source=RJP_WORD_ROMAJI;*kind=RJP_WORD_KANA;
        if(capacity<=n)status=-1;
        else memcpy(output,kana,n+1);
    } else status=0;
    free(kana);return status;
}
