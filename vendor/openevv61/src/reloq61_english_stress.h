/* English lexical stress. A request asks whether a spelling can take
 * a pattern. The dialect grammar chooses the reading in context. */
#ifndef RELOQ61_ENGLISH_STRESS_H
#define RELOQ61_ENGLISH_STRESS_H

#include <wchar.h>
#include "reloq_eci.h"

/* Stress digits in the grammar are 1 primary, 2 secondary, 0 weak. */
enum english_stress {
    EN_STRESS_NONE, EN_STRONG_FULL, EN_STRONG_WEAK, EN_WEAK_STRONG,
    EN_FULL_STRONG, EN_STRONG_WEAK_WEAK
};

static inline enum english_stress english_stress_request(int language, int slot)
{
    int first;
    if (language == RELOQ_ECI_ENGLISH) first = 454;
    else if (language == RELOQ_ECI_ENGLISH_BRITAIN) first = 455;
    else return EN_STRESS_NONE;
    if (slot < first || slot > first + 4) return EN_STRESS_NONE;
    return (enum english_stress)(EN_STRONG_FULL + slot - first);
}

/* Match a prefix plus one whole stem. Morphology has already removed
 * inflectional endings. A partial stem must not license a longer word. */
static inline int english_stem(const wchar_t *word, const wchar_t *prefix,
                               const wchar_t *stems)
{
    size_t n = wcslen(prefix);
    if (wcsncmp(word, prefix, n)) return 0;
    word += n;
    n = wcslen(word);
    if (!n) return 0;
    while (*stems) {
        size_t length = wcscspn(stems, L" ");
        if (length == n && !wmemcmp(word, stems, n)) return 1;
        stems += length;
        if (*stems) ++stems;
    }
    return 0;
}

static inline int english_stress_matches(int language, enum english_stress k,
                                         const wchar_t *word)
{
    /* A recount of votes and the act of recounting an event both
     * need to be possible. Keep the two requests independent. */
    switch (k) {
    case EN_STRONG_FULL:
        return english_stem(word, L"con", L"duct flict test trast cert") ||
               english_stem(word, L"com", L"pound bat") ||
               english_stem(word, L"im", L"port plant print pact") ||
               english_stem(word, L"in", L"tern sult cline cense") ||
               english_stem(word, L"re", L"fund lapse count cess") ||
               english_stem(word, L"dis", L"patch count") ||
               english_stem(word, L"pro", L"ject gress") ||
               (language == RELOQ_ECI_ENGLISH_BRITAIN && !wcscmp(word, L"process")) ||
               english_stem(word, L"ex", L"cise cerpt") ||
               english_stem(word, L"", L"survey permit escort defect annex affix addict");
    case EN_STRONG_WEAK:
        /* Doubling can leave the l of 'rebelled' on the root. */
        return english_stem(word, L"re", L"cord lay fill bel bell") ||
               english_stem(word, L"", L"object entrance desert");
    case EN_WEAK_STRONG:
        return english_stem(word, L"re", L"call cap count fresh ject peat search set take tard") ||
               english_stem(word, L"con", L"fine script sole sort struct verse vert vict") ||
               english_stem(word, L"com", L"bine mune pact press") ||
               english_stem(word, L"dis", L"card charge mount") ||
               english_stem(word, L"ex", L"port tract ploit") ||
               english_stem(word, L"in", L"crease sert trigue") ||
               english_stem(word, L"pro", L"ceed duce test") ||
               english_stem(word, L"", L"ferment pervert");
    case EN_FULL_STRONG:
        return english_stem(word, L"trans", L"form port");
    case EN_STRONG_WEAK_WEAK:
        /* This pattern is also requested for non-verbs. */
        return english_stem(word, L"", L"document implement ornament") ||
               english_stem(word, L"", L"graduate estimate affricate canberra");
    default:
        return 0;
    }
}
#endif
