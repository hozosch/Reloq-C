/* Non-emoji names in the native language grammars. A character having
 * a Unicode name is insufficient: most punctuation controls phrasing.
 * Keep the legacy providers' spoken repertoires separate from the
 * contextual German parser and the explicit Mandarin names. */
#include "reloq_german_punctuation.h"
static int repeat_latin_letter(unsigned c)
{
    return (c>='a'&&c<='z')||(c>='A'&&c<='Z');
}
static int named_in_prose(int language,const unsigned char *s,size_t n,
                          size_t at,size_t end,uint32_t c)
{
    int family=language>>16;
    if(c=='/'&&at&&s[at-1]==':')return 0;
    if(c<128&&strchr(".,;:?!",(int)c)) {
        /* Native token rules distinguish "a!!b" from "a !!b" and
         * "a!! b". An ellipsis remains a pause even inside a token. */
        if(family==8)return c==':';
        if(!at||end==n||end-at>256||(c=='.'&&end-at>=3))return 0;
        if(memchr(s+at,' ',end-at)||memchr(s+at,'\t',end-at))return 0;
        if(repeat_latin_letter(s[at-1])&&repeat_latin_letter(s[end]))
            return family!=6||c=='.'||c==':';
        if(family!=4)return (s[at-1]=='('&&s[end]==')')||
            (s[at-1]=='['&&s[end]==']')||(s[at-1]=='{'&&s[end]=='}');
        /* Ask the German grammar for compact, possibly nested delimiters.
         * No adjacent left word: do not infer one from the byte offset. */
        if(!strchr("([{",s[at-1]))return 0;
        for(size_t p=at;p<end;++p) {
            struct reloq_german_punctuation mark;
            if(reloq_german_punctuation_read(s,n,p,0,&mark)||
               mark.action!=RELOQ_DE_PUNCT_SPOKEN||mark.consumed!=1)return 0;
        }
        return 1;
    }
    if(family==8)return (c<128&&strchr("$&*+/=@\\",(int)c))||c==0xa2||c==0xa3||c==0xa5;
    if(family==10)return c<128&&strchr("#$%&*+/=@_~",(int)c);
    if(family==6) {
        if(c>=0xff01&&c<=0xff5e)c-=0xfee0;
        return c<128&&strchr("#$%&*+/<=>@\\^_|~",(int)c);
    }
    if(c<128) {
        if(c=='\\')return family!=1&&family!=9;
        return strchr("#$%&*+/=@^_|~",(int)c)!=NULL;
    }
    switch(c) {
    case 0xa2:case 0xa3:case 0xa4:case 0xa5:case 0xa9:case 0xae:
    case 0xb0:case 0xb1:case 0xb7:case 0xd7:case 0xf7:case 0x20ac:return 1;
    case 0xa7:case 0xb6:return family!=1&&family!=9;
    case 0x2122:return family!=4&&family!=5;
    case 0x2022:return family!=4;
    default:return 0;
    }
}
static struct reloq_repeat_options repeat_options(int counts,int context)
{
    return (struct reloq_repeat_options){counts&1,!!(counts&2),context,named_in_prose,0,5,0,0,NULL};
}
