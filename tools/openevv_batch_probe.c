/* Research-only OpenEVV comparison driver. This program links an externally
 * built reference library and is not part of ReLoq's speech frontend. Each
 * input line is a mode byte ('p' or 'a'), a tab, and one Shift-JIS text.
 * The matching phoneme annotation is returned on one output line. */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct OldInst OldInst;
extern void evv_port_start(void);
extern void evv_port_finish(void);
extern void evvRunStaticInitialisers(void);
extern OldInst *eo_new(void);
extern int es_delete(OldInst *);
extern void eo_registerCallback(OldInst *,void *,void *);
extern int ev_setOutputBuffer(OldInst *,int32_t,void *);
extern int ev_setOutputToPhonemeCallback(OldInst *,int32_t,void *);
extern int32_t ev_setParam(OldInst *,int32_t,int32_t);
extern int et_insertIndex(OldInst *,int32_t);
extern int et_addText(OldInst *,const char *);
extern int et_synthesize(OldInst *);
extern int eo_speaking(OldInst *);
extern void eo_synchronizeSynth(OldInst *);

enum { PHONEME_BUFFER=1, DATA_PROCESSED=1, DATA_ABORT=2, FRAME=2048 };
static int16_t output[FRAME];
static int32_t phones[2048];
static char answer[65536];
static size_t used;
static int overflow;

static int callback(OldInst *h,int msg,long param,void *data)
{
    (void)h;(void)data;
    if(msg==PHONEME_BUFFER&&param>0) {
        size_t lim=(unsigned long)param>sizeof phones/sizeof phones[0]
            ? sizeof phones : (size_t)param*sizeof phones[0];
        size_t n=strnlen((const char *)phones,lim);
        if(used&&used+1<sizeof answer)answer[used++]=' ';
        if(n>=sizeof answer-used){overflow=1;return DATA_ABORT;}
        memcpy(answer+used,phones,n);used+=n;answer[used]=0;
    }
    return DATA_PROCESSED;
}

int main(void)
{
    char *line=NULL;size_t cap=0;ssize_t n;int result=0;
    evv_port_start();evvRunStaticInitialisers();
    OldInst *h=eo_new();
    if(!h){evv_port_finish();return 3;}
    eo_registerCallback(h,(void *)(uintptr_t)callback,NULL);
    if(!ev_setOutputBuffer(h,FRAME,output)||
       !ev_setOutputToPhonemeCallback(h,(int32_t)(sizeof phones/sizeof phones[0]),phones)||
       ev_setParam(h,4,1)<0){result=4;goto done;}
    while((n=getline(&line,&cap,stdin))>0) {
        while(n>0&&(line[n-1]=='\n'||line[n-1]=='\r'))line[--n]=0;
        if(n<3||n>16384||line[1]!='\t'||(line[0]!='p'&&line[0]!='a')||
           memchr(line+2,'\t',(size_t)n-2)||memchr(line+2,0,(size_t)n-2)){
            result=2;break;
        }
        memset(phones,0,sizeof phones);used=0;overflow=0;answer[0]=0;
        if(ev_setParam(h,1,line[0]=='a')<0||!et_insertIndex(h,4242)||
           !et_addText(h,line+2)||!et_synthesize(h)){result=5;break;}
        struct timespec begin,now,nap={0,100000};
        if(clock_gettime(CLOCK_MONOTONIC,&begin)){result=6;break;}
        while(eo_speaking(h)) {
            nanosleep(&nap,NULL);
            if(clock_gettime(CLOCK_MONOTONIC,&now)||now.tv_sec-begin.tv_sec>15){result=7;break;}
        }
        if(result)break;
        eo_synchronizeSynth(h);
        if(overflow||!used||memchr(answer,'\n',used)||memchr(answer,'\r',used)||
           fwrite(answer,1,used,stdout)!=used||putchar('\n')==EOF||fflush(stdout)){
            result=8;break;
        }
    }
    if(ferror(stdin))result=9;
done:
    es_delete(h);free(line);evv_port_finish();
    if(result)fprintf(stderr,"OpenEVV batch comparison failed (stage %d)\n",result);
    return result;
}
