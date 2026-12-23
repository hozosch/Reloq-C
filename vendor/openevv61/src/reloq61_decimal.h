/* Decimal operations on the language provider's argument cells. */
#ifndef RELOQ61_DECIMAL_H
#define RELOQ61_DECIMAL_H

#include <stdint.h>

enum reloq61_decimal_scale {
    RELOQ61_THOUSANDTHS,
    RELOQ61_GERMAN_TEN_THOUSANDTHS
};

int32_t reloq61_decimal_remainder(void *state, int32_t number, int32_t divisor,
                                  int32_t output);
int32_t reloq61_decimal_split(void *state, int32_t number, int32_t digit,
                              enum reloq61_decimal_scale scale);
int32_t reloq61_decimal_read(void *state, int32_t left, int32_t right,
                             int32_t output, int16_t kind);

#endif
