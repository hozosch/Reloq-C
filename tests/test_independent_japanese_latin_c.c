/* Native workspace and buffer checks for the research candidate interface. */
#include "independent_japanese_latin.h"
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
static uint32_t rng = 81121210u;
static uint32_t next_random(void) { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng; }

int main(int argc, char **argv)
{
    RjpLatinIndex index; RjpLatinMatch match; RjpLatinCandidate candidate;
    size_t size, written; unsigned char *data; char output[2048];
    assert(argc == 2);
    data = read_file(argv[1], &size); assert(data && rjp_latin_init(&index, data, size));
    assert(rjp_latin_find(&index, "wIndOWs", 7, &match));
    assert(match.casing == RJP_LATIN_MIXED && match.records.count);
    for (uint32_t i = 0; i < match.records.count; ++i) {
        assert(rjp_latin_candidate(&index, match, i, &candidate));
        assert(candidate.origin && candidate.kind && candidate.pronunciation && candidate.raw_source_record);
    }
    assert(!rjp_latin_candidate(&index, match, match.records.count, &candidate));
    assert(rjp_latin_romaji_candidate("he", 2, output, sizeof output, &written) == 1);
    assert(written && !strcmp(output,"ヘ"));
    strcpy(output,"untouched");
    assert(rjp_latin_romaji_candidate("he", 2, output, 1, &written) == -1);
    assert(!strcmp(output,"untouched") && written > 1);
    assert(!rjp_latin_find(&index,"windows!",8,&match));
    assert(!rjp_latin_find_token(&index,"test",4,NULL,&match));
    {
        const char *arpa="W IH1 N D OW0 Z";
        assert(rjp_latin_arpabet_candidate(arpa,strlen(arpa),output,sizeof output,&written) == 1);
        assert(!strcmp(output,"`[.0u.1iN.0dO.0zu]"));
        strcpy(output,"untouched");
        assert(rjp_latin_arpabet_candidate(arpa,strlen(arpa),output,1,&written) == -1);
        assert(!strcmp(output,"untouched") && written > 1);
    }
    for (unsigned trial = 0; trial < 10000; ++trial) {
        char word[65]; size_t length = 1u + next_random() % 64u;
        for (size_t i = 0; i < length; ++i) {
            char letter = (char)('a' + next_random() % 26u);
            word[i] = next_random() & 1u ? letter : (char)(letter - 'a' + 'A');
        }
        assert(rjp_latin_find(&index,word,length,&match));
        for (uint32_t j = 0; j < match.records.count; ++j)
            assert(rjp_latin_candidate(&index,match,j,&candidate));
        int result = rjp_latin_romaji_candidate(word,length,output,sizeof output,&written);
        assert(result == 0 || (result == 1 && written < sizeof output && strlen(output) == written));
    }
    {
        static const char *phones[] = {"HH", "IH0", "IY1", "W", "N", "D", "OW0", "Z", "SH", "AA1", "K", "R", "BAD9"};
        for (unsigned trial=0; trial<10000; ++trial) {
            char phrase[256]; size_t used=0; unsigned count=1u+next_random()%16u;
            for (unsigned i=0; i<count; ++i) {
                const char *phone=phones[next_random()%(sizeof phones/sizeof phones[0])];
                size_t n=strlen(phone); assert(used+n+1<sizeof phrase);
                if (i) phrase[used++]=' ';
                memcpy(phrase+used,phone,n); used+=n;
            }
            strcpy(output,"untouched");
            int result=rjp_latin_arpabet_candidate(phrase,used,output,sizeof output,&written);
            assert((result==0 && !strcmp(output,"untouched") && !written) ||
                   (result==1 && written<sizeof output && strlen(output)==written));
        }
    }
    free(data); puts("10000 Latin lookup and 10000 ARPAbet buffer cases passed"); return 0;
}
