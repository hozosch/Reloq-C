/* Private storage of the Japanese number reader. PhraseTable and the
 * normalized-number tests use the same offsets. Keep each group of morae
 * and its accent together when a counter joins a long numeral. */
#ifndef NUMREAD_H
#define NUMREAD_H

#include <stdint.h>

#define NR_OWNER_AT     0
#define NR_READ         ((int)sizeof(void *))
#define NR_READ_N       8

#define RD_COUNT        0x00      /* uint8, how many codes are in it */
#define RD_LEN          0x01      /* uint8, how long the reading runs */
#define RD_A            0x02      /* int16 [5], stride 4 from here */
#define RD_B            0x04      /* int16 [5], stride 4 from here */
#define RD_PAIR_N       5
#define RD_PAIR_SIZE    4
#define RD_CODES        (RD_A + RD_PAIR_N * RD_PAIR_SIZE)
/* The numeral may use every slot. Reserve room for a full counter
 * (up to nine more morae) and keep the next reading aligned. */
#define RD_NUMERAL_N    22
#define RD_CODES_N      (RD_NUMERAL_N + 10)
#define NR_READ_SIZE    (RD_CODES + RD_CODES_N)

/* The first half contains the segmentation and the second the normalized tokens. */
#define NR_SUBSTR       (NR_READ + NR_READ_N * NR_READ_SIZE)
#define NR_SUBSTR_N     40
#define NR_SUBSTR_HALF  20
#define NR_SUBSTR_SIZE  0x46

#define SS_KIND         0x00      /* uint8, which of the eight readings */
#define SS_COUNT        0x01      /* uint8, how many codes are in it */
#define SS_CODES        0x02      /* uint8 [32] */
#define SS_FROM         0x22      /* int16, where in the digits it starts */
#define SS_TO           0x24      /* int16, and where it ends */
#define SS_MORE         0x26      /* uint8 [32], a second run beside them */
#define SS_CODES_N      32        /* 2 + 32 + 2 + 2 + 32 is 0x46 to the byte */

/* Both arrays are thirty-two long and `Init' clears thirty-one of each, so
   the last byte of either keeps whatever was there. Nothing read so far
   reads one without having written it first. */
#define SS_CLEARED      31

/* How many readings one number can ask for.
 *
 * The record holds eight and IBM's `Do' keeps eight on its stack to count
 * the pairs in each, but nothing in `ApplySRule' stops it making more: every
 * substring may start one, and the digit-by-digit road starts one every two
 * digits. Twenty substrings of thirty-two codes can therefore ask for
 * hundreds, and IBM then walks off the end of its own frame -- which is what
 * stopped the harness driving its object dead, its own loop counter gone.
 *
 * Ours keeps as many as can be asked for and copies the first eight into the
 * record, which is what IBM copies. Past the eighth the two do not agree,
 * and cannot: IBM is reading and writing its caller's stack there. */
#define NR_READINGS_MOST (NR_SUBSTR_HALF * SS_CODES_N)

/* What Do leaves for its caller, and the digits it was given. */
#define NR_ANSWER       (NR_SUBSTR + NR_SUBSTR_N * NR_SUBSTR_SIZE)
#define NR_ANSWER_N     NR_READ_N
#define NR_COUNT        (NR_ANSWER + NR_ANSWER_N * 2)
#define NR_DIGITS       (NR_COUNT + 1)
#define NR_ROOM         (NR_DIGITS + 256)

/* Reaching into it. */
#define NR_P(nr, off)       ((uint8_t *)(nr) + (off))
#define NR_B(nr, off)       (*NR_P((nr), (off)))
#define NR_S16(nr, off)     (*(int16_t *)NR_P((nr), (off)))
#define NR_READ_AT(nr, i)   NR_P((nr), NR_READ + (i) * NR_READ_SIZE)
#define NR_SUBSTR_AT(nr, i) NR_P((nr), NR_SUBSTR + (i) * NR_SUBSTR_SIZE)
#define NR_DIGIT_AT(nr, i)  NR_B((nr), NR_DIGITS + (i))
#define NR_ANSWER_AT(nr, i) NR_S16((nr), NR_ANSWER + (i) * 2)

/* One reading's own fields, which are reached off its own base rather than
   off the record's. */
#define RD_B8(rd, off)  (*((uint8_t *)(rd) + (off)))
#define RD_A_AT(rd, i)  (*(int16_t *)((uint8_t *)(rd) + RD_A + (i) * RD_PAIR_SIZE))
#define RD_B_AT(rd, i)  (*(int16_t *)((uint8_t *)(rd) + RD_B + (i) * RD_PAIR_SIZE))

/* And one substring's. */
#define SS_B8(ss, off)  (*((uint8_t *)(ss) + (off)))
#define SS_S16(ss, off) (*(int16_t *)((uint8_t *)(ss) + (off)))

#endif
