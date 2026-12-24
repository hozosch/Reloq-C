#ifndef RELOQ_UNICODE_H
#define RELOQ_UNICODE_H
#include <stddef.h>
#include <stdint.h>
uint32_t reloq_unicode_compose(uint32_t base,uint32_t combining_mark);
/* Short English Greek alphabet name, or 0 when the scalar is not in the
 * shared Greek-letter inventory. Output is unchanged on failure. */
int reloq_unicode_greek_name_english(uint32_t codepoint, char *output, size_t capacity);
/* Whether a scalar can participate in a Unicode/CLDR emoji presentation. */
int reloq_unicode_is_emoji(uint32_t codepoint);
/* A scalar rendered as emoji without requiring an emoji variation selector. */
int reloq_unicode_is_default_emoji(uint32_t codepoint);
/* Localized plain-text character name, for repeated-symbol output. */
int reloq_unicode_symbol_name(uint32_t codepoint,int language,char *output,size_t capacity);
/* Complete-utterance admission. Modes are one byte per input byte (0 text,
 * 1 character). Map has length+1 source boundary entries. Output reserves
 * two trailing bytes for the ECI implicit terminal mark and NUL. Language
 * policy: 0 German, 1 US English, 2 native western-language character rules. */
int reloq_unicode_admit(const unsigned char *text,size_t length,
    const unsigned char *modes,int english,int tags,unsigned char **output,
    size_t *written,size_t **map);
int reloq_unicode_admit_language(const unsigned char *text,size_t length,
    const unsigned char *modes,int language,int tags,unsigned char **output,
    size_t *written,size_t **map);
/* Preserve dictionary-owned v/V in normal text. Bits 0 and 1 protect v/V;
 * character-mode names remain independent of lexical overrides. */
int reloq_unicode_admit_language_masked(const unsigned char *text,size_t length,
    const unsigned char *modes,int language,int tags,unsigned protected_v,
    unsigned char **output,size_t *written,size_t **map);
/* Shared by PCM, public phoneme output and inline language runs. The
 * grammar callback applies only to ordinary symbols in running text. */
struct reloq_repeat_options {
    int symbols, emoji, in_context;
    int (*named)(int language,const unsigned char *text,size_t bytes,
        size_t begin,size_t end,uint32_t cp);
    int number_reading, digit_threshold, skip_emoji;
    int punctuation;
    const uint32_t *custom_punctuation; /* zero-terminated */
};
int reloq_unicode_admit_repeats(const unsigned char *text,size_t length,
    const unsigned char *modes,int language,int tags,unsigned protected_v,
    struct reloq_repeat_options repeats,unsigned char **output,size_t *written,size_t **map);
#endif
