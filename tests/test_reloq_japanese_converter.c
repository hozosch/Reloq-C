/* Exercise real converter ownership, mixed text, aliases and malformed input. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "jprom.h"
#include "reloq_japanese_extensions.inc"

static int fail_alloc;
void *cpp_new(uint32_t size) { return fail_alloc ? NULL : malloc(size); }
void cpp_delete(void *p) { free(p); }
void rp_setError(RomInstParam *p, int32_t error) {
    p->lastError = error;
    p->errors |= (uint32_t)error;
}
#define CHECK(x) do { if (!(x)) { \
    fprintf(stderr, "Japanese converter check failed at %s:%d\n", __FILE__, __LINE__); \
    return 1; \
} } while (0)

int main(void)
{
    RomInstParam parameters = {0};
    UnicodeConverter c;
    char *bytes = NULL;
    uint16_t *wide = NULL;
    CHECK(uc_ctor(&c, &parameters) == &c);
    CHECK(uc_initTable(&c, NULL, 0) == 1);
    CHECK(uc_UCS2ToMBCS(&c, NULL, &bytes, 0) == 0 && bytes == NULL);
    CHECK(uc_MBCSToUCS2(&c, NULL, &wide) == 0 && wide == NULL);

    static const uint16_t text[] = {
        'A', 0x65e5, 0x672c, 0x8a9e, 0x00a5, 0x203e, 0x005c,
        0xff0d, 0x2212, 0xff61, 0xff9f, 0x2603, 0x0081, 0
    };
    static const uint8_t expected[] = {
        'A', 0x93,0xfa, 0x96,0x7b, 0x8c,0xea, 0x5c,0x7e,0x5c,
        0x81,0x7c,0x81,0x7c,0xa1,0xdf,0x20,0x81,0
    };
    static const uint8_t expected_flag[] = {
        'A', 0x93,0xfa, 0x96,0x7b, 0x8c,0xea, 0x5c,0x7e,0x81,0x5f,
        0x81,0x7c,0x81,0x7c,0xa1,0xdf,0x20,0x81,0
    };
    CHECK(uc_UCS2ToMBCS(&c, text, &bytes, 0) == 0);
    CHECK(memcmp(bytes, expected, sizeof expected) == 0);
    CHECK(uc_UCS2ToMBCS(&c, text, &bytes, 1) == 0);
    CHECK(memcmp(bytes, expected_flag, sizeof expected_flag) == 0);

    static const char sjis[] = {
        (char)0x93,(char)0xfa, (char)0x96,(char)0x7b, (char)0x8c,(char)0xea,
        (char)0x81,(char)0x7c, (char)0x81,(char)0x5f, (char)0xa1,(char)0xdf, 0
    };
    static const uint16_t expected_wide[] = {
        0x65e5,0x672c,0x8a9e,0xff0d,0x005c,0xff61,0xff9f,0
    };
    CHECK(uc_MBCSToUCS2(&c, sjis, &wide) == 0);
    CHECK(memcmp(wide, expected_wide, sizeof expected_wide) == 0);

    static const uint16_t name[] = {0x9ad9,0x5c71,0xfa11,0xffe0,0xffe1,0};
    static const uint8_t name_bytes[] = {0xfb,0xfc,0x8e,0x52,0xfa,0xb1,0x81,0x91,0x81,0x92,0};
    CHECK(uc_UCS2ToMBCS(&c, name, &bytes, 0) == 0);
    CHECK(memcmp(bytes, name_bytes, sizeof name_bytes) == 0);
    for (size_t i = 0; i < sizeof jp_extra_kanji / sizeof *jp_extra_kanji; ++i) {
        uint32_t item = jp_extra_kanji[i];
        uint16_t input[] = {(uint16_t)(item >> 16), 0};
        CHECK(uc_UCS2ToMBCS(&c, input, &bytes, 1) == 0);
        CHECK((uint8_t)bytes[0] == ((item >> 8) & 255) && (uint8_t)bytes[1] == (item & 255));
        CHECK(bytes[2] == 0 && uc_MBCSToUCS2(&c, bytes, &wide) == 0);
        CHECK(wide[0] == input[0] && wide[1] == 0);
    }

    /* A final lead byte has no trail and must not read beyond the NUL. */
    static const char incomplete[] = {'A', (char)0x81, 0};
    CHECK(uc_MBCSToUCS2(&c, incomplete, &wide) == 0);
    CHECK(wide[0] == 'A' && wide[1] == 0);
    static const char skipped[] = {(char)0x80,(char)0xfd,(char)0xfe,(char)0xff,'B',0};
    CHECK(uc_MBCSToUCS2(&c, skipped, &wide) == 0);
    CHECK(wide[0] == 'B' && wide[1] == 0);
    uc_dtor(&c);

    /* A fresh converter reports an allocation failure to its owner. */
    memset(&parameters, 0, sizeof parameters);
    uc_ctor(&c, &parameters);
    fail_alloc = 1;
    CHECK(uc_UCS2ToMBCS(&c, text, &bytes, 0) == ROM_ERR_MEMORY);
    CHECK(parameters.lastError == ROM_ERR_MEMORY);
    fail_alloc = 0;
    uc_dtor(&c);
    puts("Japanese converter: mixed text, settings, buffers and malformed input passed");
    return 0;
}
