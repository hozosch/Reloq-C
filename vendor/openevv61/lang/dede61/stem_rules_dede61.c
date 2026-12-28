#include "reloq61_spr_output.h"
#include "reloq61_german_final.h"
#include "reloq61_german_compounds.h"
#include "reloq_lexicon.h"
#include <stdlib.h>
#include <string.h>
extern const struct reloq_lexicon *reloq61_dictionary_overlay_current(void);
extern const struct reloq_lexicon_resolver *reloq61_dictionary_resolver(void);
extern void reloq61_dictionary_resolver_release(const struct reloq_lexicon_resolver *);
static const unsigned char alphabet[]={
#include "reloq61_german_alphabet.inc"
};
static _Thread_local struct reloq61_german_final_a final_a;
struct reloq61_german_final_a reloq61_german_final_scope(struct reloq61_german_final_a next)
{struct reloq61_german_final_a previous=final_a;final_a=next;return previous;}
void reloq61_german_final_dispose(struct reloq61_german_final_a scope)
{free(scope.entries);}
static size_t final_hash(int32_t phone,int32_t end)
{
    uint64_t h=(uint32_t)phone;
    h=(h^(uint32_t)end)*UINT64_C(0xc2b2ae3d27d4eb4f);
    return (size_t)(h^(h>>32));
}
static void final_insert(struct reloq61_german_final_entry *entries,size_t capacity,
    struct reloq61_german_final_entry entry)
{
    size_t at=final_hash(entry.phone,entry.end)&(capacity-1);
    while(entries[at].phone && (entries[at].phone!=entry.phone ||
        entries[at].end!=entry.end))
        at=(at+1)&(capacity-1);
    entries[at]=entry;
}
void reloq61_german_final_note(void *state,int32_t phone,int32_t end)
{
    if(final_a.failed||!phone)return;
    if(final_a.state!=state) {
        free(final_a.entries);
        final_a=(struct reloq61_german_final_a){.state=state};
    }
    if(!final_a.capacity || final_a.count>=final_a.capacity/2) {
        size_t capacity=final_a.capacity?final_a.capacity*2:16;
        if(capacity<final_a.capacity || capacity>SIZE_MAX/sizeof *final_a.entries)
            {final_a.failed=1;return;}
        struct reloq61_german_final_entry *entries=calloc(capacity,sizeof *entries);
        if(!entries){final_a.failed=1;return;}
        for(size_t i=0;i<final_a.capacity;++i)
            if(final_a.entries[i].phone)final_insert(entries,capacity,final_a.entries[i]);
        free(final_a.entries);final_a.entries=entries;final_a.capacity=capacity;
    }
    size_t at=final_hash(phone,end)&(final_a.capacity-1);
    while(final_a.entries[at].phone) {
        if(final_a.entries[at].phone==phone && final_a.entries[at].end==end)return;
        at=(at+1)&(final_a.capacity-1);
    }
    final_a.entries[at]=(struct reloq61_german_final_entry){phone,end};
    ++final_a.count;
}
int reloq61_german_final_matches(void *state,int32_t phone,int32_t end)
{
    if(final_a.state!=state||!phone||!final_a.capacity)return 0;
    size_t at=final_hash(phone,end)&(final_a.capacity-1);
    while(final_a.entries[at].phone) {
        if(final_a.entries[at].phone==phone && final_a.entries[at].end==end)return 1;
        at=(at+1)&(final_a.capacity-1);
    }
    return 0;
}
static int32_t left_of(const struct reloq61_spr_phone *p)
{return *EVV_AT(const int32_t *,p->node)&~3;}
static int begins_syllable(delta_state *d,const struct reloq61_spr_phone *p)
{
    delta_vars *v=EVV_AT(delta_vars *,d->vars);
    return (*EVV_AT(const int32_t *,left_of(p)+(v->fence_base+7)*4)&1)!=0;
}
static int syllable_stress(delta_state *d,const struct reloq61_spr_phone *p)
{
    int32_t node=vgetsc(d,0,0,left_of(p),7);
    while(node&&(*EVV_AT(const int32_t *,node)&2))node=vgetsc(d,0,0,node,7);
    if(!node)return -1;
    int16_t stress;memcpy(&stress,delta_record_field(&vstmtbl[7],0,TFLDS(EVV_AT(void *,node))),2);
    return stress;
}
static int input_symbol(delta_state *d,const struct reloq61_spr_phone *p)
{
    /* A phone at syllable onset also covers the leading .0/.1/.2 syntax.
     * Walk its input span rather than mistaking that marker for the vowel. */
    int32_t at=left_of(p);
    while(at&&at!=p->after) {
        int32_t node=vgetsc(d,0,0,at,1);
        if(!node)return -1;
        if(*EVV_AT(const int32_t *,node)&2){at=node;continue;}
        unsigned name=*(const unsigned char *)delta_record_field(&vstmtbl[1],0,TFLDS(EVV_AT(void *,node)));
        int c=name<sizeof alphabet?alphabet[name]:-1;
        if((c>='a'&&c<='z')||(c>='A'&&c<='Z'))return c;
        int32_t next=EVV_AT(const int32_t *,node)[1]&~3;
        if(next==at)break;
        at=next;
    }
    return -1;
}
static void put_phone(delta_state *d,const struct reloq61_spr_phone *p,uint8_t name)
{
    unsigned char record[20];vinitflds(d,2,record,&name);
    for(unsigned field=0;field<=11;++field)
        vmark(d,2,(uint8_t)field,left_of(p),p->after,
              delta_record_field(&vstmtbl[2],field,record));
}
static int ascii_letter(int c)
{return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||c>=0xc0;}
static int input_at(delta_state *d,int32_t *at,int back)
{
    int32_t node=vgetsc(d,back,0,*at,1);
    while(node&&(*EVV_AT(const int32_t *,node)&2))node=vgetsc(d,back,0,node,1);
    if(!node)return -1;
    unsigned name=*(const unsigned char *)delta_record_field(&vstmtbl[1],0,TFLDS(EVV_AT(void *,node)));
    *at=*EVV_AT(const int32_t *,node+(back?0:4))&~3;
    return name<sizeof alphabet?alphabet[name]:-1;
}
/* The native input retains positive ECI pauses as `p<ms>. A disabled
 * backtick is projected as a phonetic group instead, so it cannot match. */
static int explicit_pause_after(delta_state *d,int32_t at)
{
    if(input_at(d,&at,0)!='p')return 0;
    unsigned value=0,digits=0;
    for(unsigned i=0;i<128;++i) {
        int32_t next=at;int c=input_at(d,&next,0);
        if(c<'0'||c>'9')break;
        value=value*10+(unsigned)(c-'0');++digits;at=next;
        if(value>60000)return 0;
    }
    return digits && value>0;
}
/* A phone's input projection can start before its own grapheme. For example,
 * the final vowel in Kamera can share the span for "ra": inspecting only
 * the first letter sees r, not the final a. Keep phonetic uppercase A
 * distinct from a normal-text lowercase a. */
static int last_input_symbol(delta_state *d,const struct reloq61_spr_phone *p)
{
    int32_t at=p->after,left=left_of(p);
    for(unsigned i=0;i<128&&at&&at!=left;++i) {
        int32_t previous=at;int c=input_at(d,&at,1);
        if(c<0||at==previous)break;
        if((c>='a'&&c<='z')||(c>='A'&&c<='Z'))return c;
    }
    return -1;
}
static size_t word_spelling(delta_state *d,int32_t word_begin,unsigned char spelling[128],int *initial)
{
    int32_t start=word_begin,scan=start;
    for(unsigned i=0;i<127;++i) {
        int32_t previous=scan;int c=input_at(d,&previous,1);
        if(!ascii_letter(c))break;
        start=scan=previous;
    }
    int32_t first=vgetsc(d,0,0,start,1);
    while(first&&(*EVV_AT(const int32_t *,first)&2))first=vgetsc(d,0,0,first,1);
    unsigned first_case=first?*(const unsigned char *)delta_record_field(&vstmtbl[1],1,TFLDS(EVV_AT(void *,first))):0;
    size_t n=0;scan=start;*initial=0;
    while(n<127) {
        int c=input_at(d,&scan,0);if(!ascii_letter(c))break;
        if(!n)*initial=first_case==2&&((c>='a'&&c<='z')||c==0xe4||c==0xf6||c==0xfc)?c-32:c;
        spelling[n++]=(unsigned char)((c>='A'&&c<='Z')||c==0xc4||c==0xd6||c==0xdc?c+32:c);
    }
    spelling[n]=0;return n;
}
static void set_syllable_stress(delta_state *d,const struct reloq61_spr_phone *p,int16_t stress)
{
    int32_t syll=vgetsc(d,0,0,left_of(p),7);
    while(syll&&(*EVV_AT(const int32_t *,syll)&2))syll=vgetsc(d,0,0,syll,7);
    if(syll) {
        int32_t l=*EVV_AT(const int32_t *,syll)&~3;
        int32_t r=EVV_AT(const int32_t *,syll)[1]&~3;
        vmark(d,7,0,l,r,&stress);
    }
}
static void set_quantity(delta_state *d,const struct reloq61_spr_phone *p,uint8_t value)
{vmark(d,2,10,left_of(p),p->after,&value);}
static void repair_konzentrier(delta_state *d,int32_t word_begin,int32_t word_end,
    const unsigned char *spelling)
{
    if(!strstr((const char *)spelling,"konzentrier"))return;
    struct reloq61_spr_phone p[64];size_t count=0;int32_t scan=word_begin;
    while(scan&&scan!=word_end&&count<64&&reloq61_spr_phone_at(d,scan,&p[count]))
        scan=p[count++].after;
    for(size_t i=0;i+5<count;++i) {
        static const unsigned char pattern[]={5,38,22,17,43,22};
        unsigned j=0;
        while(j<6&&reloq61_spr_feature(d,p+i+j,0)==pattern[j])++j;
        if(j!=6)continue;
        put_phone(d,p+i+4,31);
        set_syllable_stress(d,p+i,0);
        return;
    }
}

static int word_has_user_entry(delta_state *d,int32_t word_begin,size_t length)
{
    /* Recover each character's case only for this word. The native spelling
     * scanner normalizes the letters, but an RLEX lookup is case-sensitive. */
    int32_t start=word_begin;
    if(!length||length>127)return 0;
    for(size_t i=0;i<length;++i) {
        int32_t previous=start;int c=input_at(d,&previous,1);
        if(!ascii_letter(c))break;
        start=previous;
    }
    unsigned char key[128];int32_t scan=start;
    for(size_t i=0;i<length;++i) {
        int32_t node=vgetsc(d,0,0,scan,1);
        while(node&&(*EVV_AT(const int32_t *,node)&2))node=vgetsc(d,0,0,node,1);
        unsigned letter_case=node?*(const unsigned char *)delta_record_field(&vstmtbl[1],1,TFLDS(EVV_AT(void *,node))):0;
        int c=input_at(d,&scan,0);
        if(c<0)return 0;
        key[i]=(unsigned char)(letter_case==2&&c>='a'&&c<='z'?c-32:c);
    }
    key[length]=0;
    const struct reloq_lexicon *overlay=reloq61_dictionary_overlay_current();
    if(overlay) {
        size_t low=0,high=overlay->override_count;
        while(low<high) {
            size_t middle=low+(high-low)/2;
            const struct reloq_lexicon_override *entry=overlay->overrides+middle;
            size_t common=entry->key_length<length?entry->key_length:length;
            int order=memcmp(entry->key,key,common);
            if(!order)order=(entry->key_length>length)-(entry->key_length<length);
            if(!order)return 1;
            if(order<0)low=middle+1;else high=middle;
        }
    }
    const struct reloq_lexicon_resolver *resolver=reloq61_dictionary_resolver();
    int found=resolver&&resolver->find&&resolver->find(resolver->context,key,length)!=NULL;
    reloq61_dictionary_resolver_release(resolver);
    return found;
}

int reloq_dede61_has_samt_override(void *state,int32_t start)
{
    return word_has_user_entry(state,start,4);
}

/* A user-provided pronunciation of the root remains authoritative even
 * when that root is part of a larger compound. */
static int orchester_has_user_root(void)
{
    static const unsigned char *const keys[]={(const unsigned char *)"orchester",(const unsigned char *)"Orchester"};
    const struct reloq_lexicon *overlay=reloq61_dictionary_overlay_current();
    const struct reloq_lexicon_resolver *resolver=reloq61_dictionary_resolver();
    int found=0;
    for(size_t i=0;i<sizeof keys/sizeof *keys&&!found;++i) {
        const struct reloq_lexicon_override *entry=NULL;
        if(overlay&&reloq_lexicon_find_override(overlay,keys[i],9,&entry)==1)found=1;
        if(!found&&resolver&&resolver->find&&resolver->find(resolver->context,keys[i],9))found=1;
    }
    reloq61_dictionary_resolver_release(resolver);
    return found;
}

/* The native reading of the Orchester root has a full e plus consonantal r
 * in its unstressed -er. Use the same reduced vowel as Fenster. Match the
 * actual phone sequence and leave caller dictionaries and SPR input intact. */
static void repair_orchester_ending(delta_state *d,int32_t begin,int32_t end,
    const unsigned char *spelling,int phonetic)
{
    if(phonetic||!strstr((const char *)spelling,"orchester"))return;
    size_t length=strlen((const char *)spelling);
    if(word_has_user_entry(d,begin,length)||orchester_has_user_root())return;
    struct reloq61_spr_phone p[128];size_t count=0;int32_t at=begin;
    while(at&&at!=end&&count<128&&reloq61_spr_phone_at(d,at,&p[count])) {
        if(p[count].after==at)break;
        at=p[count++].after;
    }
    if(at!=end)return;
    int stress=-1;
    for(size_t i=0;i+3<count;++i) {
        int next_stress=syllable_stress(d,p+i);
        if(next_stress>=0)stress=next_stress;
        unsigned vowel=reloq61_spr_feature(d,p+i+2,0),liquid=reloq61_spr_feature(d,p+i+3,0);
        if(i<4||stress!=0||reloq61_spr_feature(d,p+i-4,0)!=38||
           reloq61_spr_feature(d,p+i-3,0)!=25||
           (reloq61_spr_feature(d,p+i-2,0)!=5&&reloq61_spr_feature(d,p+i-2,0)!=13)||
           reloq61_spr_feature(d,p+i-1,0)!=31||reloq61_spr_feature(d,p+i,0)!=9||
           reloq61_spr_feature(d,p+i+1,0)!=3||(vowel!=30&&vowel!=31)||
           (liquid!=15&&liquid!=25)||begins_syllable(d,p+i+3))continue;
        /* Replace both segments by one vowel spanning their full source
         * range. Deleting the final segment alone can remove the word-end
         * boundary; preserve it in the new native statement instead. */
        unsigned char record[20],name=25;
        static const unsigned char vocalic[]={1,0,0,0,0,3,3,2,2,2,2};
        vinitflds(d,2,record,&name);
        for(unsigned field=1;field<=11;++field)
            *(unsigned char *)delta_record_field(&vstmtbl[2],field,record)=vocalic[field-1];
        delta_operand replacement={.ptr=record,.kind=2};
        if(!vins_tok(d,2,left_of(p+i+2),p[i+3].after,&replacement))return;
        return;
    }
}
/* The participle and its inflections must use the same reduced vowel in
 * öffentlich as veröffentlichen and Veröffentlichung. Match the native
 * phone sequence as well as the written stem, leaving other E sounds alone. */
static void repair_oeffentlich(delta_state *d,int32_t begin,int32_t end,
    const unsigned char *spelling,int phonetic)
{
    if(phonetic||!strstr((const char *)spelling,"\366ffentlich"))return;
    struct reloq61_spr_phone p[64];size_t count=0;int32_t at=begin;
    while(at&&at!=end&&count<64&&reloq61_spr_phone_at(d,at,&p[count])) {
        if(p[count].after==at)break;
        at=p[count++].after;
    }
    if(at!=end)return;
    static const unsigned char pattern[]={42,7,31,22,3,24,29,13};
    for(size_t i=0;i+sizeof pattern<=count;++i) {
        size_t j=0;while(j<sizeof pattern&&reloq61_spr_feature(d,p+i+j,0)==pattern[j])++j;
        if(j==sizeof pattern&&input_symbol(d,p+i+2)=='e')put_phone(d,p+i+2,43);
    }
}

/* In connected 81..89, the old planner adds a glottal onset to the A of
 * achtzig, independently of the onset on und. The explicit SPR form already
 * carries this onset. Restrict the repair to the complete /unt a x ts I x/
 * sequence, which also handles written and embedded numeric forms. */
static void repair_eighty_onset(delta_state *d,int32_t begin,int32_t end)
{
    struct reloq61_spr_phone p[64];size_t count=0;int32_t at=begin;
    while(at&&at!=end&&count<64&&reloq61_spr_phone_at(d,at,&p[count])) {
        if(p[count].after==at)break;
        at=p[count++].after;
    }
    if(at!=end)return;
    static const unsigned char pattern[]={36,22,3,34,14,17,29,13};
    for(size_t i=0;i+sizeof pattern<=count;++i) {
        size_t j=0;while(j<sizeof pattern&&reloq61_spr_feature(d,p+i+j,0)==pattern[j])++j;
        if(j==sizeof pattern&&begins_syllable(d,p+i+3)) {
            uint8_t onset=2;vmark(d,2,15,left_of(p+i+3),p[i+3].after,&onset);
        }
    }
}
static void note_final_a(delta_state *d,int32_t begin,int32_t end)
{
    int32_t at=begin;unsigned syllables=0;int stress=-1;
    struct reloq61_spr_phone p,last={0};
    while(at&&at!=end&&reloq61_spr_phone_at(d,at,&p)) {
        int next_stress=syllable_stress(d,&p);
        if(next_stress>=0){stress=next_stress;++syllables;}
        last=p;
        if(p.after==at)break;
        at=p.after;
    }
    if(at!=end||syllables<2||stress!=0||reloq61_spr_feature(d,&last,0)!=34||
       (input_symbol(d,&last)!='a'&&last_input_symbol(d,&last)!='a'))return;
    int32_t scan=last.after;
    for(unsigned i=0;i<4096&&scan;++i) {
        int c=input_at(d,&scan,0);
        if(c<0){scan=0;break;}
        /* These marks introduce a spoken boundary even when the next word
         * belongs to the same sentence. Keep adjacent words on the original
         * short-a path, and let the existing rules decide pause duration. */
        if(c=='?'||c=='!'||c==','||c==':'||c==';'||c==0x85||
           c=='('||c==')'||c=='-'||c==0x96||c==0x97) {scan=0;break;}
        if(c=='`' && explicit_pause_after(d,scan)) {scan=0;break;}
        if(c=='.') {
            int32_t following=scan;int next=input_at(d,&following,0);
            /* Do not treat a dot inside a domain or decimal-like token as
             * the end of a sentence merely because it follows an a. */
            if(next<0||(!ascii_letter(next)&&!(next>='0'&&next<='9'))) {scan=0;break;}
        }
        if(ascii_letter(c)||(c>='0'&&c<='9'))return;
    }
    if(scan)return;
    reloq61_german_final_note(d,last.node,last.after);
}
/* The previous number planner connected und without a glottal break for
 * these five units. Five, six and eight intentionally retain the break. */
static void repair_number_onset(delta_state *d,int32_t begin,int32_t end,
    const unsigned char *spelling)
{
    static const char *const units[]={"zweiund","dreiund","vierund","siebenund","neunund"};
    static const char *const tens[]={"zwanzig","drei\337ig","vierzig","f\374nfzig","sechzig","siebzig","achtzig","neunzig"};
    int numeric=0;
    for(size_t i=0;i<sizeof units/sizeof *units&&!numeric;++i) {
        size_t n=strlen(units[i]);
        if(strncmp((const char *)spelling,units[i],n))continue;
        if(!spelling[n])numeric=1;
        for(size_t j=0;j<sizeof tens/sizeof *tens;++j) {
            size_t length=strlen(tens[j]);
            if(!strncmp((const char *)spelling+n,tens[j],length)) {
                const char *ending=(const char *)spelling+n+length;
                /* The recognized cardinal can also be the first part of
                 * a compound, such as x64-Zweig. The trailing head must not
                 * disable the onset policy for the number itself. */
                if(!*ending||ascii_letter((unsigned char)*ending))numeric=1;
            }
        }
    }
    if(!numeric)return;
    struct reloq61_spr_phone u,n,t;
    if(reloq61_spr_phone_at(d,begin,&u)&&u.after!=end&&
       reloq61_spr_feature(d,&u,0)==36&&reloq61_spr_feature(d,&u,15)==2&&
       input_symbol(d,&u)=='u'&&reloq61_spr_phone_at(d,u.after,&n)&&
       reloq61_spr_feature(d,&n,0)==22&&reloq61_spr_phone_at(d,n.after,&t)&&
       reloq61_spr_feature(d,&t,0)==3) {
        uint8_t no_onset=0;
        vmark(d,2,15,left_of(&u),u.after,&no_onset);
    }
}
/* Make four's r a consonant when it immediately precedes und. The
 * source spelling is kept intact, including dictionary and index mapping. */
static void repair_four_liaison(delta_state *d,int32_t begin,int32_t end,
    const unsigned char *spelling)
{
    if(strncmp((const char *)spelling,"vierund",7))return;
    struct reloq61_spr_phone f,i,r;
    if(!reloq61_spr_phone_at(d,begin,&f)||reloq61_spr_feature(d,&f,0)!=7||
       !reloq61_spr_phone_at(d,f.after,&i)||reloq61_spr_feature(d,&i,0)!=28||
       !reloq61_spr_phone_at(d,i.after,&r)||reloq61_spr_feature(d,&r,0)!=25||
       r.after!=end)return;
    put_phone(d,&r,15);
}
/* Long /o/ in a closed -os syllable was kept full in the old planner.
 * Short /O/ is a different phone and must retain its original quantity. */
static void repair_closed_o(delta_state *d,int32_t begin,int32_t end)
{
    int32_t at=begin;struct reloq61_spr_phone p,next;
    while(at&&at!=end&&reloq61_spr_phone_at(d,at,&p)) {
        if(reloq61_spr_feature(d,&p,0)==37&&reloq61_spr_feature(d,&p,10)==2&&
           p.after!=end&&reloq61_spr_phone_at(d,p.after,&next)&&
           reloq61_spr_feature(d,&next,0)==9&&!begins_syllable(d,&next))
            set_quantity(d,&p,1);
        if(p.after==at)break;
        at=p.after;
    }
}
/* These two recorded adjective roots are not nominal -s plurals. Their
 * inflected native forms already have the requested root stress. */
static void repair_os_adjective(delta_state *d,int32_t begin,int32_t end,
    const unsigned char *spelling)
{
    int famos=!strcmp((const char *)spelling,"famos");
    int rigoros=!strcmp((const char *)spelling,"rigoros");
    if(!famos&&!rigoros)return;
    struct reloq61_spr_phone p[16];size_t n=0;int32_t at=begin;
    while(at&&at!=end&&n<16&&reloq61_spr_phone_at(d,at,&p[n]))at=p[n++].after;
    if(famos&&n==5&&reloq61_spr_feature(d,p,0)==7&&
       reloq61_spr_feature(d,p+1,0)==33&&reloq61_spr_feature(d,p+2,0)==21&&
       reloq61_spr_feature(d,p+3,0)==37&&reloq61_spr_feature(d,p+4,0)==9) {
        put_phone(d,p+1,34);set_syllable_stress(d,p,0);
        set_syllable_stress(d,p+2,1);set_quantity(d,p+3,1);
    } else if(rigoros&&n==7&&reloq61_spr_feature(d,p,0)==15&&
       reloq61_spr_feature(d,p+1,0)==28&&reloq61_spr_feature(d,p+2,0)==6&&
       reloq61_spr_feature(d,p+3,0)==37&&reloq61_spr_feature(d,p+4,0)==15&&
       reloq61_spr_feature(d,p+5,0)==37&&reloq61_spr_feature(d,p+6,0)==9) {
        set_syllable_stress(d,p,2);set_quantity(d,p+1,2);
        set_syllable_stress(d,p+4,1);set_quantity(d,p+5,1);
    }
}

/* Bare, capitalized nominal forms of these productive prefix families
 * carried prefix stress in the previous German planner. Verbal -en forms
 * and compounds with a longer head keep the native stress. */
static int nominal_prefix_head(const char *head,int over)
{
    static const char *const under[]={"arm","arzt","druck","gang","g\344ng","grenz",
        "grund","halt","holz","hos","lag","last","leib","lipp","mann","punkt",
        "rang","richt","rock","satz","schicht","schied","stuf","text","ton","welt","woll","zahl"};
    static const char *const upper[]={"all","druck","fahrt","fall","f\344ll","flug",
        "fluss","gab","griff","gr\366\337","hand","hang","hitz","last","lauf","l\344uf","l\344uft",
        "macht","mensch","mut","nahm","nam","rest","rund","satz","schall",
        "schrift","sicht","trag","tritt","weg","zeugt"};
    const char *const *roots=over?upper:under;
    size_t count=over?sizeof upper/sizeof *upper:sizeof under/sizeof *under;
    static const char *const endings[]={"","s","es","e"};
    for(size_t i=0;i<count;++i) {
        size_t n=strlen(roots[i]);
        if(strncmp(head,roots[i],n))continue;
        for(size_t j=0;j<sizeof endings/sizeof *endings;++j)
            if(!strcmp(head+n,endings[j]))return 1;
    }
    return 0;
}
static void repair_nominal_prefix(delta_state *d,int32_t begin,int32_t end,
    const unsigned char *spelling,int initial)
{
    int over=initial==0xdc&&!strncmp((const char *)spelling,"\374ber",4);
    int under=initial=='U'&&!strncmp((const char *)spelling,"unter",5);
    if((!over&&!under)||!nominal_prefix_head((const char *)spelling+(over?4:5),over))return;
    struct reloq61_spr_phone p[64];size_t count=0;int32_t at=begin;
    while(at&&at!=end&&count<64&&reloq61_spr_phone_at(d,at,&p[count]))at=p[count++].after;
    if(at!=end||count<4||reloq61_spr_feature(d,p,0)!=(over?39u:36u)||
       reloq61_spr_feature(d,p+1,0)!=(over?2u:22u)||syllable_stress(d,p)!=0)return;
    int found=0;
    for(size_t i=1;i<count;++i)
        if(syllable_stress(d,p+i)==1){set_syllable_stress(d,p+i,2);found=1;}
    if(found)set_syllable_stress(d,p,1);
}
/* Native compound analysis can split ch as c + h when a following
 * constituent starts with aus-. Repair that particular phone boundary
 * only when the spelling and the k-h-au graph both establish the split. */
static void repair_ch_compound(delta_state *d,int32_t begin,int32_t end,
    const unsigned char *spelling)
{
    static const char *const roots[]={"sprach","such","fach","bauch"};
    size_t root=0;int short_a=0;
    for(size_t i=0;i<sizeof roots/sizeof *roots;++i) {
        size_t n=strlen(roots[i]);
        if(!strncmp((const char *)spelling,roots[i],n)&&
           !strncmp((const char *)spelling+n,"auswahl",7)) {
            root=n;short_a=i==2;break;
        }
    }
    if(!root)return;
    struct reloq61_spr_phone p[32];size_t count=0;int32_t at=begin;
    while(at&&at!=end&&count<32&&reloq61_spr_phone_at(d,at,&p[count]))at=p[count++].after;
    if(!count||at!=end)return;
    /* The two constituents are generated separately. Their boundary is
     * already visible in spelling, but the later phones do not exist yet. */
    if(reloq61_spr_feature(d,p+count-1,0)==5 && input_symbol(d,p+count-1)=='c') {
        if(short_a&&count>=2&&reloq61_spr_feature(d,p+count-2,0)==33)
            put_phone(d,p+count-2,34);
        put_phone(d,p+count-1,14);
    } else if(count>=2&&reloq61_spr_feature(d,p,0)==20&&
              reloq61_spr_feature(d,p+1,0)==45&&input_symbol(d,p)=='h') {
        int32_t previous=vgetsc(d,1,0,left_of(p),2);
        while(previous&&(*EVV_AT(const int32_t *,previous)&2))previous=vgetsc(d,1,0,previous,2);
        if(previous) {
            struct reloq61_spr_phone prev={previous,EVV_AT(const int32_t *,previous)[1]&~3};
            if(reloq61_spr_feature(d,&prev,0)==14) {
                vdel_2pt(d,2,left_of(p),p->after);
                uint8_t onset=2;
                vmark(d,2,15,left_of(p+1),p[1].after,&onset);
            }
        }
    }
}
static int previous_phone(delta_state *d,const struct reloq61_spr_phone *p,
    struct reloq61_spr_phone *previous)
{
    int32_t node=vgetsc(d,1,0,left_of(p),2);
    while(node&&(*EVV_AT(const int32_t *,node)&2))node=vgetsc(d,1,0,node,2);
    if(!node)return 0;
    *previous=(struct reloq61_spr_phone){node,EVV_AT(const int32_t *,node)[1]&~3};
    return previous->after!=0;
}

/* SPR has no separate flag for a glottal onset. Match the phones just
 * before /Unt/. At this point /aj/ and /oj/ are still single phones.
 * The established joins after zwei, drei and sieben can span groups.
 * The neun join and the onsets after five, six and eight are internal
 * to a compound. In particular, keep "neun und vierzig" separate. */
static void phonetic_number_onset(delta_state *d,const struct reloq61_spr_phone *u,
                                  size_t preceding)
{
    static const struct {
        uint8_t onset, length, within_word, reversed[5];
    } units[]={
        {0,3,0,{44,8,17}},     /* zwei */
        {0,3,0,{44,15,4}},     /* drei */
        {0,5,0,{22,43,2,28,10}}, /* sieben */
        {0,3,1,{22,46,22}},    /* neun */
        {2,4,1,{7,22,40,7}},   /* fünf */
        {2,4,1,{9,5,31,10}},   /* sechs */
        {2,3,1,{3,14,34}}      /* acht */
    };
    unsigned onset=reloq61_spr_feature(d,u,15);
    if(onset!=0&&onset!=2)return;
    struct reloq61_spr_phone n,t;
    if(!reloq61_spr_phone_at(d,u->after,&n)||reloq61_spr_feature(d,&n,0)!=22||
       !reloq61_spr_phone_at(d,n.after,&t)||reloq61_spr_feature(d,&t,0)!=3)return;
    int32_t left=left_of(u);
    delta_vars *v=EVV_AT(delta_vars *,d->vars);
    int boundary=*EVV_AT(const int32_t *,left+(v->fence_base+4)*4)&1;
    for(size_t i=0;i<sizeof units/sizeof *units;++i) {
        if(onset==units[i].onset)continue;
        if(units[i].within_word&&(boundary||preceding<units[i].length))continue;
        struct reloq61_spr_phone current=*u,previous;
        size_t j=0;
        while(j<units[i].length&&previous_phone(d,&current,&previous)&&
              reloq61_spr_feature(d,&previous,0)==units[i].reversed[j]) {
            current=previous;
            ++j;
        }
        if(j==units[i].length) {
            uint8_t value=units[i].onset;
            vmark(d,2,15,left,u->after,&value);
            return;
        }
    }
}
/* Preserve native text vowel quantity for equivalent explicit phonemes.
 * Stress belongs to the syllable onset, so propagate it to later phones. */
static void phonetic_quantity(delta_state *d,int32_t begin,int32_t end)
{
    int32_t at=begin;
    int32_t first=vgetsc(d,0,0,at,1);
    while(first&&(*EVV_AT(const int32_t *,first)&2))first=vgetsc(d,0,0,first,1);
    if(!first)return;
    unsigned name=*(const unsigned char *)delta_record_field(&vstmtbl[1],0,TFLDS(EVV_AT(void *,first)));
    if(name>=sizeof alphabet||alphabet[name]!='`')return;
    /* Two linear passes avoid both a fixed phone limit and a quadratic
     * search for a later primary stress in long phonetic groups. */
    size_t count=0,last_primary=SIZE_MAX;
    int current_stress=-1;struct reloq61_spr_phone phone;
    while(at&&at!=end&&reloq61_spr_phone_at(d,at,&phone)) {
        int onset_stress=syllable_stress(d,&phone);
        if(onset_stress>=0)current_stress=onset_stress;
        if(current_stress==1)last_primary=count;
        ++count;
        if(phone.after==at)break;
        at=phone.after;
    }
    int primary_before=0,previous_vowel=0;current_stress=-1;at=begin;
    for(size_t i=0;i<count&&at&&at!=end&&reloq61_spr_phone_at(d,at,&phone);++i) {
        const struct reloq61_spr_phone *p=&phone;
        int onset_stress=syllable_stress(d,p);
        if(onset_stress>=0)current_stress=onset_stress;
        unsigned id=reloq61_spr_feature(d,p,0),length=reloq61_spr_feature(d,p,10);
        int symbol=input_symbol(d,p),primary_after=last_primary!=SIZE_MAX&&last_primary>i;
        struct reloq61_spr_phone next;
        int same_right=i+1<count&&p->after!=end&&
            reloq61_spr_phone_at(d,p->after,&next)&&!begins_syllable(d,&next);
        /* After a vowel, the onset of an unstressed hiatus such as the
         * final syllable in Gabriel stays short in the text path. */
        int hiatus=previous_vowel&&begins_syllable(d,p);
        int full=(current_stress==2&&(same_right||(primary_before&&!primary_after))) ||
                 (current_stress==0&&same_right&&!hiatus);
        if(id==36)phonetic_number_onset(d,p,i);
        if(id==34&&symbol=='a'&&!reloq61_spr_feature(d,p,14))
            put_phone(d,p,33);
        else if(full&&length==2&&(id==28||id==30||id==35||id==37||id==39||id==41)) {
            uint8_t long_value=1;vmark(d,2,10,left_of(p),p->after,&long_value);
        }
        if(current_stress==1)primary_before=1;
        previous_vowel=reloq61_spr_feature(d,p,1)==1;
        if(p->after==at)break;
        at=p->after;
    }
}
void reloq_dede61_repair_stem(void *state,int32_t begin,int32_t end)
{
    delta_state *d=state;
    int32_t first=vgetsc(d,0,0,begin,1);
    while(first&&(*EVV_AT(const int32_t *,first)&2))first=vgetsc(d,0,0,first,1);
    unsigned name=first?*(const unsigned char *)delta_record_field(&vstmtbl[1],0,TFLDS(EVV_AT(void *,first))):0;
    int phonetic=name<sizeof alphabet&&alphabet[name]=='`';
    phonetic_quantity(d,begin,end);
    int32_t repair_begin,repair_end;
    memcpy(&repair_begin,(const unsigned char *)state+DG_BASE+584,4);
    memcpy(&repair_end,(const unsigned char *)state+DG_BASE+592,4);
    if(!repair_begin||!repair_end)return;
    unsigned char spelling[128];int initial;
    word_spelling(d,repair_begin,spelling,&initial);
    repair_konzentrier(d,repair_begin,repair_end,spelling);
    repair_orchester_ending(d,repair_begin,repair_end,spelling,phonetic);
    repair_oeffentlich(d,repair_begin,repair_end,spelling,phonetic);
    repair_eighty_onset(d,repair_begin,repair_end);
    repair_os_adjective(d,repair_begin,repair_end,spelling);
    repair_nominal_prefix(d,repair_begin,repair_end,spelling,initial);
    repair_four_liaison(d,repair_begin,repair_end,spelling);
    repair_number_onset(d,repair_begin,repair_end,spelling);
    repair_closed_o(d,repair_begin,repair_end);
    repair_ch_compound(d,repair_begin,repair_end,spelling);
    note_final_a(d,repair_begin,repair_end);
}

/* Keep one immutable set of entries for stem lookup and for the complete
 * constituents that the compound pass sees before suffix stripping. */
static const struct reloq_lexicon_override *german_computer_term(const char *key)
{
#define GERMAN_TERM(k, v) {(const unsigned char *)(k), sizeof(k)-1, (const unsigned char *)(v), sizeof(v)-1}
    static const struct reloq_lexicon_override terms[]={
#include "computer_terms_dede61.inc"
    };
#undef GERMAN_TERM
    size_t lo=0,hi=sizeof terms/sizeof *terms;
    while(lo<hi) {
        size_t mid=lo+(hi-lo)/2;
        int order=strcmp(key,(const char *)terms[mid].key);
        if(!order)return &terms[mid];
        if(order<0)hi=mid;
        else lo=mid+1;
    }
    return NULL;
}

const struct reloq_lexicon_override *reloq61_german_computer_part(
    const unsigned char *word,size_t length)
{
    char key[64];
    if(!length||length>=sizeof key)return NULL;
    for(size_t i=0;i<length;++i) {
        unsigned char c=word[i];
        if(c>='A'&&c<='Z')c+='a'-'A';
        if(c<'a'||c>'z')return NULL;
        key[i]=(char)c;
    }
    key[length]=0;
    return german_computer_term(key);
}

/* A dictionary entry at the end of a word is a complete root only after
 * an approved left constituent. In particular, "Abuser" is not Ab + User. */
static int computer_head_context(delta_state *d,int32_t left,const char *stem)
{
    unsigned char word[RELOQ61_COMPOUND_CAPACITY];
    size_t length=strlen(stem);
    if(length>=sizeof word)return 0;
    size_t end=sizeof word-length,at=end;
    memcpy(word+end,stem,length);
    while(at) {
        int c=input_at(d,&left,1);
        if(!ascii_letter(c))break;
        word[--at]=(unsigned char)c;
    }
    return at>0&&at<end&&reloq61_german_computer_boundary(word+at,sizeof word-at)==end-at;
}

/* Keep the short u even when a symbol expands to plus and no community
 * dictionary is installed. Provide explicit syllable boundaries before
 * morphology can strip the end of "screen" as a German verb suffix. */
const char *reloq_dede61_root_reading(const char *stem,delta_state *d,int32_t left,int32_t right)
{
    switch (*stem) {
    case 'a':
        /* Store by itself can also be the German word for a curtain. */
        if (!strcmp(stem, "appstore")) return "`[.1Ep.2stor]";
        break;
    case 'd':
        /* Retain the unstressed glide of the isolated noun in Chatdialog. */
        if (!strcmp(stem,"dialog")&&computer_head_context(d,left,stem))return "`[.0djA.1lok]";
        /* Retain g before -er. Final devoicing supplies k in Duisburg. */
        if (!strcmp(stem, "duisburg")) return "`[.1dys.2bUrg]";
        break;
    case 'e':
        /* Eber + hart has the same onset and stress as Eberhard. */
        if (!strcmp(stem, "eberhart")) return "`[.1e.0bR.2hArt]";
        if (!strcmp(stem, "eberharts")) return "`[.1e.0bR.2hArts]";
        break;
    case 'o':
        /* In Outputdatei the parser can ask for out and put separately.
         * Do not give unrelated German words beginning with ou this vowel. */
        if (!strcmp(stem,"out") && input_at(d,&right,0)=='p' &&
            input_at(d,&right,0)=='u' && input_at(d,&right,0)=='t')
            return "`[.1'aw't]";
        break;
    case 'p':
        if (!strcmp(stem, "pirmasens")) return "`[.1pIr.0mA.2zEns]";
        if (!strcmp(stem, "plus")) return "`[.1plUs]";
        break;
    case 's':
        /* Keep the same vowel length as in the explicitly separated form. */
        if (!strcmp(stem,"software")&&vgetsc(d,0,0,right,3))return "`[.1sOft.0ver]";
        if (!strcmp(stem, "soest")) return "`[.1zost]";
        break;
    case 't':
        if (!strcmp(stem, "touchscreen")) return "`[.1tAC.2skrin]";
        if (!strcmp(stem, "touchscreens")) return "`[.1tAC.2skrins]";
        break;
    case 'm':
        if (!strcmp(stem, "multitouch")) return "`[.1mUl.0ti.2tAC]";
        if (!strcmp(stem, "multitouchscreen")) return "`[.1mUl.0ti.2tAC.0skrin]";
        if (!strcmp(stem, "multitouchscreens")) return "`[.1mUl.0ti.2tAC.0skrins]";
        break;
    }
    const struct reloq_lexicon_override *term=german_computer_term(stem);
    if(!term)return NULL;
    /* The analyzer also tries partial roots. Avoid applying App inside
     * Appel / Appenzell or user to the tail of another word. */
    if(!strcmp(stem,"app")) {
        int next=input_at(d,&right,0);
        if(next=='e') {
            int tail=input_at(d,&right,0);
            if(tail=='l'||tail=='t'||(tail=='n'&&input_at(d,&right,0)=='z'))
                return NULL;
        }
    }
    if((!strcmp(stem,"user")||!strcmp(stem,"users"))&&
       !computer_head_context(d,left,stem)&&ascii_letter(input_at(d,&left,1)))return NULL;
    return (const char *)term->spr;
}
