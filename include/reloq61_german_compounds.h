#ifndef RELOQ61_GERMAN_COMPOUNDS_H
#define RELOQ61_GERMAN_COMPOUNDS_H
#include <stddef.h>

enum { RELOQ61_COMPOUND_CAPACITY=96 };
struct reloq_lexicon_override;
const struct reloq_lexicon_override *reloq61_german_computer_part(
    const unsigned char *,size_t);
const struct reloq_lexicon_override *reloq61_german_computer_noun(
    const unsigned char *,size_t);
int reloq61_german_computer_head(const unsigned char *,size_t);
size_t reloq61_german_computer_boundary(const unsigned char *,size_t);
#endif
