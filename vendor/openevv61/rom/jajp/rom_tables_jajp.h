/* What lang/jajp/rom_tables_jajp.c defines.
 *
 * Written by tools/rom/tables.py beside that file, so
 * that a table cannot be declared one way and defined
 * another. Each pointer is into its object's own block and
 * each length is that table's, in bytes.
 */

#ifndef ROM_TABLES_JAJP_H
#define ROM_TABLES_JAJP_H

#include <stdint.h>

/* What a symbol table's entries are: what the symbol
 * means and how it is written. */
typedef struct { int32_t what; const char *how; }
    jajp_symbol;

/* dictman.obj */
extern const uint8_t *const jajp_s_aKakariTable;
extern const int32_t jajp_s_aKakariTable_n;
extern const uint8_t *const jajp_s_aPenaltyTable;
extern const int32_t jajp_s_aPenaltyTable_n;
extern const uint8_t *const jajp_s_aPhrVectorTable;
extern const int32_t jajp_s_aPhrVectorTable_n;
extern const uint8_t *const jajp_s_aAccentTable;
extern const int32_t jajp_s_aAccentTable_n;
extern const uint8_t *const jajp_s_aTGTable;
extern const int32_t jajp_s_aTGTable_n;
extern const uint8_t *const jajp_s_aPhraseDataTable;
extern const int32_t jajp_s_aPhraseDataTable_n;

/* userdict.obj */
extern const uint8_t *const jajp_s_anUserDictData;
extern const int32_t jajp_s_anUserDictData_n;

/* phrasebuf.obj */
extern const uint8_t *const jajp_SokonTnknVerb;
extern const int32_t jajp_SokonTnknVerb_n;

/* PCProsCtrl.obj */
extern const uint8_t *const jajp_s_aszCname;
extern const int32_t jajp_s_aszCname_n;
extern const uint8_t *const jajp_s_aszVname;
extern const int32_t jajp_s_aszVname_n;
extern const uint8_t *const jajp_s_aszLVname;
extern const int32_t jajp_s_aszLVname_n;

/* MakeReadableJP.obj */
extern const uint8_t *const jajp_szKANA_DASH;
extern const int32_t jajp_szKANA_DASH_n;
extern const uint8_t *const jajp_szKANA_ARS;
extern const int32_t jajp_szKANA_ARS_n;
extern const uint8_t *const jajp_szKANA_CLP;
extern const int32_t jajp_szKANA_CLP_n;
extern const uint8_t *const jajp_szKANA_COP;
extern const int32_t jajp_szKANA_COP_n;
extern const uint8_t *const jajp_szKANA_MXN;
extern const int32_t jajp_szKANA_MXN_n;

/* MakeReadableJP_SPR.obj */
extern const uint8_t *const jajp_j_phones;
extern const int32_t jajp_j_phones_n;
extern const uint8_t *const jajp_j_kana;
extern const int32_t jajp_j_kana_n;

/* TextNormalizer.obj */
extern const jajp_symbol jajp_aMakeReadableAnnos[];
extern const int32_t jajp_aMakeReadableAnnos_n;

/* MakeReadableJP.obj */
extern const jajp_symbol jajp_aCURRENCY_SYMBOLS[];
extern const int32_t jajp_aCURRENCY_SYMBOLS_n;
extern const jajp_symbol jajp_aCURRENCY_PUNCTS[];
extern const int32_t jajp_aCURRENCY_PUNCTS_n;
extern const jajp_symbol jajp_aDECIMAL_POINTS[];
extern const int32_t jajp_aDECIMAL_POINTS_n;
extern const jajp_symbol jajp_aPLUS_MINUS_SYMBOLS[];
extern const int32_t jajp_aPLUS_MINUS_SYMBOLS_n;
extern const jajp_symbol jajp_aRANGE_SYMBOLS[];
extern const int32_t jajp_aRANGE_SYMBOLS_n;
extern const jajp_symbol jajp_aDATE_SEPARATORS[];
extern const int32_t jajp_aDATE_SEPARATORS_n;
extern const jajp_symbol jajp_aDAYOFWEEK_SYMBOLS[];
extern const int32_t jajp_aDAYOFWEEK_SYMBOLS_n;
extern const jajp_symbol jajp_aPARENTHESIS_SYMBOLS[];
extern const int32_t jajp_aPARENTHESIS_SYMBOLS_n;
extern const jajp_symbol jajp_aTIME_DELIMS[];
extern const int32_t jajp_aTIME_DELIMS_n;
extern const jajp_symbol jajp_aTEL_SYMBOLS[];
extern const int32_t jajp_aTEL_SYMBOLS_n;
extern const jajp_symbol jajp_aBOOL_SYMBOLS[];
extern const int32_t jajp_aBOOL_SYMBOLS_n;

/* PCProsCtrl.obj */
extern const char *const jajp_s_aszPosInfo[];
extern const int32_t jajp_s_aszPosInfo_n;
extern const char *const jajp_s_aszSpecialPosInfo[];
extern const int32_t jajp_s_aszSpecialPosInfo_n;

#endif
