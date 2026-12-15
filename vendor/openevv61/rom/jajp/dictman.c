/* Accessors for retained Japanese grammar, numeric and Latin data.
 * The former Japanese lexical banks and their indexes are no longer used. */

#include "jprom.h"

/* The two substitution rules, which are what EngRulesInit fills in. Each is
   eight tables and a count: where a match starts, what it becomes, what is
   left over, the three positions those correspond to, and the accent value
   and position. The counts are the original's own constants rather than the
   two count symbols beside the tables, which it does not read. */
DictManRules dm_EngToRomanRule;
DictManRules dm_RomanToKanaRule;

/* The supplement dictionary, which is one blob of the static dictionary and
   one index into it. `dm_InitSupplementDictionary' below sets them and
   `DictSearch::Do' reads them, and they are one variable apiece of IBM's:
   this file used to have a second pair under different names, nailed to
   nought, which is why the supplement was never consulted at all. */
const uint8_t *dm_paUserDict;
const uint8_t *dm_paUserDictIdx;

void dm_EngRulesInit(void)
{
    dm_EngToRomanRule.from = jajp_s_szFromStringOfEng2Roman;
    dm_EngToRomanRule.to = jajp_s_szToStringOfEng2Roman;
    dm_EngToRomanRule.remain = jajp_s_szRemainStringOfEng2Roman;
    dm_EngToRomanRule.fromPos = jajp_s_anFromPositionOfEng2Roman;
    dm_EngToRomanRule.toPos = jajp_s_anToPositionOfEng2Roman;
    dm_EngToRomanRule.remainPos = jajp_s_anRemainPositionOfEng2Roman;
    dm_EngToRomanRule.accentValue = jajp_s_anAccentValueOfEng2Roman;
    dm_EngToRomanRule.accentPos = jajp_s_anAccentPositionOfEng2Roman;
    dm_EngToRomanRule.count = 0x3ca;

    dm_RomanToKanaRule.from = jajp_s_szFromStringOfRoman2Kana;
    dm_RomanToKanaRule.to = jajp_s_szToStringOfRoman2Kana;
    dm_RomanToKanaRule.remain = jajp_s_szRemainStringOfRoman2Kana;
    dm_RomanToKanaRule.fromPos = jajp_s_anFromPositionOfRoman2Kana;
    dm_RomanToKanaRule.toPos = jajp_s_anToPositionOfRoman2Kana;
    dm_RomanToKanaRule.remainPos = jajp_s_anRemainPositionOfRoman2Kana;
    dm_RomanToKanaRule.accentValue = jajp_s_anAccentValueOfRoman2Kana;
    dm_RomanToKanaRule.accentPos = jajp_s_anAccentPositionOfRoman2Kana;
    dm_RomanToKanaRule.count = 0xd4;
}

/* The first entry of each supplement blob, which is where the whole of it
   starts. */
void dm_InitSupplementDictionary(void)
{
    dm_paUserDict = jajp_s_apszSuppD[0];
    dm_paUserDictIdx = jajp_s_apszSuppI[0];
}

/* ---- the function-word dictionaries -------------------------------- */

const uint8_t *dm_GetFuncDict(void)
{
    return jajp_s_aFuncWordDict;
}

const uint8_t *dm_GetFuncDictEx(void)
{
    return jajp_s_aFuncWordDictEx;
}

/* ---- what the path search scores with ------------------------------ */

const uint8_t *dm_GetAccentAt(uint16_t i)
{
    return jajp_s_aAccentTable + (uint32_t)i * 3;
}

uint8_t dm_GetKakariAt(uint16_t i)
{
    return jajp_s_aKakariTable[i];
}

uint8_t dm_GetPhrVectorAt(uint16_t i)
{
    return jajp_s_aPhrVectorTable[i];
}

uint8_t dm_GetPenaltyAt(uint16_t i)
{
    return jajp_s_aPenaltyTable[i];
}

uint8_t dm_GetTGAt2(uint8_t row, uint8_t col)
{
    return jajp_s_aTGTable[(uint32_t)row * 4 + col];
}

const uint8_t *dm_GetTGAt(uint8_t row)
{
    return jajp_s_aTGTable + (uint32_t)row * 4;
}

/* ---- readings, phrases and numbers --------------------------------- */

const uint8_t *dm_GetPhraseDataPtr(void)
{
    return jajp_s_aPhraseDataTable;
}

const uint8_t *dm_GetNumberDataPtr(void)
{
    return jajp_s_aNumberDataTable;
}

uint8_t dm_GetNumMDAt(uint16_t i)
{
    return jajp_s_aNumMDTable[i];
}

/* Six bytes to an entry. */
const uint8_t *dm_GetNumYomiPtrAt(uint8_t i)
{
    return jajp_s_aNumYomiTable + (uint32_t)i * 6;
}

uint8_t dm_GetNumJMDAt(uint16_t i)
{
    return jajp_s_aNumJMDTable[i];
}

const uint8_t *dm_GetNumJMDPtr(void)
{
    return jajp_s_aNumJMDTable;
}

uint8_t dm_GetNumJCCAt(uint16_t i)
{
    return jajp_s_aNumJCCTable[i];
}

/* ---- the dictionary hashes ----------------------------------------- */

const uint8_t *dm_GetEDictHashAt(uint16_t i)
{
    return jajp_s_aHash4EDict + (uint32_t)i * 2;
}
