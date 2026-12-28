static unsigned char german_compound_lower(unsigned char c)
{
    return ((c>='A'&&c<='Z')||(c>=0xc0&&c<=0xde&&c!=0xd7))?
        (unsigned char)(c+32):c;
}

/* A complete computer term and a complete noun are evidence for a boundary.
 * Do not substitute substrings or infer one from capitalization alone. The
 * words stay in the native compound planner for stress and final devoicing.
 * Keys in this pass have already been converted to the German byte alphabet. */
static int german_compound_member(const char *key,const char *const *list,size_t n)
{
    size_t lo=0;
    while(lo<n) {
        size_t mid=lo+(n-lo)/2;
        int order=strcmp(key,list[mid]);
        if(!order)return 1;
        if(order<0)n=mid;else lo=mid+1;
    }
    return 0;
}

enum { COMPUTER_TERM_LIMIT=13, COMPUTER_WORD_CAPACITY=96 };
static const struct reloq_lexicon_override *german_computer_noun(
    const unsigned char *word,size_t length)
{
    if(length>COMPUTER_TERM_LIMIT||context_equal(word,length,"chatt")||
       context_equal(word,length,"spamm"))return NULL;
    return reloq61_german_computer_part(word,length);
}

static int german_computer_head(const unsigned char *word,size_t length)
{
    static const char *const heads[]={
#include "reloq_german_computer_heads.inc"
    };
    char key[COMPUTER_WORD_CAPACITY];
    if(!length||length>=sizeof key)return 0;
    for(size_t i=0;i<length;++i)key[i]=(char)german_compound_lower(word[i]);
    key[length]=0;
    return german_compound_member(key,heads,sizeof heads/sizeof *heads);
}

static size_t german_computer_boundary(const unsigned char *word,size_t length)
{
    static const char *const modifiers[]={
#include "reloq_german_computer_modifiers.inc"
    };
    char key[COMPUTER_WORD_CAPACITY];
    if(length<6||length>=sizeof key)return 0;
    for(size_t i=0;i<length;++i) {
        if(!german_letter(word[i]))return 0;
        key[i]=(char)german_compound_lower(word[i]);
    }
    key[length]=0;
    /* Prefer a noun boundary over an inflection, e.g. Update + Suche.
     * Stems such as chatt and spamm only belong to the inflection path. */
    for(size_t i=3;i+3<=length&&i<=COMPUTER_TERM_LIMIT;++i) {
        if(!german_computer_noun(word,i))continue;
        if(german_computer_head(word+i,length-i)||
           german_computer_noun(word+i,length-i))return i;
    }
    for(size_t i=length-3;i>=3&&length-i<=COMPUTER_TERM_LIMIT;--i) {
        if(!german_computer_noun(word+i,length-i))continue;
        key[i]=0;
        if(german_compound_member(key,modifiers,sizeof modifiers/sizeof *modifiers))return i;
    }
    return 0;
}

/* Keep the original text for spelling, whole-word overrides and every
 * unrecognized pair. Only a verified split enters the compound planner. */
static int german_computer_split(const unsigned char *word,const size_t *source,
    size_t length,const struct reloq_lexicon *overlay,unsigned char *parts,size_t *map)
{
    size_t split=german_computer_boundary(word,length);
    const struct reloq_lexicon_override *entry=NULL;
    if(!split||reloq61_dictionary_exact(word,length)||
       reloq_lexicon_find_override(overlay,word,length,&entry)==1)return 0;
    memcpy(parts,word,split);
    parts[split]='-';
    memcpy(parts+split+1,word+split,length-split);
    memcpy(map,source,split*sizeof *map);
    map[split]=source[split];
    memcpy(map+split+1,source+split,(length-split)*sizeof *map);
    return 1;
}
