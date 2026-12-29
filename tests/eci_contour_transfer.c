/* Exercise the public ECI interface without an NVDA or Python adapter. */
#include "reloq_eci.h"
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <assert.h>
#include <stdio.h>
#include <string.h>
struct wave {
    short buf[1024], pcm[220000];
    size_t n,cut;
};
static struct wave a,b,c;
static int ECICALL emit(ECIHand e, int type, int param, void *ptr) {
    (void)e;
    struct wave *w=ptr;
    if(type==eciWaveformBuffer) {
        assert(param>=0 && param<=1024 && w->n+param<=220000);
        memcpy(w->pcm+w->n,w->buf,(size_t)param*sizeof(short));
        w->n+=param;
    } else if(type==eciIndexReply && param==1)w->cut=w->n;
    return eciDataProcessed;
}
static void run(ECIHand e,struct wave *w,const char *prefix) {
    w->n=w->cut=0;
    eciRegisterCallback(e,emit,w);
    assert(eciSetOutputBuffer(e,1024,w->buf));
    if(*prefix)assert(eciAddText(e,prefix));
    assert(eciAddText(e,"Wollen wir heute "));
    assert(eciInsertIndex(e,1));
    assert(eciAddText(e,"ins Kino gehen?"));
    assert(eciSynthesize(e));
    assert(eciSynchronize(e));
    assert(w->n && w->cut && w->cut<w->n);
    assert(eciGetParam(e,eciLanguageDialect)==RELOQ_ECI_GERMAN);
}
int main(void) {
    ECIHand e=eciNewEx(RELOQ_ECI_GERMAN);
    assert(e);
    assert(eciSetParam(e,RELOQ_ECI_VOICE_MODE,RELOQ_ECI_VOICE_GENERIC)>=0);
    assert(eciSetParam(e,RELOQ_ECI_PROCESS_TAGS,1)>=0);
    assert(eciSetParam(e,eciSampleRate,3)>=0);
    run(e,&a,"");
    run(e,&b,"`vfc1.1 ");
    assert(eciGetParam(e,RELOQ_ECI_F0_CONTOUR)==RELOQ_ECI_ENGLISH_BRITAIN);
    assert(b.n==a.n && a.cut==b.cut && memcmp(a.pcm,b.pcm,a.n*sizeof *a.pcm));
    run(e,&c,"");
    assert(c.n==b.n && c.cut==b.cut && !memcmp(c.pcm,b.pcm,c.n*sizeof *c.pcm));
    run(e,&c,"`vfc0 ");
    assert(c.n==a.n && c.cut==a.cut && !memcmp(c.pcm,a.pcm,c.n*sizeof *c.pcm));
    assert(eciSetParam(e,RELOQ_ECI_F0_CONTOUR,RELOQ_ECI_ENGLISH_BRITAIN)==0);
    run(e,&c,"");
    assert(c.n==b.n && c.cut==b.cut && !memcmp(c.pcm,b.pcm,c.n*sizeof *c.pcm));
    assert(eciSetParam(e,RELOQ_ECI_F0_CONTOUR,0x60000)<0);
    printf("German speech with British English contour, index at %zu of %zu samples. Native ECI passed.\n",a.cut,a.n);
    eciDelete(e);
    return 0;
}
