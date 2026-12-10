#ifndef RELOQ_JAPANESE_ROMAJI_H
#define RELOQ_JAPANESE_ROMAJI_H
#include <stddef.h>

/* Look up an independently sourced Latin-word reading. Returns 1 on success,
 * 0 for an unknown/invalid word, and -1 for a short buffer. */
int reloq_japanese_latin_lookup(const unsigned char *word, size_t length,
                                unsigned char *output, size_t capacity,
                                size_t *written);

/* Lookup in the separate, unambiguous English loanword reading set. */
int reloq_japanese_loanword_lookup(const unsigned char *word, size_t length,
                                   unsigned char *output, size_t capacity,
                                   size_t *written);

/* A conservative independently sourced name/stem family, as an internal
 * Japanese phonetic annotation. Unknown words remain on the existing path. */
int reloq_japanese_canonical_family_lookup(const unsigned char *word, size_t length,
                                            unsigned char *output, size_t capacity,
                                            size_t *written);

/* Conservative plain consonant-vowel transliteration for a small lower-case
 * ASCII subset. Callers must protect dictionaries, boundaries and contexts. */
int reloq_japanese_simple_latin_cv(const unsigned char *word, size_t length,
                                    unsigned char *output, size_t capacity,
                                    size_t *written);

/* Conservative lowercase CV/nasal candidate. Callers must protect context,
 * user dictionaries, independently known subwords and unsupported cases. */
int reloq_japanese_simple_latin_nasal(const unsigned char *word, size_t length,
                                      unsigned char *output, size_t capacity,
                                      size_t *written);

/* True when an ASCII word is entirely representable as ordinary Japanese
 * romanized syllables, without the loose foreign-consonant fallback. This is
 * only a spelling heuristic; it is not Japanese-language identification. */
int reloq_japanese_is_romaji(const unsigned char *word, size_t length);

/* Japanese names for ASCII capital-letter acronyms. */
int reloq_japanese_spell_latin(const unsigned char *word, size_t length,
                                unsigned char *output, size_t capacity,
                                size_t *written);

/* Convert one ASCII-letter word to UTF-8 katakana with a romaji fallback.
 * Returns 1 on success, 0 for an invalid word, and -1 for a short buffer.
 * The output buffer receives a terminating NUL. */
int reloq_japanese_romaji(const unsigned char *word, size_t length,
                          unsigned char *output, size_t capacity,
                          size_t *written);
#endif
