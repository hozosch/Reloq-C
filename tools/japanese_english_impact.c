/* Only for measure_japanese_english.py. The temporary source tree makes
 * the component arrays writable and keeps all normal lookup paths intact. */
#include <stdio.h>
#include <stdlib.h>
#include "dictsearch.c"

struct reading {
    int status;
    int16_t length, accent;
    uint8_t mora[256];
};

struct sample {
    char word[20];
    struct reading reference;
};

static struct reading convert(const char *word)
{
    struct reading r = {0};
    r.accent = -1;
    r.status = ds_EngRulesConvert(NULL, (const uint8_t *)word, r.mora, &r.length, &r.accent);
    if (!r.status && (r.length < 0 || (size_t)r.length > sizeof r.mora)) exit(2);
    return r;
}

static void measure(const struct sample *samples, size_t count, const char *group,
                    struct jp_component *items, size_t size)
{
    for (size_t j = 0; j < size; ++j) {
        char *key = items[j].word;
        if (strlen(key) < 2) exit(3);
        /* Keep the sorted initial and the width. The second byte participates
         * in suffix, direct and inflected spelling matches. */
        char saved = key[1];
        key[1] = '~';
        size_t changed = 0, stress = 0;
        for (size_t i = 0; i < count; ++i) {
            const struct reading *a = &samples[i].reference;
            struct reading b = convert(samples[i].word);
            if (a->status != b.status) ++changed;
            else if (b.status) continue;
            else if (b.length != a->length || memcmp(a->mora, b.mora, b.length)) ++changed;
            else if (a->accent != b.accent) {
                ++changed;
                ++stress;
            }
        }
        key[1] = saved;
        printf("%zu %zu %s %s\n", changed, stress, group, key);
    }
}

#define MEASURE(group) measure(samples, count, #group, jp_##group##s, \
    sizeof jp_##group##s / sizeof *jp_##group##s)

int main(int argc, char **argv)
{
    if (argc != 2) return 1;
    size_t count = strtoul(argv[1], NULL, 10);
    if (!count) return 1;
    struct sample *samples = calloc(count, sizeof *samples);
    if (!samples) return 1;
    for (size_t i = 0; i < count; ++i) {
        if (scanf("%17s", samples[i].word) != 1) return 1;
        strcat(samples[i].word, "##");
        samples[i].reference = convert(samples[i].word);
    }
    MEASURE(modifier);
    MEASURE(head);
    MEASURE(root);
    MEASURE(ending);
    MEASURE(final);
    free(samples);
    return ferror(stdin) || ferror(stdout);
}
