/* The user dictionary: words the caller wants said its own way.
 *
 * Three dictionaries are kept, one per volume, and a small object holds
 * the three together. Every method of that holder is the same shape: if
 * the holder is broken, answer with what broke it; otherwise hand the
 * question to the volume asked for. It does not check the volume number,
 * so a fourth one would read past the end of the three, which is what the
 * original does.
 *
 * A dictionary is a hash table from word to replacement, read from a
 * plain text file: a word, a tab, and what to say instead. Both halves
 * are checked character by character against what the stream's first
 * field can name, so a line with anything unsayable in it is dropped
 * whole rather than half-read.
 *
 * A lookup does not just answer; it rewrites the spine in place, taking
 * the word out and putting the replacement in. The word it took out is
 * kept so that the undo can put it back, which is the only reason a
 * dictionary carries any state between calls.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <sys/stat.h>
#include "delta.h"
#include "eci_objects.h"
#include "eci_synththread.h"
#include "evv_abi.h"
#include "klatt_lang.h"
#include "reloq_lexicon.h"
#include "reloq61.h"
#include "reloq_state_names.h"

/* The language module's own handle, which is where the current dictionary
   and the stream it works in are kept. */

#define DT_LANG(d)      EVV_AT(DeltaLang *, (d)->dlang)
#define DL_CURRENT(l)   ((l)->current)
#define DL_STREAM(l)    ((l)->stream)

/* Which side of the machine wants to hear that the spine moved. */
#define OWNER_MOVED(d) (EVV_AT(delta_owner *, (d)->owner)->changed)

/* What comes back. Nought is the only good answer; the rest say what went
   wrong, and the holder hands its own out in place of asking a volume. */
#define UD_OK        0
#define UD_NO_FILE   1
#define UD_NO_MEMORY 2
#define UD_NO_SPINE  3
#define UD_NO_TABLE  4
#define UD_NOT_FOUND 5

/* How the state word reads: one when a table has been made and nothing
   put in it, two once something has. */
#define UD_FRESH   1
#define UD_CHANGED 2

/* How big a table to ask for when nothing better is known, and how many
   bytes of file one entry is reckoned to take. */
#define UD_DEFAULT_BUCKETS 0x100
#define UD_BYTES_PER_ENTRY 15

/* What one line, one word and one replacement are allowed to run to. */
#define UD_LINE_ROOM 0x2c0
#define UD_WORD_MAX  0x80
#define UD_XLAT_MAX  0x200

/* The undo must retain every supported Root/RLEX key, including the NUL.
 * A shorter buffer silently omitted valid keys of 80..127 bytes. */
#define UD_LAST_ROOM (UD_WORD_MAX+1)

/* How many volumes the holder makes. */
#define UD_VOLUMES 3

typedef struct UserDict {
    char     path[0x108];   /* +0x000, what it was told to load */
    void    *hash;          /* +0x108 */
    int32_t  state;         /* +0x10c */
    HashIter iter;          /* +0x110, one walk at a time, so it lives here.
                               Sized by eci_objects.h rather than by IBM's
                               twelve bytes, which is short by half where a
                               pointer is eight and wrote over `last'. */
    char     last[UD_LAST_ROOM];  /* the word a lookup took out */
    int32_t  unknown_16c;
} UserDict;

/* Immutable lexical data may outlive a native machine reset while the own
 * planner finishes an active scope. It owns its strings and records. */
typedef struct LexicalView {
    struct reloq_lexicon_resolver resolver;
    struct reloq_lexicon_override *records;
    char *strings;
    size_t count;
    size_t main_count;
    unsigned references;
} LexicalView;
static void lexical_view_release(LexicalView *view)
{
    if(view&&!--view->references){free(view->records);free(view->strings);free(view);}
}
void reloq61_dictionary_resolver_release(const struct reloq_lexicon_resolver *resolver)
{
    if(resolver)lexical_view_release(resolver->context);
}

typedef struct DictionarySet {
    UserDict             *vol[UD_VOLUMES];  /* +0x00 */
    struct DictionarySet **home;            /* +0x0c, where the current one
                                               is recorded */
    delta_state          *machine;          /* +0x10 */
    int32_t               status;           /* +0x14 */
    UserDict             *words;           /* case-folded lexical Root entries */
    UserDict             *main_words;      /* exact-case Main pronunciations */
    UserDict             *overlay_words;   /* owner-scoped supplemental Root entries */
    UserDict             *last_lookup[UD_VOLUMES];
    LexicalView *lexical_view;
    /* Input graph anchors for dictionary replacements in this utterance.
     * The low bit marks a pronunciation whose /r/ belongs to its vowel;
     * anchors are aligned. */
    int32_t *spr_origins;
    size_t spr_origin_count,spr_origin_capacity;
    /* A merged snapshot records which two-letter entries were explicitly
     * supplied by its owner. Unmarked directories remain fully personal. */
    int community_context;
    unsigned char personal_context[26*26];
} DictionarySet;

static _Thread_local struct reloq61_dictionary_filter context_filter;
struct reloq61_dictionary_filter reloq61_dictionary_filter_scope(struct reloq61_dictionary_filter next)
{
    struct reloq61_dictionary_filter previous=context_filter;context_filter=next;return previous;
}
void reloq61_dictionary_context_origin(void *set,int community,const unsigned char personal[26*26])
{
    DictionarySet *s=set;if(!s)return;
    s->community_context=community;
    if(personal)memcpy(s->personal_context,personal,sizeof s->personal_context);
    else memset(s->personal_context,0,sizeof s->personal_context);
}
int reloq61_dictionary_context_community(void *set)
{
    DictionarySet *s=set;return s&&s->community_context;
}
int reloq61_dictionary_context_personal(void *set,unsigned char first,unsigned char second)
{
    DictionarySet *s=set;
    if(!s||first<'A'||first>'Z'||second<'A'||second>'Z')return 0;
    return s->personal_context[(first-'A')*26+(second-'A')]!=0;
}

static void dictionary_note_origin(DictionarySet *s,int32_t at,int protect_rhotic)
{
    if(!s||!at)return;
    if(s->spr_origin_count==s->spr_origin_capacity) {
        size_t n=s->spr_origin_capacity?s->spr_origin_capacity*2:16;
        if(n<s->spr_origin_capacity||n>SIZE_MAX/sizeof *s->spr_origins)return;
        void *p=realloc(s->spr_origins,n*sizeof *s->spr_origins);
        if(!p)return;
        s->spr_origins=p;s->spr_origin_capacity=n;
    }
    s->spr_origins[s->spr_origin_count++]=(at&~3)|(protect_rhotic?1:0);
}

/* A phonetic dictionary spelling can encode either /or/ or a genuinely
 * independent /aw/ followed by r as c + r in successive syllables. Where
 * the source has one unambiguous aw-r spelling and the replacement has one
 * such transition, keep the aw correction. Ambiguous spellings retain the
 * r-coloured pronunciation's original level. */
static int dictionary_protect_rhotic(const char *source,const char *xlat)
{
    if(!source||!xlat||!strstr(xlat,"`["))return 0;
    unsigned spelled_aw_r=0,transitions=0;
    for(const unsigned char *p=(const unsigned char *)source;*p;++p) {
        if(tolower(p[0])!='a' || !p[1] || tolower(p[1])!='w')continue;
        const unsigned char *next=p+2;
        while(*next=='-')++next;
        if(tolower(*next)=='r')++spelled_aw_r;
    }
    for(const unsigned char *p=(const unsigned char *)xlat;*p;++p) {
        if((*p!='c'&&*p!='o') || p[1]!='.' || !p[2] || !p[3])continue;
        if(p[2]>='0'&&p[2]<='9'&&p[3]=='r')++transitions;
    }
    return !(spelled_aw_r==1 && transitions==1);
}

static void dictionary_undo_spr(DictionarySet *s,int32_t at)
{
    if(!s)return;
    for(size_t i=s->spr_origin_count;i>0;--i) {
        if((s->spr_origins[i-1]&~3)==(at&~3)) {
            s->spr_origins[i-1]=s->spr_origins[--s->spr_origin_count];
            return;
        }
    }
}

int reloq61_dictionary_spr_origin(delta_state *d,int32_t word,int32_t morph)
{
    if(!d||!d->dlang)return 0;
    DictionarySet *s=DL_CURRENT(DT_LANG(d));
    if(!s)return 0;
    for(size_t i=s->spr_origin_count;i>0;--i)
        if((s->spr_origins[i-1]&~3)==morph)return (s->spr_origins[i-1]&1)!=0;
    for(size_t i=s->spr_origin_count;i>0;--i)
        if((s->spr_origins[i-1]&~3)==word)return (s->spr_origins[i-1]&1)!=0;
    return 0;
}

static _Thread_local int main_text_analyzed;
int reloq61_dictionary_text_scope(int normalized)
{
    int previous=main_text_analyzed;main_text_analyzed=normalized;return previous;
}

/* What a caller has to allocate for one. Only this file knows what is in it. */
const uint32_t ds_bytes = sizeof(DictionarySet);

/* Whether it managed to open its volumes. */
int32_t ds_failed(const DictionarySet *s)
{
    return s->status;
}

extern void *cpp_new(uint32_t n) MANGLED("??2@YAPAXI@Z");
extern void  cpp_delete(void *p) MANGLED("??3@YAXPAX@Z");

extern int32_t fileFindInPath(const char *name, char *out);

extern void    *hashNew(int32_t want, int32_t ownsKeys, int32_t wantPrime);
extern int32_t  hashDelete(void *table, int32_t freeKeys, int32_t freeValues);
extern int32_t  hashInsertString(void *table, char *key, void *value);
extern void    *hashLookupString(void *table, const char *key);
extern int32_t  hashDeleteString(void *table, const char *key,
                                 int32_t freeKey, int32_t freeValue);
extern int32_t  hashIterConstruct(void *iter, void *table);
extern int32_t  hashIterNext(void *iter);
extern const char *hashIterString(void *iter);
extern void    *hashIterRef(void *iter);

extern int         num_streams(delta_state *d);
extern const char *stream_name(int8_t f);
extern int         single_letter_stream(int8_t f);
extern int   sync_in_stm(delta_state *d, int8_t f, int32_t at);
extern int   del_two_point(delta_state *d, int8_t f, int32_t l, int32_t r);
extern char *extract_string(delta_state *d, int8_t f, int32_t l, int32_t r,
                            char *out, int32_t max);
extern int syncmark_equ(int32_t l,int32_t r);
extern int is_token_next(delta_state *d,int8_t f,int32_t at);
extern int32_t next_token(delta_state *d,int8_t f,int32_t at);
extern int32_t sync_to_right(delta_state *d,int8_t f,int32_t at);
extern int32_t sync_to_left(delta_state *d,int8_t f,int32_t at);
extern int32_t prev_token(int8_t f,int32_t at);
extern int is_token_prev(int8_t f,int32_t at);
extern char *field_value(int8_t f,void *tok,int32_t fld);
extern int   insert_string(delta_state *d, int8_t f, int32_t at,
                           const char *s);
extern int   non_unique_value(delta_state *d, int8_t f, int32_t fld,
                              const char *s, const char **out_name,
                              void **out_value);

THIS UserDict *ud_ctor(UserDict *u);
THIS void      ud_dtor(UserDict *u);
THIS int32_t   ud_buildHashTable(UserDict *u, uint32_t want);
THIS int32_t   ud_addOneEntry(UserDict *u, const char *word,
                              const char *xlat);
THIS int32_t   ud_loadDictionary(UserDict *u, delta_state *d,
                                 const char *name);
THIS int32_t   ud_saveDictionary(UserDict *u, const char *name);
THIS int32_t   ud_update(UserDict *u, const char *word, const char *xlat);
THIS const char *ud_lookup(UserDict *u, const char *word);
THIS int32_t   ud_findFirst(UserDict *u, const char **word,
                            const char **xlat);
THIS int32_t   ud_findNext(UserDict *u, const char **word,
                           const char **xlat);
THIS int32_t   ud_lookupAndTranslate(UserDict *u, delta_state *d,
                                     int32_t l, int32_t r);
THIS int32_t   ud_lookupUndo(UserDict *u, delta_state *d,
                             int32_t l, int32_t r);


/* ---- one dictionary -------------------------------------------------- */

/* Nothing loaded, no table, nothing to undo. */
THIS UserDict *ud_ctor(UserDict *u)
{
    u->hash    = 0;
    u->state   = 0;
    u->path[0] = 0;
    u->last[0] = 0;
    return u;
}

THIS UserDict *ud_ctor_sized(UserDict *u, uint32_t want)
{
    ud_ctor(u);
    ud_buildHashTable(u, want);
    return u;
}

THIS UserDict *ud_ctor_load(UserDict *u, delta_state *d, const char *name)
{
    ud_ctor(u);
    ud_loadDictionary(u, d, name);
    return u;
}

THIS void ud_dtor(UserDict *u)
{
    hashDelete(u->hash, 1, 1);
}

/* A table of the size asked for, or a default when nothing was asked. */
THIS int32_t ud_buildHashTable(UserDict *u, uint32_t want)
{
    int32_t n = want ? (int32_t)want : UD_DEFAULT_BUCKETS;

    u->hash = hashNew(n, 1, 1);
    if (u->hash == 0)
        return 0;

    u->state = UD_FRESH;
    return 1;
}

/* Where the file is and how big it is, or minus one if it is not there.

   A name too long for the caller's buffer, or for the one the name is kept
   in afterwards, is not there either, which is ours rather than IBM's: the
   search copies a name it finds straight into a buffer of 0x108 bytes, so a
   longer path handed to eciLoadDict wrote past the end of the stack. Windows
   allows a path far longer than that, and a screen reader's profile folder
   is not something its user chose the length of. */
THIS long ud_findDictFile(UserDict *u, const char *name, char *out)
{
    struct stat st;

    if (name == 0 || strlen(name) >= sizeof u->path)
        return -1;
    if (!fileFindInPath(name, out))
        return -1;
    if (stat(out, &st) != 0)
        return -1;
    return (long)st.st_size;
}

/* One line, or nothing once the file has run out. A line read on the way
   to the end of file is dropped rather than used, which loses a last line
   that has no newline after it. */
THIS int32_t ud_readNextLine(UserDict *u, FILE *f, char *line)
{
    (void)u;
    if (feof(f))
        return 0;
    fgets(line, UD_LINE_ROOM, f);
    if (feof(f))
        return 0;
    return line[0] != 0;
}

/* A byte's acceptance only depends on the active language stream. Compute
   it once per dictionary load rather than search the character-name table
   for each byte of every entry. See ReLoq-C issue 83 (daiverd). */
static void ud_legalBytes(delta_state *d, unsigned char legal[256])
{
    int8_t stream = DL_STREAM(DT_LANG(d));
    legal[0] = 0;
    for (int c = 1; c < 256; ++c) {
        char one[2] = {(char)c, 0};
        const char *name;
        void *value;
        legal[c] = (unsigned char)(non_unique_value(d, stream, 0, one, &name, &value) != 0);
    }
}

/* Split one line into the word and what to say instead. Every character
   of both has to be one the stream's first field can name; the first that
   is not throws the whole line away. */
static int32_t ud_parseLine(const unsigned char legal[256], char *line,
                            char *word, char *xlat)
{
    char       *wordStart = word;
    char       *xlatStart = xlat;
    char       *p         = line;
    int32_t     room;

    while (*p != 0 && isspace((unsigned char)*p))
        p++;
    if (*p == 0)
        return 0;

    room = UD_WORD_MAX;
    while (*p != 0 && *p != '\t' && room != 0) {
        if (!legal[(unsigned char)*p])
            return 0;

        *word++ = *p++;
        room--;
    }

    if (*p && *p != '\t') return 0;
    *word = 0;
    while (word > wordStart && isspace((unsigned char)word[-1]))
        word--;
    *word = 0;

    while (*p != 0 && (*p == '\t' || *p == ' '))
        p++;
    if (*p == 0)
        return 0;

    room = UD_XLAT_MAX;
    while (*p != 0 && room != 0) {
        if (isspace((unsigned char)*p)) {
            /* Any run of white space in the replacement becomes one
               space, one character at a time. */
            *xlat++ = ' ';
            p++;
        } else {
            if (!legal[(unsigned char)*p])
                return 0;

            *xlat++ = *p++;
        }
        room--;
    }

    if (*p || xlat == xlatStart) return 0;
    xlat--;
    while (*xlat == ' ' && xlat != xlatStart)
        xlat--;
    xlat[1] = 0;

    return 1;
}

THIS int32_t ud_parseNextLine(UserDict *u, delta_state *d, char *line,
                              char *word, char *xlat)
{
    unsigned char legal[256];
    (void)u;
    ud_legalBytes(d, legal);
    return ud_parseLine(legal, line, word, xlat);
}

/* Put one pair in, each half copied into memory of its own and cut to
   length if it is too long. The table owns both from here on. */
THIS int32_t ud_addOneEntry(UserDict *u, const char *word, const char *xlat)
{
    char *key, *value;

    if (strlen(word) > UD_WORD_MAX)
        key = malloc(UD_WORD_MAX + 1);
    else
        key = malloc(strlen(word) + 1);
    if (key == 0)
        return UD_NO_MEMORY;

    if (strlen(word) > UD_WORD_MAX) {
        strncpy(key, word, UD_WORD_MAX);
        if (strlen(word) >= UD_WORD_MAX)
            key[UD_WORD_MAX] = 0;
    } else {
        strcpy(key, word);
    }

    if (strlen(xlat) > UD_XLAT_MAX)
        value = malloc(UD_XLAT_MAX + 1);
    else
        value = malloc(strlen(xlat) + 1);
    if (value == 0)
        return UD_NO_MEMORY;

    if (strlen(xlat) > UD_XLAT_MAX) {
        strncpy(value, xlat, UD_XLAT_MAX);
        if (strlen(xlat) >= UD_XLAT_MAX)
            value[UD_XLAT_MAX] = 0;
    } else {
        strcpy(value, xlat);
    }

    if (!hashInsertString(u->hash, key, value))
        return UD_NO_MEMORY;

    u->state = UD_CHANGED;
    return UD_OK;
}

/* Read the file in. The caller has already shown the file is there, which
   is why nothing here looks at what fopen answered. */
THIS int32_t ud_loadHashTable(UserDict *u, delta_state *d, const char *path)
{
    FILE *f = fopen(path, "r");
    char  line[0x2cc];
    char  word[0x88];
    char  xlat[0x208];
    unsigned char legal[256];

    ud_legalBytes(d, legal);
    while (ud_readNextLine(u, f, line))
        if (ud_parseLine(legal, line, word, xlat))
            ud_addOneEntry(u, word, xlat);

    fclose(f);
    return 1;
}

/* An empty file counts as loaded and leaves the name unrecorded, because
   there is nothing in it to lose. */
THIS int32_t ud_loadDictionary(UserDict *u, delta_state *d, const char *name)
{
    char path[0x108];
    long size = ud_findDictFile(u, name, path);

    if (size == -1)
        return UD_NO_FILE;

    if (size != 0) {
        if (u->hash == 0
         && !ud_buildHashTable(u, (uint32_t)(size / UD_BYTES_PER_ENTRY)))
            return UD_NO_MEMORY;
        if (!ud_loadHashTable(u, d, path))
            return UD_OK;
        strcpy(u->path, name);
    }

    return UD_OK;
}

/* Write it back out in the form it was read: word, tab, replacement,
   newline. An unloaded dictionary writes an empty file rather than
   refusing. */
THIS int32_t ud_saveDictionary(UserDict *u, const char *name)
{
    FILE    *f = fopen(name, "wt");
    HashIter iter;

    if (f == 0)
        return UD_NO_FILE;

    if (u->hash == 0) {
        fclose(f);
        return UD_OK;
    }

    if (!hashIterConstruct(&iter, u->hash)) {
        fclose(f);
        return UD_OK;
    }

    do {
        const char *s = hashIterString(&iter);

        fwrite(s, 1, strlen(s), f);
        fwrite("\t", 1, 1, f);
        s = hashIterRef(&iter);
        fwrite(s, 1, strlen(s), f);
        fwrite("\n", 1, 1, f);
    } while (hashIterNext(&iter));

    fclose(f);
    return UD_OK;
}

/* Put a pair in, change one, or take one out when no replacement is
   given. */
THIS int32_t ud_update(UserDict *u, const char *word, const char *xlat)
{
    if (u->hash == 0 && !ud_buildHashTable(u, UD_DEFAULT_BUCKETS))
        return UD_NO_MEMORY;

    if (hashLookupString(u->hash, word) != 0) {
        hashDeleteString(u->hash, word, 1, 1);
        if (xlat != 0)
            return ud_addOneEntry(u, word, xlat);
        u->state = UD_CHANGED;
        return UD_OK;
    }

    if (xlat == 0)
        return UD_OK;
    return ud_addOneEntry(u, word, xlat);
}

THIS const char *ud_lookup(UserDict *u, const char *word)
{
    if (word == 0 || *word == 0)
        return 0;
    if (u->hash == 0)
        return 0;
    return hashLookupString(u->hash, word);
}

/* Walking the whole dictionary. The walk lives in the dictionary, so
   only one can be going at a time. */
THIS int32_t ud_findFirst(UserDict *u, const char **word, const char **xlat)
{
    if (u->hash == 0)
        return UD_NO_TABLE;
    if (!hashIterConstruct(&u->iter, u->hash))
        return UD_NO_TABLE;

    *word = hashIterString(&u->iter);
    *xlat = hashIterRef(&u->iter);
    return UD_OK;
}

THIS int32_t ud_findNext(UserDict *u, const char **word, const char **xlat)
{
    if (!hashIterNext(&u->iter))
        return UD_NO_TABLE;

    *word = hashIterString(&u->iter);
    *xlat = hashIterRef(&u->iter);
    return UD_OK;
}

/* Scoped observation for the own German planner. It records successful
 * native table applications, not the result or pronunciation of a word. */
static _Thread_local uint64_t dictionary_hits;
uint64_t reloq61_dictionary_hits(void){return dictionary_hits;}

/* German's native lowercase rule changes each letter's name while retaining
 * its original case field. Reconstruct the case only for the explicitly
 * case-sensitive RLEX overlay; ordinary ECI Root dictionaries keep their
 * native case-folded semantics. A lexical key contains single letters only. */
static int overlay_key(delta_state *d,int8_t stream,int32_t l,int32_t r,
                       const char *normal,char out[UD_LAST_ROOM])
{
    if(stream!=1)return 0;
    size_t count=0,n=strlen(normal);
    while(!syncmark_equ(l,r)) {
        if(is_token_next(d,stream,l)) {
            int32_t tok=next_token(d,stream,l);
            if(!tok||count>=n)return 0;
            void *fields=(unsigned char *)EVV_AT(void *,tok)+8;
            unsigned cls=*(const unsigned char *)delta_record_field(&vstmtbl[stream],3,fields);
            unsigned upper=*(const unsigned char *)delta_record_field(&vstmtbl[stream],1,fields);
            unsigned char c=(unsigned char)normal[count];
            if(cls!=1 || !((c>='a'&&c<='z')||(c>='A'&&c<='Z')||
                c==0xc4||c==0xd6||c==0xdc||c==0xe4||c==0xf6||c==0xfc||c==0xdf))return 0;
            if(upper==2 && ((c>='a'&&c<='z')||c==0xe4||c==0xf6||c==0xfc))c-=32;
            out[count++]=(char)c;
        }
        int32_t next=sync_to_right(d,stream,l);
        if(!next||next==l)return 0;
        l=next;
    }
    if(count!=n)return 0;
    out[count]=0;return 1;
}

/* Stream field names quote individual tokens. They are graph formatting,
 * not word boundaries, so omit them only for the contextual lookaround. */
static void context_unquote_graph(char *text)
{
    size_t out=0;
    for(size_t i=0;text[i];++i)if(text[i]!='\'')text[out++]=text[i];
    text[out]=0;
}

/* Take the word between the two marks, look it up, and if it is there put
   the replacement in its place. What came out is kept for the undo. */
static int32_t lookup_and_translate(UserDict *u,delta_state *d,
                                    int32_t l,int32_t r,int exact_case)
{
    int8_t      stream = DL_STREAM(DT_LANG(d));
    const char *xlat;
    char         key[UD_LAST_ROOM];

    if (u->hash == 0)
        return UD_NO_MEMORY;

    if (!sync_in_stm(d, stream, l))
        return UD_NO_SPINE;
    if (!sync_in_stm(d, stream, r))
        return UD_NO_SPINE;

    if (!extract_string(d, stream, l, r, u->last, UD_LAST_ROOM))
        return UD_NO_SPINE;

    if(exact_case && !overlay_key(d,stream,l,r,u->last,key))return UD_NOT_FOUND;
    xlat = hashLookupString(u->hash, exact_case?key:u->last);
    if (xlat == 0)
        return UD_NOT_FOUND;
    DictionarySet *context_set=DL_CURRENT(DT_LANG(d));
    unsigned char first=(unsigned char)u->last[0],second=(unsigned char)u->last[1];
    if(context_set&&context_set->community_context&&context_filter.skip&&
       first>='A'&&first<='Z'&&second>='A'&&second<='Z'&&!u->last[2]&&
       !context_set->personal_context[(first-'A')*26+(second-'A')]) {
        char before[160]={0},after[160]={0};size_t bn=0,an=0;int32_t at=l;
        int full_left=1;
        for(int count=0;count<128;++count) {
            int32_t tok=prev_token(stream,at);if(!tok)break;
            if(is_token_prev(stream,at)) {
                const char *v=field_value(stream,EVV_AT(void *,tok),0);size_t n=v?strlen(v):0;
                if(n>sizeof before-bn-1){full_left=0;break;}
                memmove(before+n,before,bn+1);memcpy(before,v,n);bn+=n;
            }
            int32_t next=sync_to_left(d,stream,at);if(!next||next==at)break;at=next;
            if(count==127)full_left=0;
        }
        at=r;
        for(int count=0;count<128;++count) {
            int32_t tok=next_token(d,stream,at);if(!tok)break;
            if(is_token_next(d,stream,at)) {
                const char *v=field_value(stream,EVV_AT(void *,tok),0);size_t n=v?strlen(v):0;
                if(n>sizeof after-an-1)break;
                memcpy(after+an,v,n);an+=n;after[an]=0;
            }
            int32_t next=sync_to_right(d,stream,at);if(!next||next==at)break;at=next;
        }
        context_unquote_graph(before);context_unquote_graph(after);
        int decision=context_filter.skip(context_filter.context,before,u->last,after,full_left);
        if(decision==1)return UD_NOT_FOUND;
        if(decision==2) {
            const char *name=reloq_state_name((const unsigned char *)u->last);
            if(name)xlat=name;else return UD_NOT_FOUND;
        }
    }
    if(main_text_analyzed&&!strchr(xlat,'`')) {
        DictionarySet *set=DL_CURRENT(DT_LANG(d));
        if(set&&u==set->vol[0])return UD_NOT_FOUND;
    }

    del_two_point(d, stream, l, r);
    OWNER_MOVED(d) = 1;

    if (!insert_string(d, stream, r, xlat))
        return UD_NO_SPINE;
    const delta_language *language=delta_lang_of(d);
    if(language && language->id==0x10000)
        dictionary_note_origin(DL_CURRENT(DT_LANG(d)),l,dictionary_protect_rhotic(u->last,xlat));
    ++dictionary_hits;
    return UD_OK;
}

THIS int32_t ud_lookupAndTranslate(UserDict *u, delta_state *d,
                                   int32_t l, int32_t r)
{
    return lookup_and_translate(u,d,l,r,0);
}

/* Put back what the last lookup replaced. */
THIS int32_t ud_lookupUndo(UserDict *u, delta_state *d, int32_t l, int32_t r)
{
    int8_t stream = DL_STREAM(DT_LANG(d));

    if (u->last[0] == 0)
        return UD_NOT_FOUND;

    del_two_point(d, stream, l, r);
    OWNER_MOVED(d) = 1;

    if (!insert_string(d, stream, r, u->last))
        return UD_NO_SPINE;

    dictionary_undo_spr(DL_CURRENT(DT_LANG(d)),l);

    return UD_OK;
}


/* ---- the three of them together -------------------------------------- */

/* The three are made the same way whichever constructor is used; only what
   each one is handed differs. If any of the three could not be made the
   whole holder is marked out of memory and every method answers with that
   instead of asking a volume. */
static void ds_finish(DictionarySet *s)
{
    s->main_words=NULL;
    s->overlay_words=NULL;
    memset(s->last_lookup,0,sizeof s->last_lookup);
    s->lexical_view=NULL;
    s->spr_origins=NULL;s->spr_origin_count=0;s->spr_origin_capacity=0;
    s->community_context=0;memset(s->personal_context,0,sizeof s->personal_context);
    if (s->vol[0] != 0 && s->vol[1] != 0 && s->vol[2] != 0)
        s->status = UD_OK;
    else
        s->status = UD_NO_MEMORY;

    s->home = &DL_CURRENT(DT_LANG(s->machine));
}

THIS DictionarySet *ds_ctor(DictionarySet *s, delta_state *d)
{
    int32_t i;

    s->machine = d;
    s->words = NULL;
    for (i = 0; i < UD_VOLUMES; i++) {
        void *p = cpp_new(sizeof(UserDict));

        s->vol[i] = p ? ud_ctor(p) : 0;
    }
    ds_finish(s);
    return s;
}

THIS DictionarySet *ds_ctor_named(DictionarySet *s, delta_state *d,
                                  const char *a, const char *b,
                                  const char *c)
{
    const char *name[UD_VOLUMES];
    int32_t     i;

    name[0] = a;
    name[1] = b;
    name[2] = c;

    s->machine = d;
    s->words = NULL;
    for (i = 0; i < UD_VOLUMES; i++) {
        void *p = cpp_new(sizeof(UserDict));

        s->vol[i] = p ? ud_ctor_load(p, d, name[i]) : 0;
    }
    ds_finish(s);
    return s;
}

THIS DictionarySet *ds_ctor_sized(DictionarySet *s, delta_state *d,
                                  uint32_t a, uint32_t b, uint32_t c)
{
    uint32_t want[UD_VOLUMES];
    int32_t  i;

    want[0] = a;
    want[1] = b;
    want[2] = c;

    s->machine = d;
    s->words = NULL;
    for (i = 0; i < UD_VOLUMES; i++) {
        void *p = cpp_new(sizeof(UserDict));

        s->vol[i] = p ? ud_ctor_sized(p, want[i]) : 0;
    }
    ds_finish(s);
    return s;
}

/* Clear only the active set owned here. The host can reattach a data set
   after a native reset has replaced its language machine. */
THIS void ds_dtor(DictionarySet *s)
{
    int32_t i;

    for (i = 0; i < UD_VOLUMES; i++)
        if (s->vol[i] != 0) {
            ud_dtor(s->vol[i]);
            cpp_delete(s->vol[i]);
        }

    lexical_view_release(s->lexical_view);s->lexical_view=NULL;
    free(s->spr_origins);s->spr_origins=NULL;
    s->spr_origin_count=0;s->spr_origin_capacity=0;
    if(s->words){ud_dtor(s->words);cpp_delete(s->words);s->words=NULL;}
    if(s->main_words){ud_dtor(s->main_words);cpp_delete(s->main_words);s->main_words=NULL;}
    if(s->overlay_words){ud_dtor(s->overlay_words);cpp_delete(s->overlay_words);s->overlay_words=NULL;}
    if (s->home && *s->home == s)
        *s->home = 0;
}

THIS int32_t ds_load(DictionarySet *s, int32_t vol, const char *name)
{
    if (s->status)
        return s->status;
    return ud_loadDictionary(s->vol[vol], s->machine, name);
}

THIS int32_t ds_save(DictionarySet *s, int32_t vol, const char *name)
{
    if (s->status)
        return s->status;
    return ud_saveDictionary(s->vol[vol], name);
}

THIS int32_t ds_updateEntry(DictionarySet *s, int32_t vol, const char *word,
                            const char *xlat)
{
    if (s->status)
        return s->status;
    return ud_update(s->vol[vol], word, xlat);
}

THIS int32_t ds_findFirst(DictionarySet *s, int32_t vol, const char **word,
                          const char **xlat)
{
    if (s->status)
        return s->status;
    return ud_findFirst(s->vol[vol], word, xlat);
}

THIS int32_t ds_findNext(DictionarySet *s, int32_t vol, const char **word,
                         const char **xlat)
{
    if (s->status)
        return s->status;
    return ud_findNext(s->vol[vol], word, xlat);
}

/* The only one that answers nothing rather than the status, because what
   it answers is a string. */
THIS const char *ds_lookup(DictionarySet *s, int32_t vol, const char *word)
{
    if (s->status)
        return 0;
    return ud_lookup(s->vol[vol], word);
}

THIS int32_t ds_lookupAndTranslate(DictionarySet *s, int32_t vol,
                                   int32_t l, int32_t r)
{
    if (s->status)
        return s->status;
    return ud_lookupAndTranslate(s->vol[vol], s->machine, l, r);
}

THIS int32_t ds_lookupUndo(DictionarySet *s, int32_t vol,
                           int32_t l, int32_t r)
{
    if (s->status)
        return s->status;
    return ud_lookupUndo(s->vol[vol], s->machine, l, r);
}

/* Which stream the dictionary rewrites in. It has to be one the language
   declared, and it has to be one written a character at a time, because
   that is the only kind a replacement can be put back into. */
int32_t setUserDictInputStream(delta_state *d, const char *name)
{
    int32_t i;

    if (name == 0 || *name == 0)
        return UD_NO_SPINE;

    for (i = 0; i < num_streams(d); i++)
        if (strcmp(stream_name((int8_t)i), name) == 0)
            break;

    if (i == num_streams(d))
        return UD_NO_SPINE;

    DL_STREAM(DT_LANG(d)) = (int8_t)i;

    if (!single_letter_stream(DL_STREAM(DT_LANG(d))))
        return UD_NO_SPINE;

    return UD_OK;
}

DictionarySet *getCurrentUserDict(delta_state *d)
{
    return DL_CURRENT(DT_LANG(d));
}

int32_t setCurrentUserDict(delta_state *d, DictionarySet *s)
{
    DL_CURRENT(DT_LANG(d)) = s;
    return 0;
}


/* ---- what the rules call --------------------------------------------- */

/* Complete-word entries join the ordinary native word lookup. The root
 * volume remains at its own morphology stage; abbreviation/token entries
 * retain their native normalization stage. No surface separator is treated
 * specially. The nested scope is confined to one synchronous grammar call. */
static _Thread_local DictionarySet *word_scope;
int32_t reloq61_dictionary_word_lookup(void *state,int32_t a,int32_t b,int32_t c,
                                      int32_t (*lookup)(void *,int32_t,int32_t,int32_t))
{
    delta_state *d=state;DictionarySet *s=DL_CURRENT(DT_LANG(d));
    if(!s||!s->words)return lookup(state,a,b,c);
    DictionarySet *previous=word_scope;word_scope=s;
    int32_t result=lookup(state,a,b,c);word_scope=previous;
    return result?lookup(state,a,b,c):result;
}
/* The caller has already tried the active dictionary and case-sensitive
 * overlay. A complete-word miss must still give the Root volume its turn.
 * The language supplies a valid phonetic spelling for an exact match.
 * No user dictionary, last-lookup record or global word list is required. */
int reloq61_dictionary_default_root(delta_state *d, const delta_token *left,
                                     const delta_token *right,
                                     const char *(*reading)(const char *,delta_state *,int32_t,int32_t))
{
    if (word_scope) return 1;
    int32_t l = left->value, r = right->value;
    int8_t stream = DL_STREAM(DT_LANG(d));
    char key[24];
    if (!l || !r || !sync_in_stm(d, stream, l) || !sync_in_stm(d, stream, r) ||
        !extract_string(d, stream, l, r, key, sizeof key) ||
        strlen(key) == sizeof key - 1) return 1;
    const char *spr = reading(key,d,l,r);
    if (!spr) return 1;
    /* Never absorb a boundary from a different compound. */
    for (int32_t at = sync_to_right(d, stream, l); at != r; at = sync_to_right(d, stream, at))
        if (!at || sync_in_stm(d, 3, at)) return 1;
    del_two_point(d, stream, l, r);
    OWNER_MOVED(d) = 1;
    return !insert_string(d, stream, r, spr);
}

static UserDict *active_volume(DictionarySet *s,int v)
{
    if(v==1&&word_scope==s&&s->words)return s->words;
    return s->vol[v];
}

/* Both of these answer one when they did nothing, which is what the rules
   read as "carry on as you were". */
int32_t callUserDictLookup(delta_state *d, const void *volume,
                           const delta_token *l, const delta_token *r)
{
    DictionarySet *s = DL_CURRENT(DT_LANG(d));

    if (s == 0)
        return 1;

    int v=*(const int16_t *)((const char *)volume+2);
    if(v<0||v>=UD_VOLUMES)return 1;
    /* Main owns its native, exact-case normalization stage. Root lexical
     * records must never suppress a Main entry with the same spelling. */
    UserDict *selected=active_volume(s,v);
    int status=ud_lookupAndTranslate(selected,d,l->value,r->value);
    if(status && v==1 && s->overlay_words) {
        selected=s->overlay_words;
        status=lookup_and_translate(selected,d,l->value,r->value,1);
    }
    s->last_lookup[v]=status?NULL:selected;
    return status!=0;
}

int32_t callInsertLastDictString(delta_state *d, const void *volume,
                                 const delta_token *l, const delta_token *r)
{
    DictionarySet *s = DL_CURRENT(DT_LANG(d));

    if (s == 0)
        return 1;

    int v=*(const int16_t *)((const char *)volume+2);
    if(v<0||v>=UD_VOLUMES)return 1;
    UserDict *selected=s->last_lookup[v]?s->last_lookup[v]:active_volume(s,v);
    return ud_lookupUndo(selected,d,l->value,r->value)!=0;
}

ALIAS("??0UserDict@@QAE@XZ", "ud_ctor");
ALIAS("??0UserDict@@QAE@K@Z", "ud_ctor_sized");
ALIAS("??0UserDict@@QAE@PAUDelta_This_Struct@@PBD@Z", "ud_ctor_load");
ALIAS("??1UserDict@@QAE@XZ", "ud_dtor");
ALIAS("?buildHashTable@UserDict@@AAEHK@Z", "ud_buildHashTable");
ALIAS("?findDictFile@UserDict@@AAEJPBDPAD@Z", "ud_findDictFile");
ALIAS("?readNextLine@UserDict@@AAEHPAU_iobuf@@PAD@Z", "ud_readNextLine");
ALIAS("?parseNextLine@UserDict@@AAEHPAUDelta_This_Struct@@PAD11@Z",
      "ud_parseNextLine");
ALIAS("?addOneEntry@UserDict@@AAEHPBD0@Z", "ud_addOneEntry");
ALIAS("?loadHashTable@UserDict@@AAEHPAUDelta_This_Struct@@PBD@Z",
      "ud_loadHashTable");
ALIAS("?loadDictionary@UserDict@@QAEHPAUDelta_This_Struct@@PBD@Z",
      "ud_loadDictionary");
ALIAS("?saveDictionary@UserDict@@QAEHPBD@Z", "ud_saveDictionary");
ALIAS("?update@UserDict@@QAEHPBD0@Z", "ud_update");
ALIAS("?lookup@UserDict@@QAEPBDPBD@Z", "ud_lookup");
ALIAS("?findFirst@UserDict@@QAEHAAPBD0@Z", "ud_findFirst");
ALIAS("?findNext@UserDict@@QAEHAAPBD0@Z", "ud_findNext");
ALIAS("?lookupAndTranslate@UserDict@@QAEHPAUDelta_This_Struct@@USyncMark@@1@Z",
      "ud_lookupAndTranslate");
ALIAS("?lookupUndo@UserDict@@QAEHPAUDelta_This_Struct@@USyncMark@@1@Z",
      "ud_lookupUndo");

ALIAS("??0DictionarySet@@QAE@PAUDelta_This_Struct@@@Z", "ds_ctor");
ALIAS("??0DictionarySet@@QAE@PAUDelta_This_Struct@@PBD11@Z", "ds_ctor_named");
ALIAS("??0DictionarySet@@QAE@PAUDelta_This_Struct@@III@Z", "ds_ctor_sized");
ALIAS("??1DictionarySet@@QAE@XZ", "ds_dtor");
ALIAS("?load@DictionarySet@@QAEHW4DictVolume@@PBD@Z", "ds_load");
ALIAS("?save@DictionarySet@@QAEHW4DictVolume@@PBD@Z", "ds_save");
ALIAS("?updateEntry@DictionarySet@@QAEHW4DictVolume@@PBD1@Z",
      "ds_updateEntry");
ALIAS("?findFirst@DictionarySet@@QAEHW4DictVolume@@AAPBD1@Z", "ds_findFirst");
ALIAS("?findNext@DictionarySet@@QAEHW4DictVolume@@AAPBD1@Z", "ds_findNext");
ALIAS("?lookup@DictionarySet@@QAEPBDW4DictVolume@@PBD@Z", "ds_lookup");
ALIAS("?lookupAndTranslate@DictionarySet@@QAEHW4DictVolume@@USyncMark@@1@Z",
      "ds_lookupAndTranslate");
ALIAS("?lookupUndo@DictionarySet@@QAEHW4DictVolume@@USyncMark@@1@Z",
      "ds_lookupUndo");
ALIAS("?getCurrentUserDict@@YAPAVDictionarySet@@PAUDelta_This_Struct@@@Z",
      "getCurrentUserDict");
ALIAS("?setCurrentUserDict@@YAHPAUDelta_This_Struct@@PAVDictionarySet@@@Z",
      "setCurrentUserDict");

/* The host opens UTF-8 paths through the platform API. Parsing, hashing and
 * application use the same native dictionary implementation as ECI volumes.
 * Read a final unterminated line too, and never accept a split long record. */
int reloq61_dictionary_read_data(void *set,int volume,const unsigned char *data,size_t bytes)
{
    DictionarySet *s=set;
    if(!s||(!data&&bytes)||volume<0||volume>=UD_VOLUMES||bytes>8u*1024u*1024u)return UD_NO_FILE;
    UserDict *u=s->vol[volume];
    if(!u->hash&&!ud_buildHashTable(u,(uint32_t)(bytes/UD_BYTES_PER_ENTRY+1)))return UD_NO_MEMORY;
    const delta_language *previous=delta_lang_set(delta_lang_of(s->machine));
    char line[UD_LINE_ROOM],word[UD_WORD_MAX+1],xlat[UD_XLAT_MAX+1];int status=UD_OK;
    unsigned char legal[256];ud_legalBytes(s->machine,legal);
    for(size_t at=0;at<bytes;) {
        size_t begin=at;while(at<bytes&&data[at]!='\n')++at;if(at<bytes)++at;
        size_t n=at-begin;if(n>=sizeof line)continue;
        memcpy(line,data+begin,n);line[n]=0;
        if(ud_parseLine(legal,line,word,xlat)&&
           ud_addOneEntry(u,word,xlat)!=UD_OK){status=UD_NO_MEMORY;break;}
    }
    delta_lang_set(previous);return status;
}
int reloq61_dictionary_read(void *set,int volume,FILE *file,size_t bytes)
{
    if(!file||bytes>8u*1024u*1024u)return UD_NO_FILE;
    unsigned char *data=malloc(bytes+1);if(!data)return UD_NO_MEMORY;
    if(fread(data,1,bytes,file)!=bytes||ferror(file)){free(data);return UD_NO_FILE;}
    int status=reloq61_dictionary_read_data(set,volume,data,bytes);free(data);return status;
}

/* A reset may replace the machine while retaining the language/worker.
 * Dictionary data survives; native token replacement must use its new owner. */
int reloq61_dictionary_attach(void *set,delta_state *d)
{
    DictionarySet *s=set;if(!s)return -1;
    s->spr_origin_count=0;
    s->machine=d;s->home=d&&d->dlang?&DL_CURRENT(DT_LANG(d)):NULL;
    if(s->home)*s->home=s;
    return s->home?0:-1;
}

/* Keep the parsed volumes while an interrupted native machine is discarded.
 * The previous home may already belong to a reset machine. Inspect only the
 * current machine supplied by the owner, then forget both transient links.
 * Undo text belongs to that discarded input graph, never to the next one. */
void reloq61_dictionary_detach(void *set,delta_state *d)
{
    DictionarySet *s=set;if(!s)return;
    s->spr_origin_count=0;
    if(d&&d->dlang&&DL_CURRENT(DT_LANG(d))==s)DL_CURRENT(DT_LANG(d))=NULL;
    s->home=NULL;s->machine=NULL;
    for(int i=0;i<UD_VOLUMES;++i)if(s->vol[i])s->vol[i]->last[0]=0;
    if(s->words)s->words->last[0]=0;
    if(s->main_words)s->main_words->last[0]=0;
    if(s->overlay_words)s->overlay_words->last[0]=0;
    memset(s->last_lookup,0,sizeof s->last_lookup);
}

/* Supplemental pronunciations belong to the native Root stage. The
 * immutable input is copied into an independent table, leaving public
 * dictionary volumes and their retained snapshots untouched. */
int reloq61_dictionary_set_overlay(void *set,const struct reloq_lexicon *view)
{
    DictionarySet *s=set;if(!s)return -1;
    UserDict *next=NULL;
    if(view&&view->override_count) {
        void *memory=cpp_new(sizeof(UserDict));
        next=memory?ud_ctor(memory):NULL;
        if(!next||!ud_buildHashTable(next,UD_DEFAULT_BUCKETS))goto fail;
        for(size_t i=0;i<view->override_count;++i) {
            const struct reloq_lexicon_override *e=view->overrides+i;
            if(!e->key_length||e->key_length>UD_WORD_MAX||!e->spr_length||e->spr_length>4096)goto fail;
            char *owned_key=malloc(e->key_length+1),*owned_value=malloc(e->spr_length+1);
            if(!owned_key||!owned_value){free(owned_key);free(owned_value);goto fail;}
            memcpy(owned_key,e->key,e->key_length);owned_key[e->key_length]=0;
            memcpy(owned_value,e->spr,e->spr_length);
            owned_value[e->spr_length]=0;
            if(!hashInsertString(next->hash,owned_key,owned_value)) {
                free(owned_key);free(owned_value);goto fail;
            }
        }
    }
    UserDict *old=s->overlay_words;s->overlay_words=next;
    memset(s->last_lookup,0,sizeof s->last_lookup);
    if(old){ud_dtor(old);cpp_delete(old);}return 0;
fail:
    if(next){ud_dtor(next);cpp_delete(next);}return -1;
}

static int lexical_order(const void *a,const void *b)
{
    const struct reloq_lexicon_override *left=a,*right=b;
    return strcmp((const char *)left->key,(const char *)right->key);
}
static const struct reloq_lexicon_override *lexical_search(const LexicalView *view,
    const unsigned char *key,size_t low,size_t high)
{
    while(low<high) {
        size_t middle=low+(high-low)/2;
        int order=strcmp((const char *)key,(const char *)view->records[middle].key);
        if(!order)return view->records+middle;
        if(order<0)high=middle;else low=middle+1;
    }
    return NULL;
}
static const struct reloq_lexicon_override *lexical_find(void *context,
    const unsigned char *key,size_t length)
{
    const LexicalView *view=context;if(!length||length>UD_WORD_MAX)return NULL;
    unsigned char copy[UD_WORD_MAX+1];memcpy(copy,key,length);copy[length]=0;
    const struct reloq_lexicon_override *main=lexical_search(view,copy,0,view->main_count);
    if(main)return main;
    for(size_t i=0;i<length;++i) {
        unsigned char c=copy[i];
        if((c>='A'&&c<='Z')||(c>=0xc0&&c<=0xde&&c!=0xd7))copy[i]=(unsigned char)(c+32);
    }
    return lexical_search(view,copy,view->main_count,view->count);
}

int reloq61_dictionary_contains_lexical(void *set,const unsigned char *key,size_t length)
{
    DictionarySet *s=set;
    return s&&s->lexical_view&&lexical_find(s->lexical_view,key,length)!=NULL;
}
const struct reloq_lexicon_override *reloq61_dictionary_find_lexical(
    void *set,const unsigned char *key,size_t length)
{
    DictionarySet *s=set;
    return s&&s->lexical_view?lexical_find(s->lexical_view,key,length):NULL;
}
const struct reloq_lexicon_resolver *reloq61_dictionary_resolver_data(void *set)
{
    DictionarySet *s=set;LexicalView *view=s?s->lexical_view:NULL;
    if(!view||!view->count)return NULL;
    ++view->references;return &view->resolver;
}

/* Root pronunciation records share standard lexical lookup. Main literal
 * pronunciations retain exact keys. Main text belongs to the text analysis
 * stage; compiling it into an isolated SPR would discard its sentence role. */
int reloq61_dictionary_compile_words(void *set,void *context,
    int (*compile)(void *,const char *,char *,size_t,int),int include_roots)
{
    DictionarySet *s=set;const char *key,*value;
    if(!s||!compile||s->words||s->main_words)return -1;
    UserDict *tables[2]={NULL,NULL};
    for(int volume=0;volume<2;++volume) {
        void *memory=cpp_new(sizeof(UserDict));
        tables[volume]=memory?ud_ctor(memory):NULL;
        if(!tables[volume]||!ud_buildHashTable(tables[volume],UD_DEFAULT_BUCKETS)) {
            for(int j=0;j<=volume;++j)if(tables[j]){ud_dtor(tables[j]);cpp_delete(tables[j]);}
            return -1;
        }
    }
    s->main_words=tables[0];s->words=tables[1];
    size_t counts[2]={0,0},bytes=0;
    for(int volume=0;volume<(include_roots?2:1);++volume) {
        int status=ud_findFirst(s->vol[volume],&key,&value);
        while(!status) {
            char normalized[UD_WORD_MAX+1],spr[UD_XLAT_MAX+1];size_t n=strlen(key);
            const char *effective=ud_lookup(s->vol[volume],key);
            if(n<=UD_WORD_MAX&&effective&&compile(context,effective,spr,sizeof spr,volume)) {
                for(size_t i=0;i<=n;++i) {
                    unsigned char c=(unsigned char)key[i];
                    if(volume&&((c>='A'&&c<='Z')||(c>=0xc0&&c<=0xde&&c!=0xd7)))c+=32;
                    normalized[i]=(char)c;
                }
                if(ud_update(tables[volume],normalized,spr)!=UD_OK)return -1;
            }
            status=ud_findNext(s->vol[volume],&key,&value);
        }
        status=ud_findFirst(tables[volume],&key,&value);
        while(!status){++counts[volume];bytes+=strlen(key)+strlen(value)+2;
            status=ud_findNext(tables[volume],&key,&value);}
    }
    size_t count=counts[0]+counts[1];if(!count)return 0;
    LexicalView *view=calloc(1,sizeof *view);if(!view)return -1;
    view->references=1;view->count=count;view->main_count=counts[0];s->lexical_view=view;
    view->records=calloc(count,sizeof *view->records);view->strings=malloc(bytes);
    if(!view->records||!view->strings)return -1;
    size_t at=0,offset=0;
    for(int volume=0;volume<2;++volume) {
        int status=ud_findFirst(tables[volume],&key,&value);
        while(!status) {
            size_t kn=strlen(key),vn=strlen(value);
            memcpy(view->strings+offset,key,kn+1);const unsigned char *k=(const unsigned char *)view->strings+offset;offset+=kn+1;
            memcpy(view->strings+offset,value,vn+1);const unsigned char *v=(const unsigned char *)view->strings+offset;offset+=vn+1;
            view->records[at++]=(struct reloq_lexicon_override){k,kn,v,vn};
            status=ud_findNext(tables[volume],&key,&value);
        }
    }
    qsort(view->records,counts[0],sizeof *view->records,lexical_order);
    qsort(view->records+counts[0],counts[1],sizeof *view->records,lexical_order);
    view->resolver=(struct reloq_lexicon_resolver){view,lexical_find};return 0;
}
