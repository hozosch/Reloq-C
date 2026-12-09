#ifndef RELOQ_JAPANESE_ENGLISH_H
#define RELOQ_JAPANESE_ENGLISH_H
#include <stddef.h>

/* English spelling membership only. The current US analyzer owns the reading. */
int reloq_japanese_us_word(const unsigned char *word,size_t length);

/* Convert one validated US SPR word into Japanese UTF-8 kana. Returns 1 on
 * success, 0 when a phone cannot be mapped, or -1 for insufficient memory. */
int reloq_japanese_us_kana(const unsigned char *word,size_t length,
    const unsigned char *spr,size_t spr_length,unsigned char *output,
    size_t capacity,size_t *written);
#endif
