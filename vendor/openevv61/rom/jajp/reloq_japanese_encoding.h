/* Japanese character conversion based on the Unicode JIS X 0208 mapping. */
#ifndef RELOQ_JAPANESE_ENCODING_H
#define RELOQ_JAPANESE_ENCODING_H
#include <stdint.h>

/* A one-byte result fits in the low byte; a two-byte result has the lead in
 * the high byte. Unmapped Unicode characters follow the previous converter's
 * space substitution. backslash_as_fullwidth keeps its existing API mode. */
uint16_t reloq_jp_unicode_to_sjis(uint16_t codepoint, int backslash_as_fullwidth);
uint16_t reloq_jp_sjis_pair_to_unicode(uint8_t lead, uint8_t trail);
uint16_t reloq_jp_sjis_kana_to_unicode(uint8_t byte);
/* Width normalisation for the Japanese input and user-dictionary paths.
 * Return the two-byte Shift-JIS code, or zero for an out-of-range byte.
 * A voicing mark is applied only when it has a supported composed kana. */
uint16_t reloq_jp_widen_ascii(uint8_t byte);
uint16_t reloq_jp_widen_halfwidth(uint8_t byte, uint8_t mark);
#endif
