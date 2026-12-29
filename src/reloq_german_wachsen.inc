/* The inflected wachsen stem and Gewächs have /ks/. The ambiguous wachst
 * is corrected only next to ihr, which identifies the plural verb form.
 * Keep the native plan when the alternative changes more than that phone. */
static int german_waechs_phone_only(const unsigned char *old,const unsigned char *candidate)
{
    int changed=0;
    while(*old&&*candidate) {
        if(!changed&&(old[0]=='X'||old[0]=='x')&&candidate[0]=='k'&&old[1]=='s'&&candidate[1]=='s') {
            ++old;++candidate;changed=1;continue;
        }
        if(*old++!=*candidate++)return 0;
    }
    return changed&&!*old&&!*candidate;
}

static int german_wachsen_possible(const unsigned char *text,size_t length)
{
    for(size_t j=0;j+5<=length;++j) {
        unsigned char vowel=german_compound_lower(text[j+1]);
        if(german_compound_lower(text[j])=='w'&&(vowel==0xe4||vowel=='a')&&
           german_compound_lower(text[j+2])=='c'&&german_compound_lower(text[j+3])=='h'&&
           german_compound_lower(text[j+4])=='s')return 1;
    }
    return 0;
}

static int german_wachsen_subject_tag(enum reloq_inline_kind kind)
{
    switch(kind) {
    case RELOQ_TAG_PROMINENCE:case RELOQ_TAG_PITCH:case RELOQ_TAG_SPEED:
    case RELOQ_TAG_VOLUME:case RELOQ_TAG_INFLECTION:case RELOQ_TAG_GENDER:
    case RELOQ_TAG_HEAD_SIZE:case RELOQ_TAG_ROUGHNESS:case RELOQ_TAG_BREATHINESS:
    case RELOQ_TAG_PRESET:case RELOQ_TAG_WPM:case RELOQ_TAG_F0_GLIDE:
    case RELOQ_TAG_F0_MIN:case RELOQ_TAG_F0_MAX:case RELOQ_TAG_F0_RANGE:
    case RELOQ_TAG_F0_CONTOUR:return 1;
    default:return 0;
    }
}

/* Quotes and brackets can surround a subject without belonging to the word.
 * Do not skip sentence punctuation or arbitrary word characters. */
static int german_wachsen_subject_wrapper(unsigned char c)
{
    switch(c) {
    case '"':case '\'':case '(':case ')':case '[':case ']':case '{':case '}':
    case 0x82:case 0x84:case 0x8b:case 0x91:case 0x92:case 0x93:case 0x94:
    case 0x9b:case 0xab:case 0xbb:return 1;
    default:return 0;
    }
}

static int german_wachsen_subject_word(const unsigned char *text,size_t begin,size_t end,
                                       const char *word,size_t length)
{
    while(end>begin&&german_wachsen_subject_wrapper(text[end-1]))--end;
    if(end-begin<length)return 0;
    size_t start=end-length;
    for(size_t i=0;i<length;++i)
        if(german_compound_lower(text[start+i])!=(unsigned char)word[i])return 0;
    if(start==begin)return 1;
    unsigned char boundary=text[start-1];
    if(!german_wachsen_subject_wrapper(boundary))return 0;
    /* A letter followed by an apostrophe can be part of a single word. */
    return boundary!='\''||start-1==begin||!german_word_byte(text[start-2]);
}

/* NVDA's "all punctuation" mode expands the final '?' into
 * "Fragezeichen?" before the synthesizer sees the question. */
static int german_wachsen_question_name(const unsigned char *text,size_t length,size_t at)
{
    static const char name[]="fragezeichen";
    for(size_t i=0;i<sizeof name-1;++i)
        if(at>=length||german_compound_lower(text[at++])!=(unsigned char)name[i])return 0;
    while(at<length&&(text[at]==' '||text[at]=='\t'))++at;
    return at<length&&text[at]=='?';
}

static int german_wachsen_override(const unsigned char *text,size_t length,const struct reloq_lexicon *overlay)
{
    const struct reloq_lexicon_override *entry=NULL;
    return reloq61_dictionary_exact(text,length)||
        reloq_lexicon_find_override(overlay,text,length,&entry)==1;
}

static int german_wachsen_ihr(const unsigned char *text,size_t length,size_t begin,size_t end,int tags,int allow_inverted)
{
    size_t at=begin;
    for(unsigned n=0;n<8&&at;++n) {
        while(at&&(text[at-1]==' '||text[at-1]=='\t'))--at;
        size_t stop=at;while(at&&text[at-1]>32)--at;
        if(german_wachsen_subject_word(text,at,stop,"ihr",3))return 1;
        /* An explicit preceding du wins over a later possessive ihr:
         * "du bewachst ihr Haus" belongs to bewachen, not bewachsen. */
        if(german_wachsen_subject_word(text,at,stop,"du",2))return 0;
        struct reloq_inline_tag tag=reloq_inline_tag_read(text+at,stop-at,0);
        if(!tags||!tag.length||tag.length!=stop-at||!german_wachsen_subject_tag(tag.kind))break;
    }
    /* With a prefix, a following ihr can introduce the object of bewachen,
     * e.g. "bewachst ihr kleines Haus". Only use inversion for bare wachst. */
    if(!allow_inverted)return 0;
    at=end;
    for(unsigned n=0;n<8&&at<length;++n) {
        while(at<length&&(text[at]==' '||text[at]=='\t'))++at;
        if(at+3<=length&&german_compound_lower(text[at])=='i'&&
           german_compound_lower(text[at+1])=='h'&&german_compound_lower(text[at+2])=='r'&&
           (at+3==length||!german_word_byte(text[at+3]))) {
            size_t next=at+3;while(next<length&&(text[next]==' '||text[next]=='\t'))++next;
            unsigned char c=next<length?text[next]:0;
            /* A following noun can make ihr possessive; a spoken question
             * mark, however, is part of the question rather than an object. */
            if(((c>='A'&&c<='Z')||(c>=0xc0&&c<=0xde&&c!=0xd7))&&
               !german_wachsen_question_name(text,length,next))return 0;
            return 1;
        }
        struct reloq_inline_tag tag=reloq_inline_tag_read(text+at,length-at,0);
        if(!tags||!tag.length||!german_wachsen_subject_tag(tag.kind))break;
        at+=tag.length;
    }
    return 0;
}

static int german_wachsen_input(unsigned char *text,size_t length,int tags)
{
    if(!german_wachsen_possible(text,length))return 0;
    const struct reloq_lexicon_resolver *resolver=reloq61_dictionary_resolver();
    const struct reloq_lexicon *overlay=reloq61_dictionary_overlay_current();
    struct reloq_lexicon empty={0};if(!overlay)overlay=&empty;
    const struct reloq_lexicon_resolver *previous=reloq_lexicon_resolver_scope(resolver);
    int spelling=0;void *probe_worker=NULL;
    for(size_t i=0;i<length;) {
        struct reloq_inline_tag tag=reloq_inline_tag_read(text+i,length-i,0);
        if(tag.length&&(tags||tag.kind==RELOQ_TAG_SPR||tag.kind==RELOQ_TAG_PROMINENCE)) {
            if(tags&&tag.kind==RELOQ_TAG_SPELL)spelling=tag.value;
            i+=tag.length;continue;
        }
        int quoted_start=i&&text[i-1]=='\''&&(i<2||!german_word_byte(text[i-2]));
        if(spelling||!german_letter(text[i])||(i&&german_word_byte(text[i-1])&&!quoted_start)) {++i;continue;}
        size_t end=i;while(end<length&&german_word_byte(text[end]))++end;
        size_t size=end-i;
        /* A closing straight quotation mark is not part of the verb. */
        if(size>1&&text[end-1]=='\'')--size;
        int letters=size<256;
        for(size_t j=i;j<i+size&&letters;++j)if(!german_letter(text[j]))letters=0;
        const struct reloq_lexicon_override *entry=NULL;
        if(letters&&german_wachsen_possible(text+i,size)&&
           !german_wachsen_override(text+i,size,overlay)&&
           (size==end-i||!german_wachsen_override(text+i,end-i,overlay))&&
           (!quoted_start||!german_wachsen_override(text+i-1,end-i+1,overlay))) {
            for(size_t j=0;j+5<=size;++j) {
                unsigned char *word=text+i;
                unsigned char vowel=german_compound_lower(word[j+1]);
                if(german_compound_lower(word[j])!='w'||(vowel!=0xe4&&vowel!='a')||
                   german_compound_lower(word[j+2])!='c'||german_compound_lower(word[j+3])!='h'||
                   german_compound_lower(word[j+4])!='s')continue;
                int ends_verb=j+6==size&&german_compound_lower(word[j+5])=='t';
                int verb=ends_verb&&(vowel==0xe4||german_wachsen_ihr(text,length,quoted_start?i-1:i,end,tags,j==0));
                int noun=vowel==0xe4&&j>=2&&german_compound_lower(word[j-2])=='g'&&german_compound_lower(word[j-1])=='e';
                if(!verb&&!noun)continue;
                size_t root=noun?j-2:j,root_length=noun?7:6;
                if(reloq61_dictionary_exact(word+root,root_length)||
                   reloq_lexicon_find_override(overlay,word+root,root_length,&entry)==1)continue;
                unsigned char alternative[256],original[4096],candidate[4096];size_t a=0,b=0;
                /* A lowercase k also keeps a fully uppercase known word from
                   being misidentified as a newly spelled-out acronym. */
                memcpy(alternative,word,size);alternative[j+3]='k';
                /* The two comparison probes must not alter the sentence's
                 * prepared provider state or the stress of earlier words.
                 * Reuse a separate worker for this whole utterance. */
                if(!probe_worker)probe_worker=reloq61_worker_new(0x40000);
                void *worker=reloq61_worker_scope(probe_worker);
                int comparable=reloq_rules61_word(0x40000,word,size,original,sizeof original,&a)==1&&
                    reloq_rules61_word(0x40000,alternative,size,candidate,sizeof candidate,&b)==1;
                reloq61_worker_scope(worker);
                if(comparable&&german_waechs_phone_only(original,candidate))word[j+3]=alternative[j+3];
                break;
            }
        }
        i=end;
    }
    reloq61_worker_free(probe_worker);
    reloq_lexicon_resolver_scope(previous);reloq61_dictionary_resolver_release(resolver);
    return 0;
}
