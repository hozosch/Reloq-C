/* ReLoq Japanese numeral tokens used between the scanner and the reader. */
#ifndef RELOQ_JAPANESE_NUMERALS_H
#define RELOQ_JAPANESE_NUMERALS_H

#include "reloq_japanese_encoding.h"

enum jp_number_token {
    JP_TEN = 10, JP_HUNDRED, JP_THOUSAND, JP_MAN, JP_OKU, JP_CHOU,
    JP_SUU, JP_NAN, JP_IKU
};

static inline int jp_kanji_numeral(const uint8_t *p)
{
    switch (reloq_jp_sjis_pair_to_unicode(p[0], p[1])) {
    case u'〇': return 0;
    case u'一': return 1;
    case u'二': return 2;
    case u'三': return 3;
    case u'四': return 4;
    case u'五': return 5;
    case u'六': return 6;
    case u'七': return 7;
    case u'八': return 8;
    case u'九': return 9;
    case u'十': return JP_TEN;
    case u'百': return JP_HUNDRED;
    case u'千': return JP_THOUSAND;
    case u'万': return JP_MAN;
    case u'億': return JP_OKU;
    case u'兆': return JP_CHOU;
    case u'数': return JP_SUU;
    case u'何': return JP_NAN;
    case u'幾': return JP_IKU;
    default: return -1;
    }
}

#endif
