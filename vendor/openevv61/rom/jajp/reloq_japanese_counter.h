/* Lexical features of a Japanese counter. The key passed through the
 * phrase buffer is the one-based index returned by ds_JoSuusiSearch. */
#ifndef RELOQ_JAPANESE_COUNTER_H
#define RELOQ_JAPANESE_COUNTER_H
#include <stdint.h>

enum jp_counter_form {
    JP_FORM_PLAIN, JP_FORM_K, JP_FORM_K_NO_ONE, JP_FORM_K_LOAN,
    JP_FORM_S, JP_FORM_T_LOAN, JP_FORM_P_LOAN,
    JP_FORM_YO, JP_FORM_TIME, JP_FORM_MONTH
};
enum jp_counter_onset {
    JP_ONSET_KEEP, JP_ONSET_P, JP_ONSET_PB, JP_ONSET_WA,
    JP_ONSET_VOICED, JP_ONSET_FLOOR, JP_ONSET_DAY
};
enum jp_counter_pitch {
    JP_PITCH_REGULAR, JP_PITCH_FLAT_SCALE, JP_PITCH_LEG, JP_PITCH_FLAT_FIVE,
    JP_PITCH_TIMES, JP_PITCH_STROKE, JP_PITCH_YEAR, JP_PITCH_YEN,
    JP_PITCH_CHAPTER, JP_PITCH_CALENDAR, JP_PITCH_GO, JP_PITCH_PERSON,
    JP_PITCH_SUN, JP_PITCH_DEGREE
};

struct jp_counter_rules {
    int8_t accent; /* -1 flat, 0 boundary, positive one-based mora of the counter */
    uint8_t form, onset, pitch;
};

const struct jp_counter_rules *jp_counter_rules_at(int key);
#endif
