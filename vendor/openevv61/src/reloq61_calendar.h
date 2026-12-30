/* Gregorian calendar words used by the text grammars. The same month
 * can be requested before or after normalizing the initial letter.
 * Slot numbers belong to the calling grammar, never to the spelling. */
#ifndef RELOQ61_CALENDAR_H
#define RELOQ61_CALENDAR_H

#include <wchar.h>
#include "reloq_eci.h"

enum calendar_class {
    CAL_NONE, CAL_EN_DAY, CAL_EN_MONTH, CAL_EN_TITLE,
    CAL_ES_MONTH, CAL_FR_DAY, CAL_FR_MONTH, CAL_FR_RELATIVE,
    CAL_DE_TITLE, CAL_DE_MONTH, CAL_DE_DAY, CAL_IT_DAY, CAL_IT_MONTH,
    CAL_IT_TITLE, CAL_PT_MONTH, CAL_FI_PARTITIVE
};

static inline enum calendar_class calendar_request(int language, int slot)
{
    switch (language) {
    case RELOQ_ECI_ENGLISH:
    case RELOQ_ECI_ENGLISH_BRITAIN:
        if (language == RELOQ_ECI_ENGLISH_BRITAIN) --slot;
        return slot == 394 ? CAL_EN_DAY : slot == 395 ? CAL_EN_MONTH :
               slot == 396 ? CAL_EN_TITLE : CAL_NONE;
    case RELOQ_ECI_SPANISH_SPAIN:
    case RELOQ_ECI_SPANISH_MEXICO:
    case RELOQ_ECI_GREEK:
    case RELOQ_ECI_ARAGONESE:
    case RELOQ_ECI_CATALAN:
        return slot == 46 ? CAL_ES_MONTH : CAL_NONE;
    case RELOQ_ECI_FRENCH_FRANCE:
    case RELOQ_ECI_FRENCH_CANADA:
        return slot == 58 ? CAL_FR_DAY : slot == 59 ? CAL_FR_MONTH :
               slot == 165 ? CAL_FR_RELATIVE : CAL_NONE;
    case RELOQ_ECI_GERMAN:
        return slot == 33 ? CAL_DE_TITLE : slot == 114 ? CAL_DE_MONTH :
               slot == 115 ? CAL_DE_DAY : CAL_NONE;
    case RELOQ_ECI_ITALIAN:
        return slot == 16 ? CAL_IT_DAY : slot == 17 ? CAL_IT_MONTH :
               slot == 20 ? CAL_IT_TITLE : CAL_NONE;
    case RELOQ_ECI_PORTUGUESE_BRAZIL:
        return slot == 53 ? CAL_PT_MONTH : CAL_NONE;
    case RELOQ_ECI_FINNISH:
        return slot == 97 ? CAL_FI_PARTITIVE : CAL_NONE;
    default: return CAL_NONE;
    }
}

static inline int calendar_word(enum calendar_class kind, const wchar_t *word)
{
    static const wchar_t *const days[][8] = {
        {L"monday", L"tuesday", L"wednesday", L"thursday", L"friday", L"saturday", L"sunday"},
        {L"lundi", L"mardi", L"mercredi", L"jeudi", L"vendredi", L"samedi", L"dimanche"},
        {L"montag", L"dienstag", L"mittwoch", L"donnerstag", L"freitag", L"samstag", L"sonntag", L"sonnabend"},
        {L"lunedì", L"martedì", L"mercoledì", L"giovedì", L"venerdì", L"sabato", L"domenica"}
    };
    static const wchar_t *const months[][12] = {
        {L"january", L"february", L"march", L"april", L"may", L"june", L"july",
         L"august", L"september", L"october", L"november", L"december"},
        {L"enero", L"febrero", L"marzo", L"abril", L"mayo", L"junio", L"julio",
         L"agosto", L"septiembre", L"octubre", L"noviembre", L"diciembre"},
        {L"janvier", L"février", L"mars", L"avril", L"mai", L"juin", L"juillet",
         L"août", L"septembre", L"octobre", L"novembre", L"décembre"},
        {L"januar", L"februar", L"märz", L"april", L"mai", L"juni", L"juli",
         L"august", L"september", L"oktober", L"november", L"dezember"},
        {L"gennaio", L"febbraio", L"marzo", L"aprile", L"maggio", L"giugno", L"luglio",
         L"agosto", L"settembre", L"ottobre", L"novembre", L"dicembre"},
        {L"janeiro", L"fevereiro", L"março", L"abril", L"maio", L"junho", L"julho",
         L"agosto", L"setembro", L"outubro", L"novembro", L"dezembro"},
        {L"tammi", L"helmi", L"maalis", L"huhti", L"touko", L"kesä", L"heinä",
         L"elo", L"syys", L"loka", L"marras", L"joulu"}
    };
    if (kind == CAL_NONE || !word || !*word) return 0;
    if (kind == CAL_FR_RELATIVE && (!wcscmp(word, L"hier") || !wcscmp(word, L"demain"))) return 1;
    if (kind == CAL_EN_DAY || kind == CAL_FR_DAY || kind == CAL_FR_RELATIVE ||
        kind == CAL_DE_DAY || kind == CAL_IT_DAY) {
        int row = kind == CAL_EN_DAY ? 0 : kind == CAL_DE_DAY ? 2 : kind == CAL_IT_DAY ? 3 : 1;
        for (int i = 0; i < 8 && days[row][i]; ++i)
            if (!wcscmp(word, days[row][i])) return 1;
        return 0;
    }
    int title = *word >= L'A' && *word <= L'Z';
    int want_title = kind == CAL_EN_TITLE || kind == CAL_DE_TITLE || kind == CAL_IT_TITLE;
    if (kind != CAL_PT_MONTH && kind != CAL_ES_MONTH && title != want_title) return 0;
    wchar_t first = title ? *word + (L'a' - L'A') : *word;
    int row;
    switch (kind) {
    case CAL_EN_TITLE: case CAL_EN_MONTH: row = 0; break;
    case CAL_ES_MONTH: row = 1; break;
    case CAL_FR_MONTH:
        /* Some normalized French spans have an accented first e. */
        if (!wcscmp(word, L"séptembre")) return 1;
        row = 2; break;
    case CAL_DE_TITLE: case CAL_DE_MONTH:
        if ((first == L'j' && !wcscmp(word+1, L"änner")) ||
            (first == L'f' && !wcscmp(word+1, L"eber"))) return 1;
        row = 3; break;
    case CAL_IT_TITLE: case CAL_IT_MONTH: row = 4; break;
    case CAL_PT_MONTH: row = 5; break;
    case CAL_FI_PARTITIVE:
        if (!wcscmp(word, L"toukukuuta")) return 1;
        row = 6; break;
    default: return 0;
    }
    for (int i = 0; i < 12; ++i) {
        const wchar_t *month = months[row][i];
        if (first != *month) continue;
        if (kind == CAL_FI_PARTITIVE) {
            size_t n = wcslen(month);
            if (!wcsncmp(word, month, n) && !wcscmp(word+n, L"kuuta")) return 1;
            continue;
        }
        if (!wcscmp(word+1, month+1)) return 1;
        /* Short forms are limited to the raw-token rules. March is
         * ambiguous with other words in Spanish and Portuguese. */
        if (kind != CAL_EN_TITLE && kind != CAL_DE_TITLE && kind != CAL_PT_MONTH &&
            !(kind == CAL_ES_MONTH && !title)) continue;
        if (i == 2 && kind == CAL_DE_TITLE) {
            if (!wcscmp(word, L"Mrz")) return 1;
            continue;
        }
        if (i == 2 && kind == CAL_PT_MONTH) continue;
        size_t length = ((i == 8 && kind != CAL_PT_MONTH) ||
                         (i == 2 && kind == CAL_ES_MONTH)) ? 4 : 3;
        if (wcslen(word) == length && !wcsncmp(word+1, month+1, length-1)) return 1;
    }
    return 0;
}
#endif
