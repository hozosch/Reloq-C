/* Retained Japanese grammar and accent data. */
#ifndef ROM_TABLES_JAJP_H
#define ROM_TABLES_JAJP_H

#include <stdint.h>

extern const uint8_t *const jajp_s_aKakariTable;
extern const int32_t jajp_s_aKakariTable_n;
extern const uint8_t *const jajp_s_aPenaltyTable;
extern const int32_t jajp_s_aPenaltyTable_n;
extern const uint8_t *const jajp_s_aPhrVectorTable;
extern const int32_t jajp_s_aPhrVectorTable_n;
extern const uint8_t *const jajp_s_aAccentTable;
extern const int32_t jajp_s_aAccentTable_n;
enum { JP_CLASS_COUNT = 180, JP_FUNCTION_FIRST = 128, JP_FUNCTION_END = 166 };
extern const uint8_t *const jajp_s_aLexicalClasses;

#endif
