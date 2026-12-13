#include "independent_japanese_kana_token.h"
#include <string.h>

typedef int (*WordBuilder)(const RjpKanaModel *,const RjpCmuIndex *,const RjpOovModel *,
    const char *,size_t,size_t,size_t,char *,size_t,size_t *,RjpKanaWord *);

static int candidate(WordBuilder build,const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result)
{
    if(!written||!result)return 0;
    *written=0;memset(result,0,sizeof *result);
    if(!text||!token||!output||token->covered_start>token->surface_start||
       token->surface_start>=token->end||token->end>text_length)return 0;
    size_t start=token->surface_start,end=token->end;
    return build(kana_model,index,english_model,
        text+start,end-start,start,end,output,capacity,written,result);
}

int rjp_kana_candidate_for_token(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result)
{
    return candidate(rjp_independent_kana_word_with_stress,kana_model,index,english_model,
                     text,text_length,token,output,capacity,written,result);
}

int rjp_kana_final_vowels_candidate_for_token(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result)
{
    return candidate(rjp_independent_kana_word_with_final_vowels,kana_model,index,english_model,
                     text,text_length,token,output,capacity,written,result);
}

int rjp_kana_stop_consensus_candidate_for_token(const RjpKanaModel *primary,
    const RjpKanaModel *secondary,const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result)
{
    if(!written||!result)return 0;
    *written=0;memset(result,0,sizeof *result);
    if(!text||!token||!output||token->covered_start>token->surface_start||
       token->surface_start>=token->end||token->end>text_length)return 0;
    size_t start=token->surface_start,end=token->end;
    return rjp_independent_kana_word_with_stop_consensus(primary,secondary,index,english_model,
        text+start,end-start,start,end,output,capacity,written,result);
}

int rjp_english_kana_candidate_for_token(const RjpKanaModel *kana_model,
    const RjpCmuIndex *index,const RjpOovModel *english_model,
    const char *text,size_t text_length,const RjpAnalysisToken *token,
    char *output,size_t capacity,size_t *written,RjpKanaWord *result)
{
    return candidate(rjp_independent_english_kana_word,kana_model,index,english_model,
                     text,text_length,token,output,capacity,written,result);
}
