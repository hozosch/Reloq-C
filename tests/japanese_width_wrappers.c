#include <stdint.h>
#include "jprom.h"
#include "reloq_japanese_encoding.h"
__attribute__((visibility("default"))) uint16_t test_analyzer(uint8_t byte, uint8_t mark) {
    char out[2];
    ju_ConvertDakuten(out, byte, mark);
    return ((uint16_t)(uint8_t)out[0] << 8) | (uint8_t)out[1];
}
__attribute__((visibility("default"))) uint32_t test_codeset(uint8_t byte,uint8_t next,int kind) {
    const char input[] = {(char)next,0,0};
    uint8_t lead = byte, trail = 0;
    long pos = 0;
    ju_han2zen(input,&pos,&lead,&trail,kind);
    return ((uint32_t)pos<<16) | ((uint16_t)lead<<8) | trail;
}
__attribute__((visibility("default"))) uint16_t test_ascii(uint8_t byte) {
    return reloq_jp_widen_ascii(byte);
}
__attribute__((visibility("default"))) uint16_t test_kana(uint8_t byte,uint8_t mark) {
    return reloq_jp_widen_halfwidth(byte, mark);
}
