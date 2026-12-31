/* A verb and its noun may select different stress and different vowels.
 * Constrain the existing choice only for a complete word in a local
 * grammatical frame. Both dialects supply their own pronunciations. */
#ifndef RELOQ61_ENGLISH_ROLES_H
#define RELOQ61_ENGLISH_ROLES_H
#include "reloq61_english_window.h"

enum english_role { EN_ROLE_UNKNOWN, EN_ROLE_VERB, EN_ROLE_NOUN };

static inline int english_determiner(const char *w)
{
    return english_member(w, "a an the this that my your his her its our their");
}

/* A determiner plus a modifier is not a subject in "the old records
 * the school kept". Many subject nouns also occur as verbs (nurse,
 * phone) or are still unclassified. Only veto positive evidence for
 * a modifier, including the grammar's participle and ordinal forms. */
static inline int english_modifier(delta_state *d, int32_t start, unsigned adverbs,
                                   const char *word)
{
    if(english_member(word,"old new original previous recent current historical public "
                           "private medical financial official personal available missing "
                           "existing following remaining last few many several"))return 1;
    struct english_read_cursor scan = {.words=start, .letters=start};
    for(unsigned i=0;i<=adverbs;++i)
        if(!english_read_previous(d,&scan))return 0;
    return scan.form==24 || (scan.form==7 &&
           (scan.kind==1 || scan.kind==18 || scan.kind==24));
}

static inline int english_object_start(const char *w)
{
    return english_member(w, "a an the this these those my your his her its our their "
                             "some any all each every both such another other more several no "
                             "what how when where whether which who whatever something "
                             "anything everything nothing someone anyone everyone "
                             "it them him us me yourself ourselves themselves");
}

static inline int english_auxiliary_or_request(const char *w)
{
    return english_member(w, "please kindly can could will would should shall must may might "
                             "cannot can't couldn't won't wouldn't shouldn't don't doesn't didn't");
}

/* A preceding auxiliary or request can be separated from its verb by
 * adverbs, but never by a subject or an object in this short scan. */
static inline int english_verb_frame(delta_state *d, int32_t start, const char *word,
                                     char left[][32], char right[][32])
{
    const char *before=left[0], *next=right[0];
    int object=english_object_start(next);
    unsigned i=0;
    while(i<2 && english_member(left[i],"also always automatically carefully directly "
                               "easily even just never not now only really still then usually"))
        ++i;
    const char *governor=left[i];

    /* A measure or quantity can follow record used attributively. A
     * noun in 'access to record stores' is not an infinitive either. */
    if(!strcmp(word,"record") && english_member(next,"high highs low lows levels numbers "
       "sales prices profits stores labels deals companies breaking") &&
       (english_member(before,"at near of in with on from by for") ||
        (!strcmp(before,"to") && english_member(left[1],"access close due up rising rose risen reached near"))))
        return 0;

    /* Plural nouns and third-person verbs both end in s. Require a
     * complement and a subject, or a parallel verb with the same ending.
     * 'memory and records' and 'the records that we keep' lack this frame. */
    size_t n=strlen(word);
    int third=n>2 && word[n-1]=='s' && word[n-2]!='s';
    if(third) {
        if(!object && !english_member(next,"audio sound music video speech data calls"))return 0;
        if(english_member(governor,"he she it who"))return 1;
        if(english_member(governor,"that which") && *left[i+1])return 1;
        /* Determiner, single singular subject, verb and an explicit
         * object, as in "the device records the temperature". */
        size_t subject=strlen(governor);
        if(subject>1 && governor[subject-1]!='s' && english_determiner(left[i+1]) &&
           !english_member(governor,"and or of in for to") &&
           !english_modifier(d,start,i,governor))return 1;
        if(english_member(governor,"and or") && *left[i+2]) {
            const char *first=left[i+1];
            size_t len=strlen(first);
            return len>2 && first[len-1]=='s' && first[len-2]!='s' &&
                   !english_member(first,"is was has his its this as plus") &&
                   !english_member(left[i+2],"the a an of both these those");
        }
        return 0;
    }

    /* The input may start with a voice control, without a sentence
     * marker. Use a following object as the positive clue. Neither
     * an isolated label nor "record sales" qualifies as an order. */
    if((!*before || !strcmp(before,"now")) &&
       english_member(next,"this these those all each every what whatever"))return 1;
    if(english_auxiliary_or_request(governor) && *next)return 1;
    if(!strcmp(governor,"to")) {
        if(object)return 1;
        if(english_member(left[i+1],"you him her us them") &&
           english_member(left[i+2],"ask asked need needed want wanted expect expected"))return 1;
        return english_member(left[i+1],"able asked designed built easy difficult hard going have has had "
                              "help helps helped like need needs needed plan plans planned "
                              "ready remember sure try tries tried use used want wants wanted");
    }
    if(object && english_member(governor,"i we you they do does did help helps helped "
                                "let's who"))return 1;
    if(object && english_member(governor,"and or") &&
       (english_auxiliary_or_request(left[i+2]) ||
        english_member(left[i+2],"to we you they i")))return 1;
    return 0;
}

static inline enum english_role reloq61_english_role(delta_state *d,int32_t start,int32_t end)
{
    if(!d||!d->vars||!start||!end||deltaErrorThrown(d))return EN_ROLE_UNKNOWN;
    int32_t after=start;
    char word[32];
    if(read_subject_word(d,&after,0,word)!=READ_WORD || after!=end)return EN_ROLE_UNKNOWN;
    /* Inflected participles have already been resolved by morphology. */
    size_t n=strlen(word);
    if(n<2||strchr(word,39)||(n>3&&!strcmp(word+n-3,"ing"))||
       (n>2&&!strcmp(word+n-2,"ed")))return EN_ROLE_UNKNOWN;
    char left[5][32]={{0}}, right[1][32]={{0}};
    english_neighbours(d,start,1,left,5);
    english_neighbours(d,end,0,right,1);
    /* Possessives or articles turn an ordinal into a modifier.
     * "My first record" and "I will first record it" must differ. */
    if(english_determiner(left[1]) &&
       english_member(left[0],"first second third fourth fifth sixth seventh eighth ninth tenth "
                              "latest earliest favourite favorite previous next"))return EN_ROLE_NOUN;
    if(english_verb_frame(d,start,word,left,right))return EN_ROLE_VERB;
    /* Inversion, including 'How do print disabled individuals record
     * documents?' Reuse the subject parser, including its clause stops. */
    for(unsigned i=1;i<5;++i)
        if(english_member(left[i],"do does did") && english_do_with_subject(d,start))
            return EN_ROLE_VERB;
    return EN_ROLE_UNKNOWN;
}
#endif
