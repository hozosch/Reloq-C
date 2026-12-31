/* English phrase prominence. Match the grammar's current span, without
 * consuming a neighbour or looking through a pronunciation override. */
#ifndef RELOQ61_ENGLISH_PHRASE_H
#define RELOQ61_ENGLISH_PHRASE_H
#include "reloq61_english_stress.h"

enum english_phrase {
    EN_PREP_STRONG=248, EN_PREP_WEAK, EN_PREP_FOREIGN, EN_PREP_CONJ,
    EN_SUBORDINATE, EN_WH_ADVERB, EN_REFLEXIVE, EN_QUANTITY=256,
    EN_RECORD_MODIFIER=291, EN_FINAL_STRONG=294, EN_FINAL_WEAK,
    EN_FINAL_FULL, EN_FINAL_PREP, EN_AFTER_DO=306, EN_BEFORE_DO,
    EN_SHORT=313, EN_SHORT_FINAL, EN_BEFORE_FUNCTION, EN_AFTER_TO,
    EN_BEFORE_OF, EN_BEFORE_PREPOSITION
};

static inline int english_phrase_request(int language, int slot)
{
    if (language != RELOQ_ECI_ENGLISH && language != RELOQ_ECI_ENGLISH_BRITAIN)
        return 0;
    if ((slot >= EN_PREP_STRONG && slot <= EN_REFLEXIVE) ||
        slot == EN_QUANTITY || slot == EN_RECORD_MODIFIER ||
        (slot >= EN_FINAL_STRONG && slot <= EN_FINAL_PREP) ||
        slot == EN_AFTER_DO || slot == EN_BEFORE_DO ||
        (slot >= EN_SHORT && slot <= EN_BEFORE_PREPOSITION)) return slot;
    return 0;
}

static inline int phrase_member(const wchar_t *w, const wchar_t *choices)
{
    return english_stem(w, L"", choices);
}

/* Parse one contraction at its apostrophe. The negative modal stems in
 * shan't and won't differ from the uncontracted verbs. */
static inline int english_contraction(int role, const wchar_t *w)
{
    const wchar_t *quote = wcschr(w, L'\'');
    wchar_t base[8];
    if (!quote || quote == w || quote - w >= 8) return 0;
    wmemcpy(base, w, quote - w);
    base[quote - w] = 0;
    if (role == EN_BEFORE_DO)
        return !wcscmp(quote, L"'t") &&
               phrase_member(base, L"can couldn mayn mustn shan shouldn won wouldn");
    if (!wcscmp(quote, L"'s")) return phrase_member(base, L"who what when where why how");
    if (!wcscmp(quote, L"'d")) return phrase_member(base, L"who where why how");
    if (!wcscmp(quote, L"'ll")) return phrase_member(base, L"who what where how");
    if (!wcscmp(quote, L"'re")) return phrase_member(base, L"what where how");
    return !wcscmp(quote, L"'ve") && !wcscmp(base, L"what");
}

/* Separate the grammatical form from the contexts which can shorten it.
 * The dialects share the same morphology. A doubled consonant or silent
 * e is restored only for roots which actually take that spelling. */
enum short_form { VERB_BASE, VERB_S, VERB_ED, VERB_ING, VERB_IRREGULAR };

static inline enum short_form short_form_of(wchar_t *stem, size_t n)
{
    if (n > 3 && !wcscmp(stem + n - 3, L"ing")) {
        stem[n-3] = 0;
        if (phrase_member(stem, L"beginn lett runn sitt stopp")) stem[n-4] = 0;
        else if (phrase_member(stem, L"becom com giv liv mak solv tak")) {
            stem[n-3] = L'e';
            stem[n-2] = 0;
        } else if (phrase_member(stem, L"begin let run sit stop become come give live make solve take"))
            *stem = 0;
        return VERB_ING;
    }
    if (!wcscmp(stem, L"need")) return VERB_BASE;
    if (n > 2 && !wcscmp(stem + n - 2, L"ed")) {
        stem[n-2] = 0;
        if (!wcscmp(stem, L"stopp")) stem[n-3] = 0;
        else if (phrase_member(stem, L"lik liv solv")) {
            stem[n-2] = L'e';
            stem[n-1] = 0;
        } else if (!wcscmp(stem, L"tri")) stem[2] = L'y';
        else if (phrase_member(stem, L"stop like live solve try")) *stem = 0;
        return VERB_ED;
    }
    if (n > 1 && stem[n-1] == L's') {
        stem[n-1] = 0;
        if (phrase_member(stem, L"goe fixe")) stem[n-2] = 0;
        else if (!wcscmp(stem, L"trie")) { stem[2] = L'y'; stem[3] = 0; }
        else if (phrase_member(stem, L"go fix")) *stem = 0;
        return VERB_S;
    }
    if (phrase_member(stem, L"began fell fallen fought grew grown held met ran said spoke spoken "
                            "bought gave given came made went gone became felt found heard lain lay "
                            "sat saw seen taken told took thought")) return VERB_IRREGULAR;
    return VERB_BASE;
}

static inline int english_short_verb(int role, const wchar_t *word)
{
    size_t n = wcslen(word);
    wchar_t w[12];
    if (n < 2 || n >= sizeof w / sizeof *w) return 0;
    if (role == EN_AFTER_TO)
        return phrase_member(word, L"act appear begin buy call fall grow happen hold meet remain "
                                   "solve stop talk tend turn");
    wmemcpy(w, word, n + 1);
    enum short_form form = short_form_of(w, n);
    if (!*w) return 0;
    if (form == VERB_IRREGULAR) {
        switch (role) {
        case EN_SHORT: return 1;
        case EN_SHORT_FINAL:
            return phrase_member(w, L"began fell fallen fought grew grown held met ran said spoke spoken");
        case EN_BEFORE_FUNCTION: return phrase_member(w, L"bought fought");
        case EN_BEFORE_OF: return phrase_member(w, L"fell gave given");
        case EN_BEFORE_PREPOSITION: return phrase_member(w, L"came made went gone");
        default: return 0;
        }
    }
    if (role == EN_BEFORE_PREPOSITION)
        return phrase_member(w, L"look want") ||
               (form != VERB_ED && phrase_member(w, L"come go make"));
    if (role == EN_BEFORE_FUNCTION)
        return phrase_member(w, L"call solve talk") ||
               (form != VERB_ED && (!wcscmp(w, L"buy") ||
                (form != VERB_BASE && !wcscmp(w, L"fight"))));
    if (role == EN_BEFORE_OF) {
        if (form == VERB_ED) return 0;
        if (phrase_member(w, L"call fix give turn")) return 1;
        if (form != VERB_ING && phrase_member(w, L"act make sound start")) return 1;
        if (form != VERB_S && phrase_member(w, L"feel help")) return 1;
        if (form != VERB_BASE && !wcscmp(w, L"fight")) return 1;
        if (form == VERB_ING) return phrase_member(w, L"begin find offer");
        if (form == VERB_S) return phrase_member(w, L"look remain run");
        return phrase_member(w, L"fall last need want");
    }
    /* Every short form accepted at phrase end is also available
     * within a phrase. Neither context permits an invented past tense. */
    if (form != VERB_ING) {
        if (phrase_member(w, L"happen remain solve stop talk tend try turn")) return 1;
        if (form != VERB_ED && phrase_member(w, L"begin fall hold meet say speak")) return 1;
        if (form == VERB_S && phrase_member(w, L"fight last run")) return 1;
        if (form == VERB_ED && phrase_member(w, L"last offer")) return 1;
        if (form == VERB_BASE && !wcscmp(w, L"grow")) return 1;
    }
    if (role != EN_SHORT) return 0;
    if (phrase_member(w, L"act appear call fix live need seem sound start stay want")) return 1;
    if (form != VERB_ED && phrase_member(w, L"become buy come feel find give go hear let make see "
                                             "sit take tell think")) return 1;
    if (form != VERB_ING && (!wcscmp(w, L"like") || (form != VERB_ED && !wcscmp(w, L"put"))))
        return 1;
    if (form != VERB_BASE && !wcscmp(w, L"look")) return 1;
    if (form == VERB_S) return !wcscmp(w, L"grow");
    return form == VERB_ING &&
           phrase_member(w, L"begin fall fight grow happen hold last meet offer remain run say solve "
                            "speak stop talk tend try turn");
}

static inline int english_phrase_matches(int role, const wchar_t *w)
{
    switch (role) {
    case EN_PREP_STRONG:
        return english_stem(w, L"a", L"board bove cross gainst long longside mid midst part round") ||
               english_stem(w, L"be", L"fore hind neath side sides tween yond") ||
               phrase_member(w, L"down off out over up through throughout underneath without "
                                "contra despite except fro near notwithstanding via");
    case EN_PREP_WEAK:
        return phrase_member(w, L"after among amongst below during qua toward towards unto upon versus");
    case EN_PREP_FOREIGN: return phrase_member(w, L"au des von");
    case EN_PREP_CONJ: return phrase_member(w, L"for like before after till 'til until");
    case EN_SUBORDINATE: return phrase_member(w, L"though although inasmuch unless whereas whether");
    case EN_WH_ADVERB:
        return phrase_member(w, L"whence whither") ||
               english_stem(w, L"wh", L"atever enever erever ichever yever") || !wcscmp(w, L"however");
    case EN_REFLEXIVE:
        return phrase_member(w, L"myself yourself himself herself itself oneself thyself "
                                "ourselves yourselves themselves");
    case EN_QUANTITY:
        return phrase_member(w, L"all both each every few fewer several much many less more most");
    case EN_RECORD_MODIFIER:
        return phrase_member(w, L"broken rain high highs low lows level levels temperature temperatures");
    case EN_FINAL_STRONG:
        return phrase_member(w, L"who whom whose what which when where why how because below since within") ||
               english_contraction(role, w);
    case EN_FINAL_WEAK: return phrase_member(w, L"can shall will after yet");
    case EN_FINAL_FULL: return phrase_member(w, L"can shall will am is and an' or than");
    case EN_FINAL_PREP: return phrase_member(w, L"among upon toward towards");
    case EN_AFTER_DO: return phrase_member(w, L"anything anythin' everything each enough more other");
    case EN_BEFORE_DO:
        return phrase_member(w, L"can could may must shall should will would always usually often "
                                "mostly never really simply go not things to") || english_contraction(role, w);
    default: return role >= EN_SHORT && role <= EN_BEFORE_PREPOSITION && english_short_verb(role, w);
    }
}
#endif
