/* Experimental source-backed candidate retrieval. No speech integration. */
#include "independent_japanese_latin.h"
#include "reloq_japanese_romaji.h"
#include <string.h>

#define MAX_WORD 64u
static const unsigned char latin_manifest[32] = {
    0xf8,0x46,0xb0,0x90,0x4a,0xe3,0xbb,0x01,0xe7,0xd4,0x51,0xcd,0x24,0x3c,0x79,0x39,
    0x29,0x73,0x9c,0xb7,0x0d,0xb4,0xd0,0xba,0x05,0x5f,0x53,0x5f,0x2c,0x75,0x52,0x52
};

int rjp_latin_init(RjpLatinIndex *index, const void *data, size_t size)
{
    const unsigned char *bytes = data;
    if (!index) return 0;
    memset(index, 0, sizeof *index);
    if (!bytes || size < 68 || memcmp(bytes + 36, latin_manifest, sizeof latin_manifest)) return 0;
    return reloq_jp_lexicon_init(&index->words, bytes, size);
}

static int normalized(const char *word, size_t length, char key[MAX_WORD + 1], int *casing)
{
    int all_lower = 1, all_upper = 1, title = 1;
    if (!word || !length || length > MAX_WORD) return 0;
    for (size_t i = 0; i < length; ++i) {
        unsigned char c = (unsigned char)word[i];
        int upper = c >= 'A' && c <= 'Z';
        int lower = c >= 'a' && c <= 'z';
        if (!upper && !lower) return 0;
        if (upper) all_lower = 0;
        if (lower) all_upper = 0;
        if ((!i && !upper) || (i && !lower)) title = 0;
        key[i] = (char)(upper ? c + ('a' - 'A') : c);
    }
    key[length] = 0;
    *casing = all_lower ? RJP_LATIN_LOWER : all_upper ? RJP_LATIN_UPPER :
              title ? RJP_LATIN_TITLE : RJP_LATIN_MIXED;
    return 1;
}

int rjp_latin_find(const RjpLatinIndex *index, const char *word, size_t length,
                   RjpLatinMatch *match)
{
    char key[MAX_WORD + 1];
    int casing;
    if (!index || !index->words.bytes || !match || !normalized(word, length, key, &casing)) return 0;
    memset(match, 0, sizeof *match); match->casing = casing;
    (void)reloq_jp_lexicon_find(&index->words, key, length, &match->records);
    match->romaji_possible = reloq_japanese_is_romaji((const unsigned char *)word, length);
    return 1;
}

int rjp_latin_find_token(const RjpLatinIndex *index, const char *text, size_t bytes,
                         const RjpAnalysisToken *token, RjpLatinMatch *match)
{
    if (!text || !token || token->surface_start >= token->end || token->end > bytes) return 0;
    return rjp_latin_find(index, text + token->surface_start,
                          token->end - token->surface_start, match);
}

int rjp_latin_candidate(const RjpLatinIndex *index, RjpLatinMatch match,
                        uint32_t position, RjpLatinCandidate *candidate)
{
    ReloqJapaneseLexiconRow row;
    if (!index || !candidate || !reloq_jp_lexicon_row(&index->words, match.records, position, &row)) return 0;
    *candidate = (RjpLatinCandidate){row.field[0], row.field[1], row.field[2], row.field[3],
        row.field[4], row.field[5], row.field[6], row.field[7], row.field[8], row.field[9],
        row.field[10], row.field[11], row.field[12], row.field[13]};
    return 1;
}

int rjp_latin_romaji_candidate(const char *word, size_t length,
                               char *output, size_t capacity, size_t *written)
{
    char key[MAX_WORD + 1];
    unsigned char temp[2048];
    size_t used = 0;
    int casing, status;
    if (!written) return 0;
    *written = 0;
    if (!output || !normalized(word, length, key, &casing)) return 0;
    if (!reloq_japanese_is_romaji((const unsigned char *)word, length)) return 0;
    status = reloq_japanese_romaji((const unsigned char *)word, length, temp, sizeof temp, &used);
    if (status != 1) return 0;
    *written = used;
    if (capacity <= used) return -1;
    memcpy(output, temp, used + 1);
    return 1;
}
