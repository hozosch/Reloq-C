/* Shared decimal arithmetic and reading of bounded input-token ranges. */
#include "reloq61_decimal.h"
#include "reloq61_digit_input.h"

/* Convert through the provider for inline and record-backed arguments.
 * In particular, reading a record may reset its field selector. */
static int32_t long_parameter(delta_state *d, int32_t ref)
{
    delta_loc cell = {0};
    (void)get_parm(d, &cell, EVV_AT(delta_loc *, ref), DK_LONG);
    return cell.value;
}

int32_t reloq61_decimal_remainder(void *state, int32_t number, int32_t divisor,
                                  int32_t output)
{
    if (!reloq_scalar_begin(state)) return 94;
    if (!number || !divisor || !output) return reloq_scalar_finish(state, 94);
    int32_t x = long_parameter(state, number);
    int32_t y = long_parameter(state, divisor);
    (void)long_parameter(state, output);
    if (!y) return reloq_scalar_finish(state, 94);
    /* Widen first so even INT32_MIN with divisor -1 has a defined result. */
    EVV_AT(delta_loc *, output)->value = (int32_t)((int64_t)x % y);
    return reloq_scalar_finish(state, 0);
}

/* For ordinary stress codes the quotient is simply truncation towards zero.
 * Large values can overflow the provider's 32-bit fixed-point representation.
 * Keep that boundary explicit. German scales before dividing by ten, whereas
 * the other adapters use a single scale for the quotient. */
static int32_t without_last_digit(int32_t value, enum reloq61_decimal_scale scale)
{
    int german = scale == RELOQ61_GERMAN_TEN_THOUSANDTHS;
    uint32_t units = german ? 10000u : 1000u;
    int64_t product = (int64_t)value * units;
    if (product >= INT32_MIN && product <= INT32_MAX) return value / 10;
    int32_t scaled = (int32_t)(uint32_t)product;
    if (german) scaled = delta_muldiv(scaled, 1, 10, 1);
    /* A one-unit adjustment away from zero precedes truncation. */
    uint32_t adjusted = (uint32_t)scaled + (scaled < 0 ? UINT32_MAX : 1u);
    return delta_fixed_int((int32_t)adjusted);
}

int32_t reloq61_decimal_split(void *state, int32_t number, int32_t digit,
                              enum reloq61_decimal_scale scale)
{
    if (!reloq_scalar_begin(state)) return 94;
    if (!number || !digit) return reloq_scalar_finish(state, 94);
    int32_t x = long_parameter(state, number);
    (void)long_parameter(state, digit);
    /* The digit is the final write when both parameters name one cell. */
    EVV_AT(delta_loc *, number)->value = without_last_digit(x, scale);
    EVV_AT(delta_loc *, digit)->value = x % 10;
    return reloq_scalar_finish(state, 0);
}

/* Input positions delimit the number. Walk from the units towards the most
 * significant digit. A failed character lookup leaves the last digit in the
 * input register (initially zero). This matters for mixed-token ranges. */
int32_t reloq61_decimal_read(void *state, int32_t left, int32_t right,
                             int32_t output, int16_t kind)
{
    delta_state *d = state;
    if (!reloq_scalar_begin(d)) return 94;
    if (!left || !right || !output || (kind != DK_LONG && kind != DK_SHORT2))
        return reloq_scalar_finish(d, 94);

    int32_t stop = EVV_AT(const delta_loc *, left)->value;
    delta_token token = {.value = EVV_AT(const delta_loc *, right)->value};
    delta_loc *out = EVV_AT(delta_loc *, output);
    delta_loc converted = {0};
    (void)get_parm(d, &converted, out, kind);

    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    delta_tpos saved_left = d->lpta;
    unsigned char saved_scan[8];
    memcpy(saved_scan, &v->scan_ptr, sizeof saved_scan);
    int8_t saved_fences = v->fence_count, saved_compare = v->compared_equal;
    v->fence_count = 0;

    /* Unsigned arithmetic implements the cell widths even for long inputs.
     * Limit traversal of damaged lists and reject an unreachable endpoint. */
    uint32_t value = 0, place = 1, digit = 0;
    for (size_t steps = 0; token.value != stop && steps < 200000; ++steps) {
        if (!token.value || deltaErrorThrown(d)) break;
        int found = reloq61_scan_token_digit(d, &token);
        if (found >= 0) digit = (uint32_t)found;
        value += place * digit;
        place *= 10u;
        lpta_loadp(d, &token);
        if (setscan_l(d, 1) || advance_tok(d) || v->scan_ptr == token.value) break;
        token.value = v->scan_ptr;
    }

    d->lpta = saved_left;
    memcpy(&v->scan_ptr, saved_scan, sizeof saved_scan);
    v->fence_count = saved_fences;
    v->compared_equal = saved_compare;
    if (token.value != stop) return reloq_scalar_finish(d, 94);
    if (kind == DK_SHORT2)
        out->field = (int16_t)(uint16_t)value;
    else
        out->value = (int32_t)value;
    return reloq_scalar_finish(d, 0);
}
