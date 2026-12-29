#ifndef RELOQ61_CATALOG_H
#define RELOQ61_CATALOG_H
#include <stdint.h>

/* The ECI provider iterates the same dialects it can actually bind. */
struct reloq61_locale {
    int32_t id;
    const char *section;
};
extern const struct reloq61_locale reloq61_locales[];
#endif
