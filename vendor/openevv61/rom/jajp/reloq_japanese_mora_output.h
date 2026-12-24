/* Spell a planned reading in the synthesizer's Japanese sound alphabet.
 * The notation is internal. For example, S represents the onset of shi. */
#ifndef RELOQ_JAPANESE_MORA_OUTPUT_H
#define RELOQ_JAPANESE_MORA_OUTPUT_H
#include <string.h>
#include "reloq_japanese_mora.h"

/* Compose a consonant and vowel, or the full-width space used for gaps
 * in the syllabary. The caller handles long vowels, Q and N separately. */
static inline size_t jp_spell_mora(unsigned row, unsigned v, uint8_t out[3])
{
    static const char onset[][3] = {
        [JP_K]="k", [JP_KY]="ky", [JP_S]="s", [JP_SH]="S", [JP_T]="t",
        [JP_CH]="tS", [JP_TS]="ts", [JP_P]="p", [JP_PY]="py", [JP_H]="h",
        [JP_HY]="cy", [JP_F]="f", [JP_N]="n", [JP_NY]="ny", [JP_M]="m",
        [JP_MY]="my", [JP_R]="r", [JP_RY]="ry", [JP_Y]="y", [JP_W]="w",
        [JP_G]="g", [JP_GY]="gy", [JP_Z]="z", [JP_J]="dZ", [JP_D]="d",
        [JP_B]="b", [JP_BY]="by", [JP_TY]="ty", [JP_FY]="fy", [JP_DY]="dy",
        [JP_VOWEL]=""
    };
    const char *prefix = onset[row];
    switch (row) {
    case JP_KY: case JP_PY: case JP_HY: case JP_NY:
    case JP_MY: case JP_RY: case JP_GY: case JP_BY:
        if (v == JP_I || v == JP_E) prefix = NULL;
        break;
    case JP_TY: case JP_FY: case JP_DY:
        if (v == JP_I) prefix = row == JP_TY ? "t" : row == JP_FY ? "f" : "d";
        else if (v != JP_U) prefix = NULL;
        break;
    case JP_H:
        if (v == JP_I) prefix = "c";
        if (v == JP_U) prefix = "f";
        break;
    case JP_S: if (v == JP_I) prefix = onset[JP_SH]; break;
    case JP_Z: if (v == JP_I) prefix = onset[JP_J]; break;
    case JP_TS:
        if (v != JP_U) prefix = onset[v == JP_I ? JP_CH : JP_T];
        break;
    case JP_Y:
        if (v == JP_I) prefix = "";
        if (v == JP_E) prefix = "i";
        break;
    case JP_W: if (v != JP_A) prefix = ""; break;
    }
    if (!prefix) {
        out[0] = 0x81;
        out[1] = 0x40;
        return 2;
    }
    size_t n = 0;
    while (*prefix) out[n++] = (uint8_t)*prefix++;
    out[n++] = (uint8_t)"aiueo"[v];
    return n;
}

/* Append one run. As in the enclosing phrase writer, the caller provides
 * room for the notation (at most three bytes per mora), accent and NUL.
 * Keep a running cursor so that each run scans the existing text once. */
static inline void jp_append_reading(uint8_t *out, const uint8_t *codes,
                                     size_t count, size_t accent)
{
    size_t n = strlen((const char *)out);
    for (size_t i = 0; i <= count; ++i) {
        if (accent && i == accent) out[n++] = '\'';
        if (i == count) break;
        unsigned code = codes[i], row = code >> 3, v = code & 7;
        if (code == 0xff) break;
        if (v > JP_O) {
            if (code == 0xfd) out[n++] = 'Q';
            if (code == 0xfe) out[n++] = 'N';
            continue;
        }
        /* An accent can intervene between a length or gemination mark
         * and the sound it modifies. */
        size_t end = n;
        if (end && out[end-1] == '\'') --end;
        if (row == JP_LONG) {
            if (end && out[n-1] != 'N') {
                out[end-1] = (uint8_t)(out[end-1] - 0x20);
                if (!out[end-1]) n = end-1;
            }
            continue;
        }
        uint8_t sound[3];
        size_t size = jp_spell_mora(row, v, sound);
        if (end && out[end-1] == 'Q') out[end-1] = sound[0];
        memcpy(out+n, sound, size);
        n += size;
    }
    out[n] = 0;
}
#endif
