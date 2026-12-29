/* English character names at the input projection boundary. */
#include "delta_rules_engb61.h"
#include "reloq61_rule_calls_engb61.h"
#include "reloq61_english_characters.h"

int32_t reloq_engb61_eng_char_name(void *state,int32_t p0,int32_t p1,int32_t p2)
{
    (void)p0;
    if (!state || !p1 || !p2) return 94;
    const struct english_character_context context =
        english_spelling_context(state, 1, reloq_engb61_insert_space);
    return english_character(state, p1, p2, &context);
}
