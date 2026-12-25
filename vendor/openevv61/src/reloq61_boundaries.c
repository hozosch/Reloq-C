/* Shared rules for the two projections of input text. Language decisions
 * (word ends, punctuation and range conversion) stay with their owners. */
#include <string.h>
#include "delta.h"
#include "delta_rules_c.h"
#include "reloq61_boundaries.h"
#include "reloq61_digit_input.h"

enum { INPUT = 1, SPACE = 72, PERIOD = 65, LEFT_EDGE = 624 };
static const uint8_t separator[] = {199, SPACE};

/* The editor can move a boundary during an insertion. Keep the arguments
 * and intermediate positions registered with it for the entire operation. */
struct boundary_work {
    delta_rule_block scope;
    delta_loc points[4];
    int32_t result;
};

static void select_point(delta_state *d, int32_t position)
{
    delta_token point = {.value = position};
    lpta_loadp(d, &point);
}

static int take_space(delta_state *d)
{
    const uint8_t space = SPACE;
    return !test_string_s(d, INPUT, 1, &space);
}

static int skip_spaces(delta_state *d)
{
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    for (;;) {
        int32_t before = v->scan_ptr;
        if (!take_space(d)) {
            v->scan_ptr = before;
            break;
        }
        if (v->scan_ptr == before) return 94;
    }
    return 0;
}

/* The period and any following spaces are optional. Publish the exact
 * boundary before the digit, only after confirming a complete token. */
static int before_number(delta_state *d, delta_loc *p)
{
    const uint8_t prefix = PERIOD;
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    select_point(d, p[0].value);
    if (setscan_r(d, INPUT)) return 94;
    int32_t start = v->scan_ptr;
    if (test_string_s(d, INPUT, 1, &prefix)) v->scan_ptr = start;
    if (skip_spaces(d)) return 94;
    int32_t digit = v->scan_ptr;
    if (testFldeq(d, INPUT, 3, 2) || advance_tok(d)) return 94;
    p[1].value = digit;
    return 0;
}

/* Consecutive spaces can collapse only if the intermediate position has
 * no boundary on the original input projection. */
static int merge_spaces(delta_state *d, delta_loc *p)
{
    delta_vars *v = EVV_AT(delta_vars *, d->vars);
    select_point(d, p[0].value);
    if (setscan_l(d, INPUT) || !take_space(d)) return 0;
    int32_t middle = v->scan_ptr;
    if (!take_space(d)) return 0;
    delta_token left = {.value = v->scan_ptr}, end = {.value = p[0].value};
    select_point(d, middle);
    if (!setscan_l(d, 0)) return 0;
    const uint8_t space = SPACE;
    lpta_rpta_loadp(d, &left, &end);
    (void)insert_2pt_s(d, INPUT, 1, &space, 0);
    return 0;
}

static int insert_space_between(delta_state *d, int32_t position)
{
    select_point(d, position);
    if (!setscan_l(d, INPUT)) {
        int32_t edge;
        memcpy(&edge, (const uint8_t *)d + DG_BASE + LEFT_EDGE, sizeof edge);
        /* The left edge may be separated from this position by several
         * synchronization marks. A plain pointer comparison would add
         * an extra space at the beginning of some fragmented utterances. */
        delta_vars *v = EVV_AT(delta_vars *, d->vars);
        int32_t start = v->scan_ptr;
        if (take_space(d)) return 0;
        v->scan_ptr = start;
        select_point(d, edge);
        if (!test_ptr(d)) return 0;
    }
    select_point(d, position);
    if (!setscan_r(d, INPUT) && take_space(d)) return 0;
    select_point(d, position);
    insert_r(d, INPUT, sizeof separator, separator, 0);
    return 0;
}

static void separate(delta_state *d, int32_t position)
{
    d->rpta.flags = 1;
    d->rpta.node = position;
    d->rpta.offset = 0;
    insert_l(d, INPUT, sizeof separator, separator, 0);
}

/* An English day of the month spans one or two numeric tokens.
 * Read from the normalized input so an expanded month abbreviation
 * and its full spelling always use the same test. */
static int take_digit(delta_state *d)
{
    if (testFldeq(d, INPUT, 3, 2)) return -1;
    for (int i = 0; i < RELOQ61_DIGIT_COUNT; ++i)
        if (!testFldeq(d, INPUT, 0, RELOQ61_DIGIT_ZERO + i))
            return advance_tok(d) ? -1 : i;
    return -1;
}

static int take_symbol(delta_state *d, uint8_t symbol)
{
    return !testFldeq(d, INPUT, 0, symbol) && !advance_tok(d);
}

/* Only a comma-separated continuation can turn a list of days into
 * a date followed by a time. Leave the untouched clock to the regular
 * English number and time rules, including their handling of indices. */
static int clock_after_date(delta_state *d, const struct reloq61_boundary_language *lang,
                            delta_loc *p, int hour)
{
    enum { COMMA = 64, COLON = 67, LOWER_A = 1, UPPER_A = 6, LOWER_P = 22,
           UPPER_P = 43, LOWER_M = 20, UPPER_M = 41 };
    if (hour > 24) return 0;
    if (take_symbol(d, COLON)) {
        int tens = take_digit(d);
        if (tens < 0 || tens > 5 || take_digit(d) < 0 || !testFldeq(d, INPUT, 3, 2))
            return 0;
    } else {
        if (hour > 12 || !take_space(d) || skip_spaces(d)) return 0;
        if (!(take_symbol(d, LOWER_A) || take_symbol(d, UPPER_A) ||
              take_symbol(d, LOWER_P) || take_symbol(d, UPPER_P))) return 0;
        (void)take_symbol(d, PERIOD);
        if (!(take_symbol(d, LOWER_M) || take_symbol(d, UPPER_M))) return 0;
        int32_t saved = p[1].value;
        p[1].value = EVV_AT(delta_vars *, d->vars)->scan_ptr;
        int word_continues = lang->word_end(d, EVV_REF(d), EVV_REF(p + 1));
        p[1].value = saved;
        if (word_continues) return 0;
    }
    select_point(d, p[0].value);
    if (setscan_l(d, INPUT) || skip_spaces(d)) return 0;
    return !testFldeq(d, INPUT, 0, COMMA);
}

static int english_day(delta_state *d, const struct reloq61_boundary_language *lang,
                       delta_loc *p)
{
    if (!p[0].value) return 94;
    select_point(d, p[0].value);
    if (setscan_r(d, INPUT)) return 94;
    int day = take_digit(d);
    if (day < 0) return 94;
    int units = take_digit(d);
    if (units >= 0) day = 10 * day + units;
    if (day < 1 || day > 31) return 94;
    p[1].value = EVV_AT(delta_vars *, d->vars)->scan_ptr;

    if (clock_after_date(d, lang, p, day)) return 94;
    return lang->word_end(d, EVV_REF(d), EVV_REF(p + 1)) ? 94 : 0;
}

static int apply_boundary(delta_state *d, const struct reloq61_boundary_language *language,
                          enum reloq61_boundary_action action, delta_loc *p)
{
    int32_t owner = EVV_REF(d);
    switch (action) {
    case RELOQ_ENGLISH_DAY:
        return english_day(d, language, p);
    case RELOQ_PRECEDES_NUMBER:
        return before_number(d, p);
    case RELOQ_AFTER_SLASH:
        select_point(d, p[0].value);
        if (setscan_r(d, INPUT) || testFldeq(d, INPUT, 2, 0) || advance_tok(d)) return 94;
        language->punctuate(d, owner, EVV_REF(p), EVV_REF(p + 1));
        return 0;
    case RELOQ_MERGE_SPACES:
        return merge_spaces(d, p);
    case RELOQ_INSERT_SPACE:
        return insert_space_between(d, p[0].value);
    case RELOQ_SEPARATE_TOKENS:
        if (!language->word_end(d, owner, EVV_REF(p))) return 94;
        separate(d, p[0].value);
        if (language->separation_count) {
            uint8_t *field = (uint8_t *)d + DG_BASE + language->separation_count;
            uint16_t count;
            memcpy(&count, field, sizeof count);
            ++count;
            memcpy(field, &count, sizeof count);
        }
        return 0;
    case RELOQ_COPY_TOKEN:
        language->copy(d, owner, EVV_REF(p), EVV_REF(p+1), EVV_REF(p+2), EVV_REF(p+3));
        separate(d, p[2].value);
        return 0;
    }
    return 94;
}

int32_t reloq61_boundary(void *state, const struct reloq61_boundary_language *language,
                         enum reloq61_boundary_action action, const int32_t *positions)
{
    delta_state *d = state;
    if (!d || !d->vars || !language || !positions || deltaErrorThrown(d)) return 94;
    unsigned count = action == RELOQ_COPY_TOKEN ? 4 :
        (action == RELOQ_PRECEDES_NUMBER || action == RELOQ_AFTER_SLASH ||
         action == RELOQ_ENGLISH_DAY ? 2 : 1);
    for (unsigned i = 0; i < count; ++i) if (!positions[i]) return 94;
    struct boundary_work *w = evv_frame_push(sizeof *w);
    if (!w) return 94;
    memset(w, 0, sizeof *w);
    w->result = 94;
    volatile int entered = 0;
    if (EVV_LAND_SAVE((intptr_t)w->scope.landing)) goto done;
    if (ventproc(d, &w->scope.rec, w->scope.fence[0], w->scope.fence[1],
                 w->scope.fence[2], w->scope.landing)) goto done;
    entered = 1;
    for (unsigned i = 0; i < count; ++i)
        if (get_parm(d, &w->points[i], EVV_AT(delta_loc *, positions[i]), DK_SYNC)) goto done;
    fence(d, 0, NULL);
    EVV_AT(delta_vars *, d->vars)->testing = 0;
    w->result = apply_boundary(d, language, action, w->points);
    if (!w->result && count > 1) {
        unsigned output = count == 4 ? 2 : 1;
        memcpy(EVV_AT(uint8_t *, positions[output]) + 4, &w->points[output].value, 4);
    }
done:
    if (entered && vretproc(d, w->result ? 94 : 1)) w->result = 94;
    int32_t result = w->result;
    evv_land_forget((uintptr_t)w, (uintptr_t)w + sizeof *w);
    evv_frame_pop(w);
    return result;
}
