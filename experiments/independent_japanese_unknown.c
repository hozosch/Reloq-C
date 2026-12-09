#include "independent_japanese_unknown.h"
#include "independent_japanese_unknown_data.inc"

#define COUNT(a) (sizeof(a) / sizeof((a)[0]))

int rjp_character_info(uint32_t codepoint, RjpCharacterInfo *info)
{
    uint32_t primary = 0, mask = 1;
    if (!info || codepoint > 0x10ffff ||
        (codepoint >= 0xd800 && codepoint <= 0xdfff)) return 0;
    /* Later source ranges replace earlier ranges, including overlaps. */
    for (size_t i = COUNT(rjp_ranges); i > 0; --i) {
        const RjpCharacterRange *range = &rjp_ranges[i - 1];
        if (codepoint >= range->first && codepoint <= range->last) {
            primary = range->primary;
            mask = range->mask;
            break;
        }
    }
    if (primary >= COUNT(rjp_classes)) return 0;
    info->primary = primary; info->mask = mask;
    info->invoke = rjp_classes[primary].invoke;
    info->group = rjp_classes[primary].group;
    info->length = rjp_classes[primary].length;
    return 1;
}

const RjpCharacterClass *rjp_character_class(uint32_t category)
{
    return category < COUNT(rjp_classes) ? &rjp_classes[category] : NULL;
}

size_t rjp_unknown_count(uint32_t category)
{
    size_t count = 0;
    for (size_t i = 0; i < COUNT(rjp_unknowns); ++i)
        count += rjp_unknowns[i].category == category;
    return count;
}

const RjpUnknownRow *rjp_unknown_row(uint32_t category, size_t position)
{
    for (size_t i = 0; i < COUNT(rjp_unknowns); ++i) {
        if (rjp_unknowns[i].category == category) {
            if (!position) return &rjp_unknowns[i];
            --position;
        }
    }
    return NULL;
}
