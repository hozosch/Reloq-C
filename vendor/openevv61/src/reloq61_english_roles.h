/* A verb and its noun may select different stress and different vowels.
 * Constrain the existing choice only for a complete word in a local
 * grammatical frame. Both dialects supply their own pronunciations. */
#ifndef RELOQ61_ENGLISH_ROLES_H
#define RELOQ61_ENGLISH_ROLES_H
#include "reloq61_english_window.h"

static inline int english_object_start(const char *w)
{
    return english_member(w, "a an the this these those my your his her its our their "
                             "some any all each every both such another more several no "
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
static inline int english_verb_frame(const char *word, char left[][32], char right[][32])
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
       english_member(before,"at near of to in with on from by for"))return 0;

    /* Plural nouns and third-person verbs both end in s. Require a
     * complement and a subject, or a parallel verb with the same ending.
     * 'memory and records' and 'the records that we keep' lack this frame. */
    size_t n=strlen(word);
    int third=n>2 && word[n-1]=='s' && word[n-2]!='s';
    if(third) {
        if(!object)return 0;
        if(english_member(governor,"he she it who"))return 1;
        if(english_member(governor,"that which") && *left[i+1])return 1;
        /* Determiner, single singular subject, verb and an explicit
         * object, as in "the device records the temperature". */
        size_t subject=strlen(governor);
        if(subject>1 && governor[subject-1]!='s' && *right[1] &&
           english_member(left[i+1],"a an the this my your his her its our their") &&
           english_member(next,"a an the this these those my your his her its our their") &&
           !english_member(governor,"and or of in for to"))return 1;
        if(english_member(governor,"and or") && *left[i+2]) {
            const char *first=left[i+1];
            size_t len=strlen(first);
            return len>2 && first[len-1]=='s' && first[len-2]!='s' &&
                   !english_member(first,"is was has his its this as plus") &&
                   !english_member(left[i+2],"the a an of both these those");
        }
        return 0;
    }

    if(english_auxiliary_or_request(governor) && *next)return 1;
    if(!strcmp(governor,"to")) {
        if(object)return 1;
        return english_member(left[i+1],"able asked designed built going have has had "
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

static inline int reloq61_english_finite_or_infinitive(delta_state *d,int32_t start,int32_t end)
{
    if(!d||!d->vars||!start||!end||deltaErrorThrown(d))return 0;
    int32_t after=start;
    char word[32];
    if(read_subject_word(d,&after,0,word)!=READ_WORD || after!=end)return 0;
    /* Inflected participles have already been resolved by morphology. */
    size_t n=strlen(word);
    if(n<2||strchr(word,39)||(n>3&&!strcmp(word+n-3,"ing"))||
       (n>2&&!strcmp(word+n-2,"ed")))return 0;
    char left[5][32]={{0}}, right[2][32]={{0}};
    english_neighbours(d,start,1,left,5);
    english_neighbours(d,end,0,right,2);
    if(!left[0][0])return 0;
    if(english_verb_frame(word,left,right))return 1;
    /* Inversion, including 'How do print disabled individuals record
     * documents?' Reuse the subject parser, including its clause stops. */
    for(unsigned i=1;i<5;++i)
        if(english_member(left[i],"do does did"))return english_do_with_subject(d,start);
    return 0;
}
#endif
