/* Bind a spelling request to a case in the active pronunciation grammar.
 * Numbers below are one-based case labels in those grammars. The adapters
 * already supply the glyph names, including locale-specific alphabet order.
 * No table of statement IDs or dictionary records is needed here. */
#ifndef RELOQ61_SPELLING_H
#define RELOQ61_SPELLING_H

#include <stddef.h>
#include "reloq_eci.h"

enum reloq_spelling_family {
    SPELL_DE, SPELL_ES, SPELL_PT, SPELL_FR, SPELL_IT, SPELL_FI, SPELL_KO, SPELL_ZH
};

struct reloq_spelling {
    enum reloq_spelling_family family;
    int slot, digits, letters, accents, punctuation, symbols, inverted;
    const wchar_t *alphabet, *keyboard, *typography;
};

/* A blank reserves an unreachable grammar case. Space itself has no case.
 * The first digit is 0 for the number-first grammars, 1 for the others. */
static inline const struct reloq_spelling *reloq_spelling_for(int32_t language, int slot)
{
    static const wchar_t latin[] = L"abcdefghijklmnopqrstuvwxyz";
    static const wchar_t common[] = L"!@^#$%&*~()-_+=|[]{}:;\"'<>,.?/\\`";
    static const wchar_t paired[] = L"!@#$%^&*()-_=+\\|`~[{]};:'\",<.>/?";
    static const wchar_t extended[] = L"€…šœ“”•–—˜\u00a0™";
    static const wchar_t iberian[] = L"€…“”•– ˜™\u00a0";
    static const struct reloq_spelling german = {
        SPELL_DE, 12, 33, 43, 115, 1, 73, 82,
        L"aäbcdefghijklmnoöpqrsßtuüvwxyz", common, L"€…“•–—˜\u00a0"
    };
    static const struct reloq_spelling spanish = {
        SPELL_ES, 2, 1, 11, 120, 43, 75, 85,
        L"aábcdeéfghiíjklmnñoópqrstuúvwxyz", common, iberian
    };
    static const struct reloq_spelling portuguese = {
        SPELL_PT, 3, 1, 11, 130, 51, 84, 94,
        L"aàáâãbcçdeéêfghiíjklmnoóôõpqrstuùúüvwxyz",
        L"!@^#$%&*~()-_+=|[]{}:;\" '<>,.?/\\`", iberian
    };
    static const struct reloq_spelling french = {
        SPELL_FR, 3, 35, 45, 85, 1, 101, 111,
        L"aàâbcçdeèéêëfghiîïjklmnoòôpqrstuùûüvwxyz",
        L"!@^#$%&*~()-_+=\\|[]{}:;\"“”'<>,.?/`", L"€…šœ•–—˜™\u00a0"
    };
    static const struct reloq_spelling italian = {
        SPELL_IT, 8, 1, 11, 120, 44, 76, 85,
        L"aàbcdeéèfghiìjklmnoòópqrstuùvwxyz", common, L"€…“”•–—˜\u00a0"
    };
    static const struct reloq_spelling finnish = {
        SPELL_FI, 4, 33, 43, 72, 1, 99, 111,
        L"abcdefghijklmnopqrstuvwxyzåäö", paired, extended
    };
    static const struct reloq_spelling korean = {
        SPELL_KO, 0, 33, 118, 43, 1, 73, 85, latin, paired, extended
    };
    static const struct reloq_spelling mandarin = {
        SPELL_ZH, 1, 33, 43, 70, 1, 100, 112,
        L"abcdefghijklmnopqrstuÜvwxyz", L",!@^#$%&*~()-_+=\\|[]{}:;\"'`<>.?/", extended
    };
    const struct reloq_spelling *s;
    switch (language) {
    case RELOQ_ECI_GERMAN: s = &german; break;
    case RELOQ_ECI_SPANISH_SPAIN:
    case RELOQ_ECI_SPANISH_MEXICO:
    case RELOQ_ECI_GREEK:
    case RELOQ_ECI_ARAGONESE:
    case RELOQ_ECI_CATALAN: s = &spanish; break;
    case RELOQ_ECI_PORTUGUESE_BRAZIL: s = &portuguese; break;
    case RELOQ_ECI_FRENCH_FRANCE:
    case RELOQ_ECI_FRENCH_CANADA: s = &french; break;
    case RELOQ_ECI_ITALIAN: s = &italian; break;
    case RELOQ_ECI_FINNISH: s = &finnish; break;
    case RELOQ_ECI_KOREAN: s = &korean; break;
    case RELOQ_ECI_CHINESE_CHINA:
    case RELOQ_ECI_CHINESE_TAIWAN: s = &mandarin; break;
    default: return NULL;
    }
    return slot == s->slot ? s : NULL;
}

static inline int reloq_spelling_label(const wchar_t *labels, unsigned c, int first)
{
    for (; *labels; ++labels, ++first)
        if ((unsigned)*labels == c) return first;
    return 0;
}

/* The alphabet names are single CP1252 bytes. Fold case without relying on
 * the host locale. Mandarin distinguishes Ü from ü, and Italian has separate
 * upper- and lowercase cases for letters outside its primary alphabet. */
static inline int reloq_spelling_letter(const struct reloq_spelling *s, unsigned c)
{
    int upper = c >= 0xc0 && c <= 0xde && c != 0xd7;
    if (c >= 'A' && c <= 'Z') c += 'a' - 'A';
    if (upper && !(s->family == SPELL_ZH && c == 0xdc)) c += 0x20;
    int primary = reloq_spelling_label(s->alphabet, c, s->letters);
    if (primary) return primary;
    if (c == 0xf1 && s->family == SPELL_PT) return s->accents - 1;
    if (c != 0xdf && (c < 0xe0 || c > 0xfd || c == 0xf7)) return 0;

    /* Supplementary vowels and consonants follow Latin-1 order, then ß.
       Omit letters already named in the primary alphabet. Portuguese ñ
       precedes this range. */
    unsigned end = c == 0xdf ? 0xfe : c;
    int rank = (int)(end - 0xe0) - (end > 0xf7);
    for (const wchar_t *p = s->alphabet; *p; ++p)
        if (*p >= 0xe0 && (unsigned)*p < end) --rank;
    if (s->family == SPELL_PT && end > 0xf1) --rank;
    if (s->family == SPELL_IT) rank = 2 * rank + (!upper && c != 0xdf);
    return s->accents + rank;
}

/* Only a few typographic characters have names outside Latin-1. */
static inline unsigned reloq_spelling_unicode(unsigned c)
{
    switch (c) {
    case 0x80: return L'€';
    case 0x85: return L'…';
    case 0x93: return L'“';
    case 0x94: return L'”';
    case 0x95: return L'•';
    case 0x96: return L'–';
    case 0x97: return L'—';
    case 0x98: return L'˜';
    case 0x99: return L'™';
    case 0x8a: case 0x9a: return L'š';
    case 0x8c: case 0x9c: return L'œ';
    case 0x9d: return 0xa0; /* alternate nonbreaking space */
    default: return c;
    }
}

static inline int reloq_spelling_symbol(const struct reloq_spelling *s, unsigned c)
{
    int de = s->family == SPELL_DE, fr = s->family == SPELL_FR;
    int nordic = s->family == SPELL_FI;
    int division_first = nordic || s->family == SPELL_KO || s->family == SPELL_ZH;
    if (de && c == L'”') c = L'“';
    if (de && c == L'»') c = L'«';
    if (de && c == L'¶') c = L'§';
    if (fr && c == L'«') c = L'“';
    if (fr && c == L'»') c = L'”';
    if ((s->family == SPELL_ES || s->family == SPELL_PT) && c == L'—') c = L'–';
    if (c == L'“' || c == L'”' || c < 0x80) {
        int key = reloq_spelling_label(s->keyboard, c, s->punctuation);
        if (key || c < 0x80) return key;
    }
    if (c >= L'¡' && c <= L'¿') {
        if (!nordic && c == L'´') return 0;
        int offset = (int)c - L'¡';
        if (!nordic && c > L'´') --offset;
        if (fr && c > L'«') --offset;
        if (de && c > L'¶') --offset;
        if ((fr || de) && c > L'»') --offset;
        return s->inverted + offset;
    }
    int times = s->inverted + 31 - !nordic - 2 * (fr || de);
    if (c == L'×') return times;
    if (c == L'÷') return times + (division_first ? 1 : 2);
    if (c == L'Þ' || c == L'þ') return times + (division_first ? 2 : 1);
    if (!division_first && !fr) {
        if (c == L'š') return times + 3;
        if (c == L'œ') return times + 4;
    }
    return reloq_spelling_label(s->typography, c, s->symbols);
}

/* Zero means no grammar match. The second grave accent is a control
 * marker in this alphabet and must not match the printable grave accent. */
static inline int reloq_spelling_case(const struct reloq_spelling *s, unsigned id,
                                      const char *name)
{
    if (!id || id == 84 || !name || !*name || name[1]) return 0;
    unsigned c = reloq_spelling_unicode((unsigned char)*name);
    if (c == ' ') return 0;
    if (c >= '0' && c <= '9')
        return s->digits + ((int)c - '0' + (s->digits == 1 ? 0 : 9)) % 10;
    if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') ||
        (c >= 0xc0 && c <= 0xfd && c != L'×' && c != L'÷' && c != L'Þ'))
        return reloq_spelling_letter(s, c);
    return reloq_spelling_symbol(s, c);
}
#endif
