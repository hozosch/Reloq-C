/* Shift-JIS to UCS-2 and back.
 *
 * Japanese text reaches the engine as Shift-JIS or as UCS-2, and the analyser
 * behind this works in Shift-JIS, so a caller who sent UCS-2 has it converted
 * here first. The character mappings come from the Unicode JIS X 0208
 * snapshot, with the old converter's documented compatibility choices kept
 * in reloq_japanese_encoding.c. They do not use the former IBM tables.
 *
 * The converter keeps one buffer of each kind and grows it when a longer
 * string arrives, so what it answers is a pointer into itself and is good only
 * until the next call. The byte buffer grows in kilobytes rather than to the
 * length asked for, which is the original's arithmetic and not a rounding of
 * mine.
 *
 * The original's unused private table-index helper is omitted. Invalid lead
 * bytes are skipped, and an incomplete final pair is stopped at the end of
 * the input rather than reading beyond its terminator.
 */

#include <string.h>
#include "jprom.h"
#include "reloq_japanese_encoding.h"

/* Byte ranges accepted by the existing converter interface. */
#define LEAD1_FIRST 0x81    /* 0x81 to 0x9f */
#define LEAD1_LAST  0x9f
/* 0xfd is not a supported lead byte; the old bound could read past its data. */
#define LEAD2_FIRST 0xe0    /* 0xe0 to 0xfc */
#define LEAD2_LAST  0xfc
#define KANA_FIRST  0xa0    /* 0xa0 to 0xdf, one byte each */
#define KANA_LAST   0xdf

/* What a converter answers. Nought is well, and these are the two errors it
   can report. */
#define OK          0
#define ERR_MEMORY  ROM_ERR_MEMORY
#define ERR_UNICODE ROM_ERR_UNICODE

UnicodeConverter *uc_ctor(UnicodeConverter *c, RomInstParam *param)
{
    c->mbcs = 0;
    c->mbcsRoom = 0;
    c->ucs = 0;
    c->ucsRoom = 0;
    c->param = param;
    return c;
}

void uc_dtor(UnicodeConverter *c)
{
    if (c->mbcs != 0)
        cpp_delete(c->mbcs);
    if (c->ucs != 0)
        cpp_delete(c->ucs);
}

/* The original loads no table: they are in the program. It answers one and
   looks at neither of its arguments. */
int32_t uc_initTable(UnicodeConverter *c, const char *path, int32_t lang)
{
    (void)c;
    (void)path;
    (void)lang;
    return 1;
}

uint32_t ucs2len(const uint16_t *s)
{
    uint32_t n = 0;

    while (*s++ != 0)
        n++;
    return n;
}

/* Room for `want' characters in the wide buffer, keeping what is there if it
   is already big enough. Answers nought when there is no room to be had. */
static int32_t wideRoom(UnicodeConverter *c, uint32_t want)
{
    if (c->ucs != 0 && c->ucsRoom >= want)
        return 1;
    if (c->ucs != 0)
        cpp_delete(c->ucs);
    c->ucsRoom = want;
    c->ucs = (uint16_t *)cpp_new(c->ucsRoom * 2);
    if (c->ucs == 0) {
        rp_setError(c->param, ERR_MEMORY);
        return 0;
    }
    return 1;
}

int32_t uc_MBCSToUCS2(UnicodeConverter *c, const char *in, uint16_t **out)
{
    const uint8_t *p;
    uint16_t      *q;
    size_t         n;

    if (in == 0) {
        *out = 0;
        return OK;
    }

    n = strlen(in);
    if (!wideRoom(c, (uint32_t)n + 1))
        return ERR_MEMORY;
    if (c->ucs == 0)
        return ERR_UNICODE;

    memset(c->ucs, 0, n * 2 + 2);

    p = (const uint8_t *)in;
    q = c->ucs;
    while (*p != 0) {
        if (*p < 0x80) {
            *q++ = *p++;
        } else if (*p >= LEAD1_FIRST && *p <= LEAD1_LAST) {
            if (p[1] == 0) break;
            *q++ = reloq_jp_sjis_pair_to_unicode(*p, p[1]);
            p += 2;
        } else if (*p >= LEAD2_FIRST && *p <= LEAD2_LAST) {
            if (p[1] == 0) break;
            *q++ = reloq_jp_sjis_pair_to_unicode(*p, p[1]);
            p += 2;
        } else if (*p >= KANA_FIRST && *p <= KANA_LAST) {
            *q++ = reloq_jp_sjis_kana_to_unicode(*p);
            p++;
        } else {
            /* 0x80, 0xfe and 0xff reach here, and the original does not
               advance: it walks the same byte for ever and the synthesis
               thread never comes back. That is a fault rather than a
               behaviour to reproduce -- an engine that hangs on a byte says
               nothing at all, so there are no samples of IBM's to differ
               from -- and the byte is dropped instead. */
            p++;
        }
    }

    *out = c->ucs;
    return OK;
}

/* Room for `want' bytes in the byte buffer. The original rounds up to a whole
   kilobyte, and compares the rounded figure against what it already has. */
static int32_t byteRoom(UnicodeConverter *c, uint32_t want)
{
    uint32_t room = (want + 0x3ff) >> 10 << 10;

    if (c->mbcs != 0 && c->mbcsRoom >= room)
        return 1;
    if (c->mbcs != 0)
        cpp_delete(c->mbcs);
    c->mbcsRoom = room;
    c->mbcs = (char *)cpp_new(c->mbcsRoom);
    if (c->mbcs == 0) {
        rp_setError(c->param, ERR_MEMORY);
        return 0;
    }
    return 1;
}

/* A result below 256 is one byte; all other results are a Shift-JIS pair.
 * yenFlag preserves the existing backslash mode of this interface. */
int32_t uc_UCS2ToMBCS(UnicodeConverter *c, const uint16_t *in, char **out,
                      int32_t yenFlag)
{
    char *q;

    if (in == 0) {
        *out = 0;
        return OK;
    }

    if (!byteRoom(c, ucs2len(in) * 2 + 1))
        return ERR_MEMORY;
    if (c->mbcs == 0)
        return ERR_UNICODE;

    memset(c->mbcs, 0, c->mbcsRoom);

    q = c->mbcs;
    while (*in != 0) {
        uint16_t encoded = reloq_jp_unicode_to_sjis(*in, yenFlag != 0);
        if (encoded > 0xff) *q++ = (char)(encoded >> 8);
        *q++ = (char)encoded;
        in++;
    }

    *out = c->mbcs;
    return OK;
}
