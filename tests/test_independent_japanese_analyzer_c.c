/* Exercise the experimental analyzer against real data under sanitizers. */
#include "independent_japanese_analyzer.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned char *read_file(const char *path, size_t *size)
{
    FILE *f = fopen(path, "rb"); long n; unsigned char *data;
    if (!f || fseek(f, 0, SEEK_END) || (n = ftell(f)) <= 0 || fseek(f, 0, SEEK_SET)) return NULL;
    data = malloc((size_t)n);
    if (!data || fread(data, 1, (size_t)n, f) != (size_t)n) { free(data); fclose(f); return NULL; }
    fclose(f); *size = (size_t)n; return data;
}

static uint32_t rng = 8162026u;
static uint32_t next_random(void) { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng; }

int main(int argc, char **argv)
{
    static const char *pieces[] = {"私", "は", "の", "を", "日本語", "Windows", "windows", "he", "音", "聞き", "ます", "。", " ", "💻"};
    size_t ds, ms, max_key, n, trailing; int64_t total;
    unsigned char *db, *mb;
    ReloqJapaneseLexicon dict; ReloqJapaneseMatrix matrix; RjpAnalyzer analyzer = {0};
    RjpAnalysisToken tokens[300];
    assert(argc == 3);
    db = read_file(argv[1], &ds); mb = read_file(argv[2], &ms);
    assert(db && mb && reloq_jp_lexicon_init(&dict, db, ds) && reloq_jp_matrix_init(&matrix, mb, ms));
    max_key = reloq_jp_lexicon_max_key_bytes(&dict); assert(max_key);
    for (unsigned trial = 0; trial < 4000; ++trial) {
        char text[1024] = {0}; size_t bytes = 0;
        unsigned count = 1u + next_random() % 35u;
        for (unsigned i = 0; i < count; ++i) {
            const char *word = pieces[next_random() % (sizeof pieces / sizeof pieces[0])];
            size_t len = strlen(word);
            assert(bytes + len < sizeof text); memcpy(text + bytes, word, len); bytes += len;
        }
        assert(rjp_analyze(&analyzer, &dict, &matrix, max_key, text, bytes, tokens,
                           sizeof tokens / sizeof tokens[0], &n, &total, &trailing) == RJP_ANALYZE_OK);
        size_t cursor = 0;
        for (size_t i = 0; i < n; ++i) {
            assert(tokens[i].covered_start == cursor && tokens[i].surface_start >= cursor &&
                   tokens[i].end > tokens[i].surface_start && tokens[i].end <= bytes);
            cursor = tokens[i].end;
        }
        assert(cursor + trailing == bytes);
    }
    {
        char text[8192];
        RjpAnalysisToken *large = malloc(sizeof *large * sizeof text);
        assert(large);
        memset(text, 'x', sizeof text);
        assert(rjp_analyze(&analyzer, &dict, &matrix, max_key, text, sizeof text,
                           large, sizeof text, &n, &total, &trailing) == RJP_ANALYZE_OK);
        assert(n && !trailing && large[0].covered_start == 0 && large[n - 1].end == sizeof text);
        memset(text, ' ', sizeof text); text[sizeof text - 1] = 'x';
        assert(rjp_analyze(&analyzer, &dict, &matrix, max_key, text, sizeof text,
                           large, sizeof text, &n, &total, &trailing) == RJP_ANALYZE_OK);
        assert(n == 1 && large[0].covered_start == 0 && large[0].surface_start == sizeof text - 1 &&
               large[0].end == sizeof text && !trailing);
        free(large);
    }
    {
        const char invalid[] = {(char)0xf0, (char)0x80, (char)0x80, (char)0x80};
        tokens[0].end = 123456;
        assert(rjp_analyze(&analyzer, &dict, &matrix, max_key, invalid, sizeof invalid, tokens, 1,
                           &n, &total, &trailing) == RJP_ANALYZE_INVALID_UTF8);
        assert(tokens[0].end == 123456);
        assert(rjp_analyze(&analyzer, &dict, &matrix, max_key, "日本語の音", strlen("日本語の音"),
                           tokens, 1, &n, &total, &trailing) == RJP_ANALYZE_SMALL_BUFFER);
        assert(n > 1 && tokens[0].end == 123456);
        assert(rjp_analyze(&analyzer, &dict, &matrix, max_key, "", 9000, tokens, 1,
                           &n, &total, &trailing) == RJP_ANALYZE_TOO_LARGE);
    }
    rjp_analyzer_dispose(&analyzer); free(db); free(mb);
    puts("4000 analyzer memory and coverage cases passed");
    return 0;
}
