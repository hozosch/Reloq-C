/* Only the diagnostic dialog owns this session-local event. No registry
 * entry, text, file, audio or other payload is exchanged across processes. */
#ifndef RELOQ_SAPI_PITCH_PROBE_H
#define RELOQ_SAPI_PITCH_PROBE_H
#ifdef RELOQ_SAPI_TEST_HOST
extern int sapi_test_pitch_probe;
static inline int pitch_probe_enabled(void){return sapi_test_pitch_probe;}
#else
#define RELOQ_PITCH_PROBE_EVENT L"Local\\ReLoqC.SAPI5.PitchProbe.1"
static inline int pitch_probe_enabled(void)
{
    HANDLE h=OpenEventW(SYNCHRONIZE,FALSE,RELOQ_PITCH_PROBE_EVENT);
    if(!h)return 0;
    int enabled=WaitForSingleObject(h,0)==WAIT_OBJECT_0;
    CloseHandle(h);return enabled;
}
#endif
#endif
