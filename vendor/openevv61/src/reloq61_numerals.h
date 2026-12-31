/* Numeral words on the text track. Each grammar calls at a different
 * stage of inflection. Keep stems distinct from complete words and
 * never change the case or length of the caller's span. */
#ifndef RELOQ61_NUMERALS_H
#define RELOQ61_NUMERALS_H

#include <wchar.h>
#include "reloq_eci.h"

enum numeral_class {
    NUM_NONE,
    NUM_EN_ORDINAL, NUM_EN_CARDINAL,
    NUM_DE_SMALL, NUM_DE_TENS, NUM_DE_EXCLUDE, NUM_DE_ORDINAL,
    NUM_ES_ORDINAL, NUM_ES_FIXED, NUM_ES_INFLECTED,
    NUM_FR_SCALE, NUM_FR_CARDINAL, NUM_FR_UNIT,
    NUM_IT_CARDINAL, NUM_IT_ORDINAL,
    NUM_PT_CARDINAL, NUM_PT_ORDINAL,
    NUM_FI_NOM, NUM_FI_PART, NUM_FI_ILL, NUM_FI_STEM
};

static inline enum numeral_class numeral_request(int language, int slot)
{
    switch (language) {
    case RELOQ_ECI_ENGLISH:
    case RELOQ_ECI_ENGLISH_BRITAIN:
        return slot == 207 ? NUM_EN_ORDINAL : slot == 293 ? NUM_EN_CARDINAL : NUM_NONE;
    case RELOQ_ECI_GERMAN:
        if (slot >= 48 && slot <= 51) return (enum numeral_class)(NUM_DE_SMALL + slot - 48);
        break;
    case RELOQ_ECI_SPANISH_SPAIN:
    case RELOQ_ECI_SPANISH_MEXICO:
    case RELOQ_ECI_CATALAN:
    case RELOQ_ECI_ARAGONESE:
    case RELOQ_ECI_GREEK:
        return slot == 69 ? NUM_ES_ORDINAL : slot == 72 ? NUM_ES_FIXED :
               slot == 73 ? NUM_ES_INFLECTED : NUM_NONE;
    case RELOQ_ECI_FRENCH_FRANCE:
    case RELOQ_ECI_FRENCH_CANADA:
        if (slot >= 158 && slot <= 160) return (enum numeral_class)(NUM_FR_SCALE + slot - 158);
        break;
    case RELOQ_ECI_ITALIAN:
        return slot == 133 ? NUM_IT_CARDINAL : slot == 134 ? NUM_IT_ORDINAL : NUM_NONE;
    case RELOQ_ECI_PORTUGUESE_BRAZIL:
        return slot == 26 ? NUM_PT_CARDINAL : slot == 27 ? NUM_PT_ORDINAL : NUM_NONE;
    case RELOQ_ECI_FINNISH:
        if (slot >= 21 && slot <= 24) return (enum numeral_class)(NUM_FI_NOM + slot - 21);
        break;
    }
    return NUM_NONE;
}

static inline int numeral_index(const wchar_t *word, const wchar_t *const *forms, size_t count)
{
    for (size_t i = 0; i < count; ++i)
        if (*forms[i] == *word && !wcscmp(forms[i], word)) return (int)i;
    return -1;
}

#define NUM_INDEX(w, forms) numeral_index((w), (forms), sizeof(forms) / sizeof((forms)[0]))
#define NUM_HAS(w, forms) (NUM_INDEX((w), forms) >= 0)

/* Test a root with a particular ending without allocating a new word. */
static inline int numeral_suffix(const wchar_t *word, const wchar_t *stem, const wchar_t *ending)
{
    size_t n = wcslen(stem);
    return !wcsncmp(word, stem, n) && !wcscmp(word + n, ending);
}

static inline int english_numeral(const wchar_t *w, int ordinal)
{
    static const wchar_t *const small[] = {
        L"zero", L"one", L"two", L"three", L"four", L"five", L"six", L"seven",
        L"eight", L"nine", L"ten", L"eleven", L"twelve"
    };
    static const wchar_t *const first[] = {
        L"first", L"second", L"third", L"fourth", L"fifth", L"sixth", L"seventh",
        L"eighth", L"ninth", L"tenth", L"eleventh", L"twelfth"
    };
    static const wchar_t *const teens[] = {
        L"thir", L"four", L"fif", L"six", L"seven", L"eigh", L"nine"
    };
    static const wchar_t *const tens[] = {
        L"twen", L"thir", L"for", L"fif", L"six", L"seven", L"eigh", L"nine"
    };
    static const wchar_t *const scales[] = {
        L"hundred", L"thousand", L"million", L"billion", L"trillion"
    };
    /* The grammar can present an extra e after a teen ordinal and the
     * uncontracted form of eighth. Keep those internal spellings local. */
    if (ordinal) {
        if (NUM_HAS(w, first) || !wcscmp(w, L"eightth")) return 1;
    } else if (NUM_HAS(w, small) || !wcscmp(w, L"point") || !wcscmp(w, L"o")) return 1;
    for (size_t i = 0; i < sizeof teens / sizeof *teens; ++i)
        if (numeral_suffix(w, teens[i], ordinal ? L"teenth" : L"teen") ||
            (ordinal && numeral_suffix(w, teens[i], L"teenthe"))) return 1;
    for (size_t i = 0; i < sizeof tens / sizeof *tens; ++i)
        if (numeral_suffix(w, tens[i], ordinal ? L"tieth" : L"ty")) return 1;
    for (size_t i = 0; i < sizeof scales / sizeof *scales; ++i)
        if (numeral_suffix(w, scales[i], ordinal ? L"th" : L"")) return 1;
    return 0;
}

static inline int german_numeral(enum numeral_class kind, const wchar_t *w)
{
    static const wchar_t *const small[] = {
        L"eins", L"zwei", L"drei", L"vier", L"fünf", L"sechs", L"sieben",
        L"acht", L"neun", L"zehn", L"elf", L"zwölf"
    };
    static const wchar_t *const tens[] = {
        L"null", L"zehn", L"zwanzig", L"dreißig", L"vierzig", L"fünfzig",
        L"sechzig", L"siebzig", L"achtzig", L"neunzig", L"hundert", L"tausend"
    };
    if (kind == NUM_DE_TENS) return NUM_HAS(w, tens);
    if (kind == NUM_DE_EXCLUDE)
        return !wcscmp(w, L"entzwei") || (wcschr(L"dkms", *w) && !wcscmp(w + 1, L"eins"));
    int i = NUM_INDEX(w, small);
    if (kind == NUM_DE_SMALL) return i >= 0;
    /* Before -te. Achte does not take a second t. */
    if (i >= 0) return i != 0 && i != 2 && i != 6 && i != 7;
    return !wcscmp(w, L"ers") || !wcscmp(w, L"drit") || !wcscmp(w, L"sieb");
}

static inline int spanish_numeral(enum numeral_class kind, const wchar_t *w)
{
    static const wchar_t *const fixed[] = {
        L"dos", L"tres", L"cuatro", L"cinco", L"seis", L"siete", L"ocho", L"nueve",
        L"diez", L"once", L"doce", L"trece", L"catorce", L"quince", L"dieciséis",
        L"diecisiete", L"dieciocho", L"diecinueve", L"veinte", L"treinta", L"cuarenta",
        L"cincuenta", L"sesenta", L"setenta", L"ochenta", L"noventa", L"cien", L"ciento", L"mil"
    };
    static const wchar_t *const twenties[] = {
        L"dós", L"trés", L"cuatro", L"cinco", L"séis", L"siete", L"ocho", L"nueve"
    };
    static const wchar_t *const hundreds[] = {
        L"doscient", L"trescient", L"cuatrocient", L"quinient", L"seiscient",
        L"setecient", L"ochocient", L"novecient"
    };
    static const wchar_t *const ordinal[] = {
        L"primer", L"segund", L"tercer", L"cuart", L"quint", L"sext", L"séptim",
        L"octav", L"décim", L"undécim", L"duodécim", L"vigésim", L"centésim", L"milésim"
    };
    static const wchar_t *const fractions[] = {
        L"terci", L"onceav", L"doceav", L"treceav", L"catorceav", L"quinceav",
        L"dieciseisav", L"diecisietav", L"dieciochav", L"diecinueveav", L"veintav", L"centav"
    };
    if (kind == NUM_ES_FIXED)
        return NUM_HAS(w, fixed) || (!wcsncmp(w, L"veinti", 6) && NUM_HAS(w + 6, twenties));
    if (kind == NUM_ES_INFLECTED)
        return !wcscmp(w, L"ún") || !wcscmp(w, L"veintiún") || NUM_HAS(w, hundreds);
    if (NUM_HAS(w, ordinal) || NUM_HAS(w, fractions) || !wcscmp(w, L"decimoctav")) return 1;
    if (!wcsncmp(w, L"decimo", 6)) {
        int i = NUM_INDEX(w + 6, ordinal);
        return (i >= 2 && i <= 6) || !wcscmp(w + 6, L"noven");
    }
    return 0;
}

static inline int french_numeral(enum numeral_class kind, const wchar_t *w)
{
    static const wchar_t *const digits[] = {
        L"deux", L"trois", L"quatre", L"cinq", L"six", L"sept", L"huit", L"neuf"
    };
    static const wchar_t *const scales[] = {
        L"cent", L"million", L"milliard", L"billion", L"trillion"
    };
    static const wchar_t *const other[] = {
        L"zéro", L"un", L"une", L"hun", L"hune", L"dix", L"onze", L"douze", L"treize",
        L"quatorze", L"quinze", L"seize", L"vingt", L"vingts", L"trente", L"quarante",
        L"cinquante", L"soixante", L"cent", L"mille"
    };
    if (kind == NUM_FR_SCALE) {
        if (!wcscmp(w, L"mille")) return 1;
        for (size_t i = 0; i < sizeof scales / sizeof *scales; ++i)
            if (!wcscmp(w, scales[i]) || numeral_suffix(w, scales[i], L"s")) return 1;
        return 0;
    }
    if (NUM_HAS(w, digits)) return 1;
    if (kind == NUM_FR_UNIT) return !wcscmp(w, L"quatr") || !wcscmp(w, L"neuv");
    return NUM_HAS(w, other);
}

/* The Italian expansion grammar has one branch for a full form and
 * the following one for the stem used in compounds (venti, vent-).
 * The word classifier and the expansion use the same analysis. */
static inline int italian_numeral_case(const wchar_t *w)
{
    static const wchar_t *const small[] = {
        L"un", L"uno", L"due", L"tre", L"tré", L"quattro", L"cinque", L"sei", L"sette",
        L"otto", L"nove", L"dieci", L"undici", L"dodici", L"tredici", L"quattordici",
        L"quindici", L"sedici", L"diciassette", L"diciotto", L"diciannove"
    };
    static const wchar_t *const stems[] = {
        L"vent", L"trent", L"quarant", L"cinquant", L"sessant", L"settant", L"ottant",
        L"novant", L"cent", L"mill", L"mil", L"milion", L"miliard"
    };
    static const wchar_t vowels[] = L"iaaaaaaaoeaeo";
    int small_case = NUM_INDEX(w, small);
    if (small_case >= 0) return 1 + small_case;
    for (size_t i = 0; i < sizeof stems / sizeof *stems; ++i) {
        if (*w != *stems[i]) continue;
        size_t n = wcslen(stems[i]);
        if (wcsncmp(w, stems[i], n)) continue;
        if (!w[n]) return 23 + 2 * (int)i;
        if (w[n] == vowels[i] && !w[n + 1]) return 22 + 2 * (int)i;
    }
    return 0;
}

static inline int italian_numeral(enum numeral_class kind, const wchar_t *w)
{
    static const wchar_t *const ordinal[] = {
        L"prim", L"second", L"terz", L"quart", L"quint", L"sest", L"settim",
        L"ottav", L"non", L"decim"
    };
    static const wchar_t *const variants[] = {
        L"hun", L"huna", L"huno", L"milioni", L"miliardi"
    };
    if (kind == NUM_IT_ORDINAL) return NUM_HAS(w, ordinal);
    int id = italian_numeral_case(w);
    /* Un, mila and the shortened large scales are expansion-only forms. */
    return ((id >= 2 && id <= 40) || id == 44 || id == 46) || NUM_HAS(w, variants);
}

static inline int portuguese_numeral(enum numeral_class kind, const wchar_t *w)
{
    static const wchar_t *const ordinal[] = {
        L"primeir", L"segund", L"terceir", L"quart", L"quint", L"sext", L"sétim",
        L"oitav", L"non", L"décim", L"dezen"
    };
    static const wchar_t *const cardinal[] = {
        L"hum", L"huma", L"2", L"dois", L"duas", L"três", L"quatro", L"cinco",
        L"seis", L"sete", L"oito", L"nove", L"dez", L"onze", L"doze", L"treze",
        L"catorze", L"quatorze", L"quinze", L"dezesseis", L"dezasseis", L"dezessete",
        L"dezassete", L"dezoito", L"desoito", L"dezenove", L"dezanove", L"vinte",
        L"trinta", L"quarenta", L"cinquenta", L"cinqüenta", L"sessenta", L"setenta",
        L"oitenta", L"noventa", L"cem", L"cento", L"mil", L"milhar"
    };
    static const wchar_t *const hundreds[] = {
        L"duzent", L"trezent", L"quatrocent", L"quinhent", L"seiscent", L"setecent",
        L"oitocent", L"novecent"
    };
    static const wchar_t *const large[] = {L"milh", L"bilh", L"trilh"};
    if (kind == NUM_PT_ORDINAL) return NUM_HAS(w, ordinal);
    if (NUM_HAS(w, cardinal)) return 1;
    for (size_t i = 0; i < sizeof hundreds / sizeof *hundreds; ++i) {
        size_t n = wcslen(hundreds[i]);
        if (!wcsncmp(w, hundreds[i], n) &&
            (!w[n] || !wcscmp(w+n, L"as") || !wcscmp(w+n, L"os"))) return 1;
    }
    for (size_t i = 0; i < sizeof large / sizeof *large; ++i)
        if (numeral_suffix(w, large[i], L"ão") || numeral_suffix(w, large[i], L"ões")) return 1;
    return 0;
}

static inline int finnish_numeral(enum numeral_class kind, const wchar_t *w)
{
    static const wchar_t *const nominative[] = {
        L"yksi", L"kaksi", L"kolme", L"neljä", L"viisi", L"kuusi", L"seitsemän",
        L"kahdeksan", L"yhdeksän", L"kymmenen", L"sata", L"tuhat"
    };
    /* Partitive and illative use different stems for several numerals.
     * The plural forms are used in names for groups of ten and above. */
    static const wchar_t *const stems[] = {
        L"yhte", L"kahte", L"kolme", L"neljä", L"viite", L"kuute", L"seitsemä",
        L"kahdeksa", L"yhdeksä", L"kymmene", L"sata", L"tuhante"
    };
    static const wchar_t *const weak[] = {
        L"yhde", L"kahde", L"viide", L"kuude", L"kymmeni", L"sada", L"sadoi",
        L"sadoj", L"satoi", L"tuhanne", L"tuhansi"
    };
    static const wchar_t *const partitive[] = {
        L"yhtä", L"kahta", L"kolmea", L"neljää", L"viittä", L"kuutta", L"seitsemää",
        L"kahdeksaa", L"yhdeksää", L"kymmentä", L"sataa", L"tuhatta",
        L"kymmeniä", L"sadoja", L"tuhansia"
    };
    /* Accept both the standard spelling and the previous front-vowel variant. */
    if (kind == NUM_FI_NOM) return NUM_HAS(w, nominative) || !wcscmp(w, L"kahdeksän");
    if (kind == NUM_FI_STEM) return NUM_HAS(w, stems) || NUM_HAS(w, weak);
    if (kind == NUM_FI_PART) return NUM_HAS(w, partitive);
    if (!wcscmp(w, L"satoihin") || !wcscmp(w, L"tuhansiin")) return 1;
    /* In the singular illative, repeat the final vowel and add n. */
    size_t n = wcslen(w);
    if (n < 3 || w[n-1] != L'n' || w[n-2] != w[n-3]) return 0;
    for (size_t i = 0; i < sizeof stems / sizeof *stems; ++i)
        if (!wcsncmp(w, stems[i], n-2) && !stems[i][n-2]) return 1;
    return 0;
}

static inline int numeral_word(enum numeral_class kind, const wchar_t *word)
{
    if (!word || !*word || kind == NUM_NONE) return 0;
    switch (kind) {
    case NUM_EN_CARDINAL: case NUM_EN_ORDINAL:
        return english_numeral(word, kind == NUM_EN_ORDINAL);
    case NUM_DE_SMALL: case NUM_DE_TENS: case NUM_DE_EXCLUDE: case NUM_DE_ORDINAL:
        return german_numeral(kind, word);
    case NUM_ES_FIXED: case NUM_ES_INFLECTED: case NUM_ES_ORDINAL:
        return spanish_numeral(kind, word);
    case NUM_FR_UNIT: case NUM_FR_CARDINAL: case NUM_FR_SCALE:
        return french_numeral(kind, word);
    case NUM_IT_CARDINAL: case NUM_IT_ORDINAL:
        return italian_numeral(kind, word);
    case NUM_PT_CARDINAL: case NUM_PT_ORDINAL:
        return portuguese_numeral(kind, word);
    case NUM_FI_NOM: case NUM_FI_PART: case NUM_FI_ILL: case NUM_FI_STEM:
        return finnish_numeral(kind, word);
    default: return 0;
    }
}

/* Return the grammar case. Zero means no match. These requests leave
 * the start and end of the phrase untouched, just like spelling. */
static inline int numeral_action(int language, int slot, const wchar_t *word)
{
    if (!word || !*word) return 0;
    if (language == RELOQ_ECI_ITALIAN && slot == 5) return italian_numeral_case(word);
    if (language != RELOQ_ECI_FINNISH || word[1]) return 0;
    if (slot == 6 && *word >= L'0' && *word <= L'9')
        return *word == L'0' ? 10 : (int)(*word - L'0');
    if (slot == 7) {
        switch (*word) {
        case L'%': return 1;
        case L'€': return 2;
        case L'¥': return 3;
        case L'§': return 4;
        case L'°': return 5;
        case L'¶': return 6;
        case L'¼': case L'½': case L'¾': return 7;
        }
    }
    return 0;
}

#undef NUM_HAS
#undef NUM_INDEX
#endif
