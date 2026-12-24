/* ReLoq Japanese reading annotations. Parse a syllable by onset, glide
 * and vowel. Return Unicode kana so the normal JIS encoder owns the wire
 * format. The annotation dialect differs from ordinary romanized Japanese. */
#ifndef RELOQ_JAPANESE_MORA_INPUT_H
#define RELOQ_JAPANESE_MORA_INPUT_H
#include "reloq_japanese_mora.h"
#include <stddef.h>

static inline int jp_match_letter(unsigned char c, unsigned char want, int fold)
{
    if (c == want) return 1;
    return fold && want >= 'A' && want <= 'z' && (c ^ want) == 32;
}

static inline int jp_spell_syllable(const unsigned char *p, size_t count,
                                    int fold, uint16_t kana[3])
{
    unsigned char first = p[0];
    if (count == 1) {
        if (jp_match_letter(first,'H',fold)) { kana[0]=u'ー'; return 1; }
        if (jp_match_letter(first,'Q',fold)) { kana[0]=u'っ'; return 1; }
        if (first == '*') { kana[0]=u'ん'; return 1; }
    }
    if (count == 2 && first == 0x81 && p[1] == 0x40) return 1; /* empty cell */

    unsigned v = JP_A;
    while (v <= JP_O && !jp_match_letter(p[count-1],"aiueo"[v],fold)) ++v;
    if (v > JP_O) return 0;
    uint16_t small = (uint16_t)(u'ぁ' + 2*v);
    uint16_t glide = v == JP_E ? u'ぇ' : (uint16_t)(u'ゃ'+v);
    if (count == 1) { kana[0] = small + 1; return 1; }

    unsigned char c = fold && first >= 'A' && first <= 'Z' ? first + 32 : first;
    if (count == 3) {
        if (c == 't' && jp_match_letter(p[1],'t',fold) && v == JP_E) {
            kana[0]=u'っ'; kana[1]=u'て'; return 1;
        }
        if (c == 't' && jp_match_letter(p[1],'s',fold) && v == JP_U) {
            kana[0]=u'つ'; return 1;
        }
        if (c == 't' && ((jp_match_letter(p[1],'S',fold) && v == JP_I) ||
                          jp_match_letter(p[1],'C',fold))) kana[0]=u'ち';
        else if (c == 'd' && jp_match_letter(p[1],'Z',fold)) kana[0]=u'じ';
        else if (jp_match_letter(p[1],'y',fold) && v != JP_E && v != JP_I) {
            switch (c) {
            case 'k': kana[0]=u'き'; break;
            case 'g': kana[0]=u'ぎ'; break;
            case 'n': kana[0]=u'に'; break;
            case 'm': kana[0]=u'み'; break;
            case 'r': kana[0]=u'り'; break;
            case 'h': kana[0]=u'ひ'; break;
            case 'b': kana[0]=u'び'; break;
            case 'p': kana[0]=u'ぴ'; break;
            case 't': case 'd': case 'f':
                if (v != JP_U) return 0;
                kana[0] = c == 'f' ? u'ふ' : c == 'd' ? u'で' : u'て';
                break;
            default: return 0;
            }
        } else return 0;
        if (v != JP_I) kana[1] = glide;
        return 1;
    }
    if (jp_match_letter(first,'C',fold)) {
        kana[0]=u'し';
        if (v != JP_I) kana[1]=glide;
        return 1;
    }
    if (jp_match_letter(first,'S',fold) && v == JP_I) { kana[0]=u'し'; return 1; }

    /* Adjacent voiced partners alternate in the K and S rows. The H
     * row has three partners. Small tsu interrupts the T row. */
    switch (c) {
    case 'k': case 'g': kana[0]=u'か'+2*v+(c=='g'); break;
    case 's': case 'z':
        if (v == JP_I) return 0;
        kana[0]=u'さ'+2*v+(c=='z'); break;
    case 't': case 'd':
        if (v == JP_I || v == JP_U) {
            kana[0]=(v == JP_I ? u'て' : u'と')+(c=='d');
            kana[1]=small;
        } else kana[0]=u'た'+2*v+(v>JP_I)+(c=='d');
        break;
    case 'n': kana[0]=u'な'+v; break;
    case 'm': kana[0]=u'ま'+v; break;
    case 'r': kana[0]=u'ら'+v; break;
    case 'h': case 'b': case 'p':
        if (c=='h' && v==JP_U) return 0;
        kana[0]=u'は'+3*v+(c=='b'?1:c=='p'?2:0); break;
    case 'f': kana[0]=u'ふ'; if (v!=JP_U) kana[1]=small; break;
    case 'y':
        if (v==JP_I) return 0;
        if (v==JP_E) { kana[0]=u'い'; kana[1]=small; }
        else kana[0]=u'や'+v;
        break;
    case 'w': if (v != JP_A) return 0; kana[0]=u'わ'; break;
    default: return 0;
    }
    return 1;
}

static inline size_t jp_read_syllable(const unsigned char *p, size_t remaining,
                                      uint16_t kana[3])
{
    for (size_t n = remaining < 3 ? remaining : 3; n; --n) {
        /* Capital vowels have a following length marker. Only those
         * syllables allow a case-insensitive onset. Leave H for next time. */
        int fold = n < remaining && p[n]=='H';
        kana[0]=kana[1]=kana[2]=0;
        if (jp_spell_syllable(p,n,fold,kana)) return n;
    }
    return 0;
}
#endif
