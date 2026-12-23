/* Convert an input character record into its decimal value. */
#ifndef RELOQ61_DIGIT_INPUT_H
#define RELOQ61_DIGIT_INPUT_H

#include "reloq61_scalar_state.h"

/* In the existing input alphabets, the ten decimal symbols are contiguous. */
enum { RELOQ61_DIGIT_ZERO = 53, RELOQ61_DIGIT_COUNT = 10 };

static inline int32_t reloq61_input_token_number(void *state,
                                                 int32_t input,
                                                 int32_t output)
{
    delta_state *d = state;
    delta_loc result = {0};
    unsigned char actual[8] = {0};
    unsigned char expected[8] = {0};
    if (!reloq_scalar_begin(d)) return 94;
    if (!input || !output) return reloq_scalar_finish(d, 94);
    const delta_stmt *type = &vstmtbl[1];
    if (type->length < 5 || type->length > 7)
        return reloq_scalar_finish(d, 94);
    /* Existing rule arguments hold five or six bytes inline; the seventh
       byte, for Italian, is zero-filled in the original rule's frame. */
    memcpy(actual, (const unsigned char *)EVV_AT(void *, input) + 4,
           type->length == 5 ? 5 : 6);
    /* Preserve the provider's output conversion, including an aliased cell. */
    (void)get_parm(d, &result, EVV_AT(delta_loc *, output), DK_SHORT2);
    for (int32_t digit = 0; digit < RELOQ61_DIGIT_COUNT; ++digit) {
        int32_t code = RELOQ61_DIGIT_ZERO + digit;
        vinitflds(d, 1, expected, &code);
        if (memcmp(actual, expected, (size_t)type->length) == 0) {
            EVV_AT(delta_loc *, output)->field = (int16_t)digit;
            return reloq_scalar_finish(d, 0);
        }
    }
    return reloq_scalar_finish(d, 94);
}

/* Read the digit at a token boundary. The caller owns the scan cursor. */
static inline int reloq61_scan_token_digit(delta_state *d, const delta_token *token)
{
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    int matched = -1;
    v->fence_count = 0;
    lpta_loadp(d, token);
    if (!setscan_l(d, 1)) {
        /* Skip synchronization nodes, then inspect the first character. The
         * old string test also requires one successful scan advance after a
         * match, including at the end of a malformed or incomplete stream. */
        for (size_t steps = 0; steps < 200000; ++steps) {
            int32_t node = vgetsc(d, 1, 0, v->scan_ptr, 1);
            if (!node) break;
            if ((*EVV_AT(const int32_t *, node) & 2) == 0) {
                void *fields = TFLDS(EVV_AT(void *, node));
                unsigned char code = *(const unsigned char *)
                    delta_record_field(&vstmtbl[1], 0, fields);
                if (code >= RELOQ61_DIGIT_ZERO &&
                    code < RELOQ61_DIGIT_ZERO + RELOQ61_DIGIT_COUNT &&
                    vscanadv(d, 1, 1))
                    matched = code - RELOQ61_DIGIT_ZERO;
                break;
            }
            if (!vscanadv(d, 1, 1)) break;
        }
    }
    return matched;
}

/* A token position identifies the first character in the existing input
 * stream. Use the provider's ordinary scan primitives with its character
 * fence disabled, and restore the caller's position and scan state. */
static inline int32_t reloq61_input_token_digit(void *state,
                                                int32_t input,
                                                int32_t output)
{
    delta_state *d = state;
    delta_loc result = {0};
    delta_token token = {0};
    if (!reloq_scalar_begin(d)) return 94;
    if (!input || !output) return reloq_scalar_finish(d, 94);
    token.value = EVV_AT(const delta_loc *, input)->value;
    (void)get_parm(d, &result, EVV_AT(delta_loc *, output), DK_SHORT2);

    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    delta_tpos old_left = d->lpta;
    unsigned char old_scan[8];
    memcpy(old_scan, &v->scan_ptr, sizeof old_scan);
    int8_t old_fence = v->fence_count;
    int8_t old_compare = v->compared_equal;
    int matched = reloq61_scan_token_digit(d, &token);
    d->lpta = old_left;
    memcpy(&v->scan_ptr, old_scan, sizeof old_scan);
    v->fence_count = old_fence;
    v->compared_equal = old_compare;
    if (matched < 0) return reloq_scalar_finish(d, 94);
    EVV_AT(delta_loc *, output)->field = (int16_t)matched;
    return reloq_scalar_finish(d, 0);
}
#endif
