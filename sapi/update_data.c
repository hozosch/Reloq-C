/* Bounded JSON release-metadata parser. This module is platform independent. */
#include "update_data.h"
#include <ctype.h>
#include <stdlib.h>
#include <string.h>

struct token {size_t begin,end;int next;char kind;};
struct parser {const char *s;size_t n,pos;struct token *t;int count,cap;};
static void ws(struct parser *p) {while(p->pos<p->n && (p->s[p->pos]==' '||p->s[p->pos]=='\r'||p->s[p->pos]=='\n'||p->s[p->pos]=='\t'))++p->pos;}
static int value(struct parser *p,int depth)
{
    if(depth>64)return -1;ws(p);if(p->pos>=p->n||p->count>=p->cap)return -1;
    int i=p->count++;struct token *t=p->t+i;t->begin=p->pos;char ch=p->s[p->pos++];t->kind=ch;
    if(ch=='"') {
        int closed=0;
        while(p->pos<p->n){unsigned char c=(unsigned char)p->s[p->pos++];
            if(c=='"'){closed=1;break;}if(c<32)return -1;
            if(c=='\\'){if(p->pos>=p->n)return -1;c=(unsigned char)p->s[p->pos++];
                if(c=='u'){for(int k=0;k<4;++k)if(p->pos>=p->n||!isxdigit((unsigned char)p->s[p->pos++]))return -1;}
                else if(!strchr("\"\\/bfnrt",c))return -1;}}
        if(!closed)return -1;
    } else if(ch=='{'||ch=='[') {
        char close=ch=='{'?'}':']';ws(p);
        if(p->pos<p->n&&p->s[p->pos]==close)++p->pos;
        else for(;;){
            if(ch=='{') {if(p->pos>=p->n||p->s[p->pos]!='"'||value(p,depth+1)<0)return -1;
                ws(p);if(p->pos>=p->n||p->s[p->pos++]!=':')return -1;}
            if(value(p,depth+1)<0)return -1;ws(p);if(p->pos>=p->n)return -1;
            if(p->s[p->pos]==close){++p->pos;break;}
            if(p->s[p->pos++]!=',')return -1;ws(p);
        }
    } else {
        while(p->pos<p->n&&!strchr(",]} \t\r\n",p->s[p->pos]))++p->pos;
        size_t z=p->pos-t->begin;const char *s=p->s+t->begin;
        if(!((z==4&&!memcmp(s,"true",4))||(z==5&&!memcmp(s,"false",5))||
             (z==4&&!memcmp(s,"null",4))||(ch=='-'||isdigit((unsigned char)ch))))return -1;
    }
    t->end=p->pos;t->next=p->count;return i;
}
static int equal(const struct parser *p,int i,const char *s)
{return i>=0&&p->t[i].kind=='"'&&p->t[i].end-p->t[i].begin==strlen(s)+2&&
       !memcmp(p->s+p->t[i].begin+1,s,strlen(s));}
static int field(const struct parser *p,int obj,const char *name)
{
    int found=-1;if(obj<0||p->t[obj].kind!='{')return -2;
    for(int i=obj+1;i<p->t[obj].next;){int v=i+1;if(v>=p->t[obj].next)return -2;
        if(equal(p,i,name)){if(found!=-1)return -2;found=v;}i=p->t[v].next;}
    return found;
}
static int copy_string(const struct parser *p,int i,char *out,size_t cap)
{
    if(i<0||p->t[i].kind!='"')return 0;size_t n=p->t[i].end-p->t[i].begin-2;
    if(n>=cap)return 0;const char *s=p->s+p->t[i].begin+1;
    for(size_t k=0;k<n;++k)if((unsigned char)s[k]<32||s[k]=='\\'||s[k]=='"')return 0;
    memcpy(out,s,n);out[n]=0;return 1;
}
static int number(const char **s,unsigned *out)
{
    if(!isdigit((unsigned char)**s))return 0;unsigned n=0;int digits=0;
    while(isdigit((unsigned char)**s)){if(++digits>4)return 0;n=n*10+(unsigned)(*(*s)++-'0');}
    *out=n;return 1;
}
static int version(const char *s,unsigned out[3],const char **end)
{
    if(!number(&s,out)||*s++!='.'||!number(&s,out+1)||*s++!='.'||!number(&s,out+2))return 0;
    if(out[0]>2000||out[1]>9999||out[2]>9999)return 0;if(end)*end=s;return 1;
}
static int newer(const unsigned a[3],const unsigned b[3])
{for(int i=0;i<3;++i)if(a[i]!=b[i])return a[i]>b[i];return 0;}
static int same_version(const unsigned a[3],const unsigned b[3])
{return a[0]==b[0]&&a[1]==b[1]&&a[2]==b[2];}
/* Decode the JSON string before examining whole lines. A literal "\\n" in
 * release text must not be mistaken for a real newline. */
static uint64_t release_epoch(const struct parser *p,int token)
{
    if(token<0||p->t[token].kind!='"')return 0;
    static const char prefix[]="<!-- ReLoq-C build:",suffix[]=" -->";
    size_t begin=p->t[token].begin+1,end=p->t[token].end-1,used=0;uint64_t found=0;
    char *body=malloc(end-begin+1);if(!body)return 0;
    for(size_t i=begin;i<end;++i) {
        unsigned char c=(unsigned char)p->s[i];
        if(c=='\\') {
            c=(unsigned char)p->s[++i];
            if(c=='n')c='\n';else if(c=='r')c='\r';else if(c=='t')c='\t';
            else if(c=='b')c='\b';else if(c=='f')c='\f';
            else if(c=='u') { /* Marker is ASCII; preserve encoded ASCII too. */
                unsigned x=0;for(int k=0;k<4;++k){unsigned char h=(unsigned char)p->s[++i];
                    x=x*16+(unsigned)(isdigit(h)?h-'0':tolower(h)-'a'+10);}
                c=x&&x<128?(unsigned char)x:'?';
            }
        }
        body[used++]=(char)c;
    }
    for(size_t at=0;at<used;) {
        size_t line_end=at;while(line_end<used&&body[line_end]!='\n')++line_end;
        size_t stop=line_end;if(stop>at&&body[stop-1]=='\r')--stop;
        if(stop-at<sizeof prefix-1||memcmp(body+at,prefix,sizeof prefix-1))goto next;
        size_t pos=at+sizeof prefix-1;uint64_t value=0;size_t digits=0;
        if(pos>=stop||body[pos]<'1'||body[pos]>'9')goto next;
        while(pos<stop&&isdigit((unsigned char)body[pos])) {
            if(++digits>12){free(body);return 0;}
            value=value*10+(unsigned)(body[pos++]-'0');
        }
        if(pos+sizeof suffix-1!=stop||memcmp(body+pos,suffix,sizeof suffix-1))goto next;
        if(value>UINT64_C(253402300799)||found){found=0;break;}
        found=value;
next:   at=line_end<used?line_end+1:used;
    }
    free(body);return found;
}

static unsigned hex_digit(unsigned char c)
{return (unsigned)(isdigit(c)?c-'0':tolower(c)-'a'+10);}

/* Decode the already validated JSON string, including escaped Unicode and
 * surrogate pairs. The decoded text is at most as long as its JSON spelling. */
static char *notes_text(const struct parser *p,int token)
{
    if(token<0||p->t[token].kind!='"')return NULL;
    size_t begin=p->t[token].begin+1,end=p->t[token].end-1,used=0;
    char *text=malloc(end-begin+1);if(!text)return NULL;
    for(size_t i=begin;i<end;++i) {
        unsigned value=(unsigned char)p->s[i];
        if(value=='\\') {
            value=(unsigned char)p->s[++i];
            if(value=='n')value='\n';else if(value=='r')value='\r';
            else if(value=='t')value='\t';else if(value=='b')value='\b';else if(value=='f')value='\f';
            else if(value=='u') {
                value=0;for(int k=0;k<4;++k)value=value*16+hex_digit((unsigned char)p->s[++i]);
                if(value>=0xd800&&value<=0xdbff) {
                    if(i+6>=end||p->s[i+1]!='\\'||p->s[i+2]!='u'){free(text);return NULL;}
                    i+=2;unsigned low=0;for(int k=0;k<4;++k)low=low*16+hex_digit((unsigned char)p->s[++i]);
                    if(low<0xdc00||low>0xdfff){free(text);return NULL;}
                    value=0x10000+((value-0xd800)<<10)+(low-0xdc00);
                } else if(value>=0xdc00&&value<=0xdfff){free(text);return NULL;}
                if(value>=0x10000){text[used++]=(char)(0xf0|(value>>18));text[used++]=(char)(0x80|((value>>12)&63));
                    text[used++]=(char)(0x80|((value>>6)&63));text[used++]=(char)(0x80|(value&63));continue;}
                if(value>=0x800){text[used++]=(char)(0xe0|(value>>12));text[used++]=(char)(0x80|((value>>6)&63));
                    text[used++]=(char)(0x80|(value&63));continue;}
                if(value>=0x80){text[used++]=(char)(0xc0|(value>>6));text[used++]=(char)(0x80|(value&63));continue;}
            }
        }
        if(value=='\r'){if(i+1<end&&p->s[i+1]=='\\'&&i+2<end&&p->s[i+2]=='n')i+=2;value='\n';}
        if(value>=32||value=='\n'||value=='\t')text[used++]=(char)value;
    }
    text[used]=0;
    /* HTML comments include the invisible ReLoq build marker. */
    char *read=text,*write=text;int line_start=1;
    while(*read) {
        if(!strncmp(read,"<!--",4)){char *stop=strstr(read+4,"-->");if(stop){read=stop+3;continue;}}
        if(line_start) {
            char *heading=read;int spaces=0;
            while((*heading==' '||*heading=='\t')&&spaces<3){++heading;++spaces;}
            char *marks=heading;while(*heading=='#'&&heading-marks<6)++heading;
            if(heading>marks&&(*heading==' '||*heading=='\t')) {
                while(*heading==' '||*heading=='\t')++heading;read=heading;
            }
        }
        *write++=*read;line_start=*read=='\n';++read;
    }
    *write=0;
    while(write>text&&isspace((unsigned char)write[-1]))*--write=0;
    char *start=text;while(*start&&isspace((unsigned char)*start))++start;
    if(start!=text)memmove(text,start,strlen(start)+1);
    return text;
}

static int append_notes(char *out,size_t cap,size_t *used,const char *text)
{
    size_t n=strlen(text),left=cap-*used-1;
    if(n<=left){memcpy(out+*used,text,n+1);*used+=n;return 1;}
    size_t take=left>4?left-4:0;
    while(take&&((unsigned char)text[take]&0xc0)==0x80)--take;
    memcpy(out+*used,text,take);*used+=take;
    if(cap-*used>4){memcpy(out+*used,"\n...",4);*used+=4;}
    out[*used]=0;return 0;
}
static int uint_field(const struct parser *p,int i,uint32_t *out)
{
    if(i<0)return 0;size_t n=p->t[i].end-p->t[i].begin;if(!n||n>10)return 0;
    uint64_t v=0;for(size_t j=p->t[i].begin;j<p->t[i].end;++j){unsigned char c=p->s[j];
        if(!isdigit(c))return 0;v=v*10+(c-'0');if(v>RELOQ_UPDATE_LIMIT)return 0;}
    if(!v)return 0;*out=(uint32_t)v;return 1;
}
static int trusted_url(const char *url,const char *name)
{
    const char prefix[]="https://github.com/hozosch/Reloq-C/releases/download/";
    if(strncmp(url,prefix,sizeof prefix-1))return 0;const char *p=url+sizeof prefix-1,*tag=p;
    while(*p&&*p!='/'){unsigned char c=*p++;if(!isalnum(c)&&c!='.'&&c!='_'&&c!='-')return 0;}
    if(p==tag||*p++!='/'||(p-tag==2&&tag[0]=='.')||(p-tag==3&&tag[0]=='.'&&tag[1]=='.'))return 0;
    return !strcmp(p,name);
}
static int parse_release(const struct parser *p,int root,const unsigned current[3],
    uint64_t installed_epoch,int list,struct reloq_update *out,int *body_token)
{
    int draft=field(p,root,"draft"),pre=field(p,root,"prerelease"),assets=field(p,root,"assets");
    if(draft<0||pre<0||assets<0||p->t[assets].kind!='[')return -1;
    int draft_false=p->t[draft].end-p->t[draft].begin==5&&!memcmp(p->s+p->t[draft].begin,"false",5);
    int pre_false=p->t[pre].end-p->t[pre].begin==5&&!memcmp(p->s+p->t[pre].begin,"false",5);
    int draft_true=p->t[draft].end-p->t[draft].begin==4&&!memcmp(p->s+p->t[draft].begin,"true",4);
    int pre_true=p->t[pre].end-p->t[pre].begin==4&&!memcmp(p->s+p->t[pre].begin,"true",4);
    if(!draft_false||!pre_false)return list&&(draft_true||pre_true)?0:-1;
    int body=field(p,root,"body");if(body==-2)return -1;
    *body_token=body;uint64_t build_epoch=release_epoch(p,body);
    int result=0;
    for(int i=assets+1;i<p->t[assets].next;i=p->t[i].next){char name[96];
        int f=field(p,i,"name");if(f==-2)return -1;if(!copy_string(p,f,name,sizeof name))continue;
        const char *prefix="reloq-c-sapi5-";if(strncmp(name,prefix,strlen(prefix)))continue;
        unsigned candidate[3];const char *finish;if(!version(name+strlen(prefix),candidate,&finish)||strcmp(finish,"-setup.exe"))continue;
        if(!newer(candidate,current)&&!(same_version(candidate,current)&&installed_epoch&&build_epoch>installed_epoch))continue;
        struct reloq_update next={0};char digest[72];int u=field(p,i,"browser_download_url"),s=field(p,i,"size"),d=field(p,i,"digest");
        next.build_epoch=build_epoch;
        if(!copy_string(p,u,next.url,sizeof next.url)||!trusted_url(next.url,name)||
           !uint_field(p,s,&next.size)||!copy_string(p,d,digest,sizeof digest)||
           strlen(digest)!=71||strncmp(digest,"sha256:",7))return -1;
        for(int k=0;k<64;++k){unsigned char c=digest[k+7];if(!isxdigit(c))return -1;
            next.sha256[k]=(char)tolower(c);}
        memcpy(next.name,name,strlen(name)+1);
        size_t n=(size_t)(finish-(name+strlen(prefix)));memcpy(next.version,name+strlen(prefix),n);next.version[n]=0;
        if(result==0){*out=next;result=1;}else {unsigned best[3];const char *b;version(out->version,best,&b);
            if(newer(candidate,best)||(same_version(candidate,best)&&build_epoch>out->build_epoch))*out=next;}
    }
    return result;
}

struct release_record {char version[48];unsigned number[3];uint64_t epoch;char *notes;};
static int compare_records(const void *left,const void *right)
{
    const struct release_record *a=left,*b=right;
    if(newer(a->number,b->number))return -1;if(newer(b->number,a->number))return 1;
    return a->epoch>b->epoch?-1:a->epoch<b->epoch?1:0;
}

int reloq_update_parse_revision(const char *json,size_t length,const char *installed,
    uint64_t installed_epoch,struct reloq_update *out)
{
    if(!json||!out||!installed||length>2*1024*1024)return -1;
    unsigned current[3];const char *end;if(!version(installed,current,&end)||*end)return -1;
    struct parser p={.s=json,.n=length,.cap=100000};p.t=calloc((size_t)p.cap,sizeof *p.t);if(!p.t)return -1;
    int root=value(&p,0),result=-1;ws(&p);
    if(root<0||p.pos!=length||(p.t[root].kind!='{'&&p.t[root].kind!='['))goto done;
    int list=p.t[root].kind=='[',count=0;
    for(int i=list?root+1:root;i<(list?p.t[root].next:root+1);i=list?p.t[i].next:root+1)++count;
    struct release_record *records=calloc((size_t)(count?count:1),sizeof *records);
    struct reloq_update *next=calloc(1,sizeof *next);if(!records||!next){free(records);free(next);goto done;}
    int used=0;result=0;
    for(int i=list?root+1:root;i<(list?p.t[root].next:root+1);i=list?p.t[i].next:root+1) {
        int body=-1;memset(next,0,sizeof *next);
        int found=parse_release(&p,i,current,installed_epoch,list,next,&body);
        if(found<0){result=-1;break;}if(!found)continue;
        struct release_record *record=records+used++;const char *finish;
        memcpy(record->version,next->version,sizeof record->version);
        version(record->version,record->number,&finish);record->epoch=next->build_epoch;
        record->notes=notes_text(&p,body);
        if(!result){*out=*next;result=1;}else {unsigned best[3];version(out->version,best,&finish);
            if(newer(record->number,best)||(same_version(record->number,best)&&record->epoch>out->build_epoch))*out=*next;}
    }
    if(result==1) {
        qsort(records,(size_t)used,sizeof *records,compare_records);
        int note_count=0;const char *previous=NULL;
        for(int i=0;i<used;++i){struct release_record *r=records+i;
            if(previous&&!strcmp(previous,r->version))continue;previous=r->version;
            if(r->notes&&*r->notes)++note_count;}
        size_t length_used=0;previous=NULL;out->release_notes[0]=0;
        for(int i=0;i<used;++i){struct release_record *r=records+i;
            if(previous&&!strcmp(previous,r->version))continue;previous=r->version;
            if(!r->notes||!*r->notes)continue;
            if(length_used&&!append_notes(out->release_notes,sizeof out->release_notes,&length_used,"\n\n"))break;
            if(note_count!=1||strcmp(r->version,out->version)) {
                if(!append_notes(out->release_notes,sizeof out->release_notes,&length_used,r->version)||
                   !append_notes(out->release_notes,sizeof out->release_notes,&length_used,"\n"))break;
            }
            if(!append_notes(out->release_notes,sizeof out->release_notes,&length_used,r->notes))break;
        }
    }
    for(int i=0;i<used;++i)free(records[i].notes);free(records);free(next);
done:free(p.t);return result;
}

int reloq_update_parse(const char *json,size_t length,const char *installed,struct reloq_update *out)
{return reloq_update_parse_revision(json,length,installed,0,out);}
