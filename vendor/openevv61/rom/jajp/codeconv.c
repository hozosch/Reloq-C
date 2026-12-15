/* The two codesets that are not Shift-JIS, folded into the one that is.
 *
 * A caller may hand the romanizer Japanese in EUC-JP or in one of the
 * seven-bit JIS encodings, and everything above this file assumes Shift-JIS,
 * so ConverterInterface::trans2defaultCodeset recodes the text before anyone
 * looks at it. These are the five static methods of JpnUtil that do the work.
 * They are in IBM's codeconv object rather than its jpnutil one, which is why
 * they are here rather than in rom/jajp/jpnutil.c.
 *
 * The interesting one is han2zen, which is not a codeset conversion at all:
 * it turns a half-width katakana character into the full-width one it stands
 * for, and joins a following voicing mark onto it where the pair has a
 * character of its own. Width conversion is independently implemented from
 * Unicode character identities and JIS X 0208, without the former stack table.
 *
 * Three things are IBM's and are kept. euc2shift reads the second byte of a
 * two-byte character without first asking whether there is one, so a text
 * that ends on a lead byte is read one past its end. seven2shift tests
 * whether it is in two-byte mode before clearing the flag, which is the same
 * as clearing it. And jis2sjis divides by two to find the row, which the
 * compiler wrote as a real division because the value it works on is signed.
 *
 * Held to IBM's answer by test/harness/romprims.sh.
 */

#include <stdint.h>
#include "jprom.h"
#include "reloq_japanese_encoding.h"

#define HAN_FIRST 0xa1
#define HAN_LAST  0xdf

/* One escape sequence stepped over, and whether it changed the mode.
 *
 * `at' comes in pointing at the byte after the escape and goes out pointing
 * past the sequence. A sequence that begins `$' or `(' has a third byte;
 * either of `$' and `K' turns two-byte mode on and anything else turns it
 * off. Nothing checks that the sequence is one JIS actually defines. */
int32_t ju_SkipESCSeq(const char *text, long *at, int32_t *twoByte)
{
    int32_t     was = *twoByte;
    const char *p   = text + *at;

    (*at)++;
    if (*p == '$' || *p == '(')
        (*at)++;

    *twoByte = (*p == 'K' || *p == '$');
    return was != *twoByte;
}

/* One JIS character turned into the Shift-JIS one, in place.
 *
 * The row is halved and moved to whichever of the two Shift-JIS bands it
 * belongs in, and the cell is shifted by one of three amounts depending on
 * whether the row was odd and where in the row the cell falls. */
void ju_jis2sjis(uint8_t *lead, uint8_t *trail)
{
    uint8_t row  = *lead;
    uint8_t cell = *trail;
    int32_t band = row >= 0x5f ? 0xb0 : 0x70;
    int32_t step;

    if (row % 2 != 0)
        step = cell > 0x5f ? 0x20 : 0x1f;
    else
        step = 0x7e;

    *lead  = (uint8_t)(((row + 1) >> 1) + band);
    *trail = (uint8_t)(cell + step);
}

/* A half-width katakana character widened, and a voicing mark after it taken
 * in where the two together have a character of their own.
 *
 * `lead' comes in holding the half-width byte and both go out holding the
 * Shift-JIS pair. `kind' says which encoding `at' is walking: five for
 * Shift-JIS, where the next byte stands on its own, and four for EUC, where
 * a half-width character is introduced by 0x8e and the mark is two bytes
 * rather than one. Either way `at' is left where the mark was if there was
 * none to take, so the caller reads it again as an ordinary character. */
void ju_han2zen(const char *text, long *at, uint8_t *lead, uint8_t *trail,
                int32_t kind)
{
    uint16_t pair = reloq_jp_widen_halfwidth(*lead, 0);
    if (!pair) return;
    if (kind == 5) {
        uint16_t composed = reloq_jp_widen_halfwidth(*lead, (uint8_t)text[*at]);
        if (composed != pair) {
            pair = composed;
            ++*at;
        }
    }
    /* The existing EUC interface leaves a following mark separate. */
    *lead = (uint8_t)(pair >> 8);
    *trail = (uint8_t)pair;
}

/* A whole text from EUC-JP to Shift-JIS, and how many bytes that came to.
 *
 * A two-byte character has both bytes in 0xa1 to 0xfe and is moved down into
 * JIS and across into Shift-JIS. A half-width katakana character arrives
 * behind 0x8e; `wantZen' says whether to widen it, and where it is not
 * widened the 0x8e is dropped and the byte after it is kept as it stands.
 * Anything else goes across unchanged.
 *
 * The lead byte's test does not first ask whether there is a second byte, so
 * a text ending on one is read one byte past its end. That is IBM's and is
 * kept: it cannot be corrected without changing what the function answers on
 * a text that does not end that way. */
long ju_euc2shift(const char *in, long len, char *out, int32_t wantZen)
{
    long    i = 0;
    long    o = 0;
    uint8_t c0;
    uint8_t c1;

    while (i < len) {
        c0 = (uint8_t)in[i];
        i++;

        if (c0 >= 0xa1 && c0 <= 0xfe) {
            c1 = (uint8_t)in[i];
            i++;
            if (c1 >= 0xa1 && c1 <= 0xfe) {
                c0 = (uint8_t)(c0 - 0x80);
                c1 = (uint8_t)(c1 - 0x80);
                ju_jis2sjis(&c0, &c1);
            }
            out[o++] = (char)c0;
            out[o++] = (char)c1;
        } else if (c0 == 0x8e) {
            c1 = (uint8_t)in[i];
            i++;
            if (c1 >= HAN_FIRST && c1 <= HAN_LAST) {
                c0 = c1;
                if (wantZen) {
                    ju_han2zen(in, &i, &c0, &c1, 4);
                    out[o++] = (char)c0;
                    out[o++] = (char)c1;
                } else {
                    out[o++] = (char)c0;
                }
            } else {
                out[o++] = (char)c0;
                out[o++] = (char)c1;
            }
        } else {
            out[o++] = (char)c0;
        }
    }

    out[o] = 0;
    return o;
}

/* And from seven-bit JIS, which says with escape sequences which of its two
 * modes it is in rather than by the value of the bytes.
 *
 * A newline leaves two-byte mode, which is what the standard asks for; the
 * test before the flag is cleared is IBM's and does the same as clearing it
 * outright. */
long ju_seven2shift(const char *in, long len, char *out)
{
    long    o       = 0;
    long    i       = 0;
    int32_t twoByte = 0;
    uint8_t c0;
    uint8_t c1;

    while (i < len) {
        c0 = (uint8_t)in[i];
        i++;

        if (c0 == 0x1b) {
            ju_SkipESCSeq(in, &i, &twoByte);
        } else if (c0 == 0x0a || c0 == 0x0d) {
            if (twoByte)
                twoByte = 0;
            out[o++] = (char)c0;
        } else if (twoByte) {
            c1 = (uint8_t)in[i];
            i++;
            ju_jis2sjis(&c0, &c1);
            out[o++] = (char)c0;
            out[o++] = (char)c1;
        } else {
            out[o++] = (char)c0;
        }
    }

    out[o] = 0;
    return o;
}
