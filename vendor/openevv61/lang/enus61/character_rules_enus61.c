/* English character names at the input projection boundary. */
#include "delta_rules_enus61.h"
#include "reloq61_rule_calls_enus61.h"
#include "reloq61_english_characters.h"
#include "reloq61_english_plan.h"

int32_t reloq_enus61_eng_char_name(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    if (!state || !p1 || !p2) return 94;
    const struct english_character_context context =
        english_spelling_context(state, 0, reloq_enus61_insert_space);
    struct reloq61_english_letter_mark mark;
    int capture = reloq61_english_letter_begin(state, p1, p2, &mark);
    int status = english_character(state, p1, p2, &context);
    if (capture && !status) reloq61_english_letter_end(&mark);
    return status;
}
