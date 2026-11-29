#ifndef RELOQ_HEADSIZE_BLEND_H
#define RELOQ_HEADSIZE_BLEND_H
/* Modify only the five steps on the smaller side of a discontinuity.
 * The returned 0..1 value is the portion of the higher pole to bypass. */
float reloq_headsize_blend(int gender,int head,float rate,float controls[62]);
unsigned reloq_headsize_reference_formants(int gender,int head,float rate);
long reloq_headsize_8k_voice_adjustment(int gender,int head,float rate);
#endif
