/* English lead. Return a sense, leaving the two pronunciation templates,
 * stress, source positions and all inflected roots to the dialect grammar. */
#ifndef RELOQ61_ENGLISH_LEAD_H
#define RELOQ61_ENGLISH_LEAD_H

#include "reloq61_english_read.h"

enum lead_sense { LEAD_UNRESOLVED, LEAD_FRONT, LEAD_METAL };

/* Match whole words in a grammatical or semantic class. */
static inline int lead_member(const char *w, const char *group)
{
    size_t n = strlen(w);
    if (!n) return 0;
    while (*group) {
        size_t len = strcspn(group, " ");
        if (len == n && !memcmp(group, w, len)) return 1;
        group += len;
        if (*group) ++group;
    }
    return 0;
}

/* Simple count nouns, including the regular plurals of words ending in ss. */
static inline int lead_noun(const char *word, const char *singulars)
{
    if (lead_member(word, singulars)) return 1;
    size_t n = strlen(word);
    if (n < 3 || n >= 32 || word[n-1] != 's') return 0;
    char stem[32];
    memcpy(stem, word, n);
    stem[n-1] = 0;
    if (lead_member(stem, singulars)) return 1;
    if (n < 5 || strcmp(word+n-4, "sses")) return 0;
    stem[n-2] = 0;
    return lead_member(stem, singulars);
}

/* A following noun can denote a job, a featured part, a publication or
 * a material. Also keep particle readings such as 'lead off' available
 * to the original syntactic fallback, where compound boundaries matter. */
static inline enum lead_sense lead_follower(const char *word)
{
    if (lead_noun(word, "actor actress artist author analyst architect attorney coach "
                  "designer developer director editor engineer investigator lawyer "
                  "manager negotiator producer researcher scientist singer speaker "
                  "vocalist dancer guitarist pilot programmer detective consultant "
                  "guy man woman character player candidate partner driver") ||
        lead_noun(word, "article editorial headline story feature single track guitar "
                  "role r\364le part instrument voice vocal vehicle car runner horse") ||
        lead_member(word, "stories women men edge time"))
        return LEAD_FRONT;
    if (lead_member(word, "into up upwards upward down downward downwards back "
                    "around straight forth forward forwards anywhere somewhere nowhere "
                    "off offs ins")) return LEAD_FRONT;
    if (lead_noun(word, "atom ion isotope metal alloy ore oxide dioxide monoxide salt "
                  "acetate arsenate carbonate chromate chloride nitrate sulfate compound "
                  "bar brick casing coating overcoat candlestick container sinker "
                  "balloon line pipe pencil paint shield weight level sample particle "
                  "concentration measurement test bullet pellet colic") ||
        lead_member(word, "contamination contaminant contaminated exposure poisoning "
                    "poison poisoned toxicity toxic pollution dust fumes residue content "
                    "mining solder soldering shielding protection gasoline petrol glass "
                    "foot feet footed base based tetraethyl acid battery batteries "
                    "plumbing pigment glaze out"))
        return LEAD_METAL;
    return LEAD_UNRESOLVED;
}

/* The previous word-class tests operated on a fenced span that can also
 * be a component of a larger word. Keep that fallback separate from the
 * contextual decision for a complete word. */
static inline int reloq61_english_lead_test(delta_state *d, enum lead_sense sense)
{
    int32_t at = d->lpta.node, end = d->rpta.node;
    if (!at || !end || deltaErrorThrown(d)) return 1;
    char word[32];
    size_t n = 0;
    while (at != end && n + 1 < sizeof word) {
        int c = reloq61_english_context_character(d, &at, 0);
        if (c <= 0) return 1;
        /* The character projection can preserve the uppercase accent in rôle. */
        word[n++] = c == 0xd4 ? (char)0xf4 : (char)c;
    }
    if (at != end) return 1;
    word[n] = 0;
    return lead_follower(word) != sense;
}

static inline int lead_substance(const char *w)
{
    return lead_member(w, "arsenic asbestos cadmium calcium chromium cobalt copper "
                       "gold iron lithium manganese mercury nickel silver tin zinc "
                       "uranium aluminum aluminium antimony bismuth brass bronze "
                       "metal metals pollutants contaminants chemicals toxins");
}

/* Read a bounded noun phrase, stopping at punctuation, tags or exhaustion.
 * A missing word is never evidence for a particular pronunciation. */
static inline void lead_context(delta_state *d, int32_t at, int back,
                                char (*words)[32], unsigned length)
{
    for (unsigned i = 0; i < length; ++i) {
        char w[32];
        if (read_subject_word(d, &at, back, w) != READ_WORD) break;
        if (!strcmp(w, "<spr>")) break;
        strcpy(words[i], w);
    }
}

static inline enum lead_sense reloq61_english_lead_vowel(delta_state *d,
                                                        int32_t start, int32_t end)
{
    if (!d || !d->vars || !start || !end || deltaErrorThrown(d)) return LEAD_UNRESOLVED;
    int32_t p = start;
    for (const char *s = "lead"; *s; ++s)
        if (reloq61_english_context_character(d, &p, 0) != *s) return LEAD_UNRESOLVED;
    if (p != end) return LEAD_UNRESOLVED;

    char left[4][32] = {{0}}, right[5][32] = {{0}};
    lead_context(d, start, 1, left, 4);
    lead_context(d, end, 0, right, 5);
    const char *prev = left[0], *next = right[0];
    enum lead_sense head = lead_follower(next);

    /* A job title takes precedence over a remote mention of a metal.
       In particular, keep the two senses separate in 'the lead scientist
       tested the paint for lead'. */
    if (head == LEAD_FRONT && !lead_member(next, "off up down back around straight"))
        return LEAD_FRONT;
    if (head == LEAD_METAL && strcmp(next, "out")) return LEAD_METAL;
    if ((!strcmp(prev, "to") && lead_member(left[1], "exposure exposed allergic")) ||
        (!strcmp(prev, "for") &&
            (lead_member(left[1], "tested testing test screened screen") ||
             (lead_member(left[1], "paint dust water soil blood samples") &&
              lead_member(left[2 + lead_member(left[2], "the this that our")],
                          "tested testing test screened screen")))) ||
        (!strcmp(prev, "with") && lead_member(left[1], "contaminated tainted polluted")) ||
        lead_member(prev, "contains containing contained ingested inhaled detected") ||
        (lead_member(prev, "and or with plus") && lead_substance(left[1])) ||
        (lead_member(next, "and or with plus") && lead_substance(right[1])) ||
        lead_member(prev, "molten pure metallic elemental toxic inorganic organic "
                    "dissolved powdered radioactive solid liquid scrap recycled "
                    "pencil smelted") ||
        (!strcmp(prev, "of") && lead_noun(left[1], "amount trace level concentration "
                    "gram kilogram milligram microgram ounce pound presence exposure "
                    "sample particle atom isotope piece sheet block bar")))
        return LEAD_METAL;

    /* Only inspect the complement of this noun. 'The lead in the film'
       and 'the lead in the drinking water' have the same syntactic frame. */
    const char *object = "";
    if (lead_member(next, "in from on")) {
        unsigned i = 1;
        if (lead_member(right[i], "a an the our their your his her my its this that")) ++i;
        if (lead_member(right[i], "new local daily national drinking tap "
                        "old public first latest upcoming")) ++i;
        object = right[i];
        if (lead_member(object, "water paint blood dust air pipes soil gasoline fuel "
                        "food products plumbing toys glaze pottery cosmetics batteries"))
            return LEAD_METAL;
    }
    if (lead_member(prev, "can could should shall will would must might may please") ||
        lead_member(next, "us them him her me you to")) return LEAD_FRONT;

    if (lead_noun(object, "play film movie show production musical opera drama series "
                  "newspaper paper magazine article story report race tournament "
                  "league poll game match election competition championship") ||
        lead_member(object, "stage television polls print"))
        return LEAD_FRONT;

    /* A measure of advantage or a role may be separated from its
       determiner by one or two modifiers. */
    if (lead_member(prev, "point goal stroke run lap seat length vote percentage"))
        return LEAD_FRONT;
    unsigned article = lead_member(left[1], "very quite fairly relatively surprisingly "
                                  "increasingly seemingly") ? 2 : 1;
    if (lead_member(prev, "narrow slim slight small wide huge big large early late "
                    "comfortable substantial commanding healthy decisive clear double "
                    "significant outright overall marginal slender growing strong "
                    "unassailable insurmountable dramatic romantic male female starring "
                    "comic principal joint sole shared opening") &&
        lead_member(left[article], "a an the his her its our their your my"))
        return LEAD_FRONT;
    if (lead_member(prev, "a an the his her its our their your my") &&
        lead_member(left[1], "in into with took take takes taking taken held hold "
                    "holds holding keep keeps kept keeping has have had gained gain "
                    "gains regain regained get got gets lost lose loses losing "
                    "maintain maintained maintains retain retained retains extend "
                    "extended extends increase increased cut reduced surrender "
                    "surrendered follow follows followed following share shares shared "
                    "play plays played playing cast landed won win wins"))
        return LEAD_FRONT;
    return LEAD_UNRESOLVED;
}
#endif
