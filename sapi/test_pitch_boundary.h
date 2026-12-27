/* Find the middle of the first sustained quiet interval in the control audio.
 * SAPI word events can arrive during the preceding vowel. They cannot
 * serve as an independent check of a pitch switch. */
static size_t test_phrase_break(const short *pcm,size_t n,unsigned rate,unsigned ms)
{
    size_t quiet=0;
    int spoken=0;
    for(size_t i=0;i<n;++i){
        if(pcm[i]<-40||pcm[i]>40){
            if(spoken&&quiet>=rate*ms/1000)return i-quiet/2;
            spoken=1;quiet=0;
        }else ++quiet;
    }
    return 0;
}
