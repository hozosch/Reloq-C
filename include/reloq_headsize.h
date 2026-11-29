#ifndef RELOQ_HEADSIZE_H
#define RELOQ_HEADSIZE_H

/* Smooth the upper formant when native voice models change their number of
 * poles. Controls use the common ECI acoustic frame layout. */
void reloq_headsize_smooth(int head, int gender, float sample_rate, float controls[62]);
int reloq_headsize_source_offset(int gender, int head, int sample_rate);
float reloq_headsize_headroom(int gender, int head, int sample_rate);

#endif
