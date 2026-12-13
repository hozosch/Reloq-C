/* Source-only, general Latin-to-Kana model, currently research only. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_KANA_H
#define RELOQ_INDEPENDENT_JAPANESE_KANA_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    const unsigned char *bytes;
    size_t size;
    uint32_t rules, labels, rule_at, label_at, string_at;
} RjpKanaModel;

/* Validate a compiled model in caller-owned immutable memory. Source hashes
 * are metadata, not signatures. Returns 1 = valid, 0 = malformed. */
int rjp_kana_init(RjpKanaModel *model, const void *bytes, size_t size);

/* Like rjp_kana_init, for the separately pinned VOICEVOX data experiment.
 * This explicitly checks the expected source metadata instead of accepting
 * an arbitrary model or treating a source hash as a signature. */
int rjp_kana_init_voicevox(RjpKanaModel *model, const void *bytes, size_t size);

/* Research-only model combining the pinned VOICEVOX and JMdict sources. */
int rjp_kana_init_curated(RjpKanaModel *model, const void *bytes, size_t size);

/* Convert one ASCII-letter word to UTF-8 katakana; case is folded. Returns
 * 1 = nonempty output, 0 = invalid input/no output, -1 = insufficient buffer.
 * On failure output is untouched; for -1 written is the required byte length.
 * Word and output must not overlap. This experimental model does not decide
 * acronyms, user dictionary priority, pitch accent or sentence boundaries.
 * A caller must also reject/repair malformed Kana sequences before use. */
int rjp_kana_predict(const RjpKanaModel *model, const char *word, size_t length,
                     char *output, size_t capacity, size_t *written);
#endif
