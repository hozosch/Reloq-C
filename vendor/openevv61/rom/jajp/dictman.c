/* Accessors for retained Japanese grammar, numeric and Latin data.
 * The former Japanese lexical banks and their indexes are no longer used. */

#include "jprom.h"

/* Remaining English spelling rules. */
DictManRules dm_EngToRomanRule;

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
