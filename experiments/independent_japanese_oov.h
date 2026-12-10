/* Portable reader for the independently sourced English word fallback. */
#ifndef RELOQ_INDEPENDENT_JAPANESE_OOV_H
#define RELOQ_INDEPENDENT_JAPANESE_OOV_H
#include <stddef.h>
#include <stdint.h>

typedef struct {
    const unsigned char *bytes;
    size_t size;
    uint32_t rules, labels, phones;
    uint32_t rule_at, label_at, phone_at;
} RjpOovModel;

/* Validate a compiled model in caller-owned immutable memory. 1 = valid,
 * 0 = malformed. Metadata identifies its source but is not a file signature. */
int rjp_oov_init(RjpOovModel *model, const void *bytes, size_t size);

/* Predict one ASCII word's ARPAbet pronunciation without an English or
 * Japanese legacy table. The output is space-separated uppercase tokens.
 * Returns 1 = produced, 0 = invalid input/no phones, -1 = insufficient
 * buffer. On failure output is untouched; written is the required length
 * for -1. The caller must handle acronyms, dictionaries and text boundaries. */
int rjp_oov_predict(const RjpOovModel *model, const char *word, size_t length,
                    char *output, size_t capacity, size_t *written);
#endif
