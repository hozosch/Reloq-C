/* English lead. Return a sense, leaving the two pronunciation templates,
 * stress, source positions and all inflected roots to the dialect grammar. */
#ifndef RELOQ61_ENGLISH_LEAD_H
#define RELOQ61_ENGLISH_LEAD_H

#include "reloq61_english_window.h"

enum lead_sense { LEAD_UNRESOLVED, LEAD_FRONT, LEAD_METAL };

/* Simple count nouns, including the regular plurals of words ending in ss. */
static inline int lead_noun(const char *word, const char *singulars)
{
    if (english_member(word, singulars)) return 1;
    size_t n = strlen(word);
    if (n < 3 || n >= 32 || word[n-1] != 's') return 0;
    char stem[32];
    memcpy(stem, word, n);
    stem[n-1] = 0;
    if (english_member(stem, singulars)) return 1;
    if (n < 5 || strcmp(word+n-4, "sses")) return 0;
    stem[n-2] = 0;
    return english_member(stem, singulars);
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
                  "violinist sponsor writer planner "
                  "guy man woman character player candidate partner driver") ||
        lead_noun(word, "article editorial headline story feature single track guitar "
                  "role r\364le part instrument voice vocal vehicle car runner horse") ||
        english_member(word, "stories women men edge time"))
        return LEAD_FRONT;
    if (english_member(word, "into up upwards upward down downward downwards back "
                    "around straight forth forward forwards anywhere somewhere nowhere "
                    "off offs ins")) return LEAD_FRONT;
    if (lead_noun(word, "atom ion isotope metal alloy ore oxide dioxide monoxide salt "
                  "acetate arsenate carbonate chromate chloride nitrate sulfate compound "
                  "bar brick casing coating overcoat candlestick container sinker "
                  "balloon line pipe pencil paint shield weight level sample particle "
                  "concentration measurement test bullet pellet colic") ||
        english_member(word, "contamination contaminant contaminated exposure poisoning "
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
    return english_member(w, "arsenic asbestos cadmium calcium chromium cobalt copper "
                       "gold iron lithium manganese mercury nickel silver tin zinc "
                       "uranium aluminum aluminium antimony bismuth brass bronze "
                       "metal metals pollutants contaminants chemicals toxins");
}

/* The same noun phrase can follow different verbs and particles, as
 * in "kept their lead" and "held on to their lead". Only join a
 * particle to a verb that licenses it. */
static inline int lead_position_frame(char (*left)[32])
{
    const char *before = left[1];
    if (!strcmp(before, "on") || !strcmp(before, "onto"))
        return english_member(left[2], "hold holds holding held hang hangs hanging hung");
    if (!strcmp(before, "to") && !strcmp(left[2], "on"))
        return english_member(left[3], "hold holds holding held hang hangs hanging hung");
    if (!strcmp(before, "over"))
        return english_member(left[2], "take takes taking taken took");
    if (!strcmp(before, "for"))
        return english_member(left[2], "tie tied tying compete competed competing challenge "
                                    "challenged challenging battle battling battled");
    return english_member(before, "in into with took take takes taking taken held hold "
                    "holds holding keep keeps kept keeping has have had gained gain "
                    "gains regain regained get got gets lost lose loses losing "
                    "maintain maintained maintains retain retained retains extend "
                    "extended extends increase increased cut reduced surrender "
                    "surrendered follow follows followed following share shares shared sharing "
                    "play plays played playing cast landed won win wins sing sings sang sung "
                    "claim claims claimed claiming capture captures captured capturing");
}

/* Recognize a degree adverb and coordinated adjectives without adding
 * each adverb to the lexicon. Restrict the optional words to the span
 * between a determiner and a recognized adjective. */
static inline int lead_modified_position(char (*left)[32])
{
    if (!english_member(left[0], "narrow slim slight small wide huge big large early late "
                    "comfortable substantial commanding healthy decisive clear double "
                    "significant outright overall marginal slender growing strong "
                    "unassailable insurmountable dramatic romantic male female starring "
                    "comic principal joint sole shared opening tiny short solid thin "
                    "staggering convincing impressive modest sizeable sizable"))
        return 0;
    unsigned article = 1;
    size_t n = strlen(left[1]);
    if (english_member(left[1], "very quite rather so too more less") ||
        (n > 3 && !strcmp(left[1] + n - 2, "ly"))) article = 2;
    else if (english_member(left[1], "and but") && left[2][0]) article = 3;
    return english_member(left[article], "a an the his her its our their your my");
}

/* The grammar can mark "that" as a demonstrative even after a
 * reporting verb. In "they found that lead was present", the following
 * finite verb needs a subject. A mass noun can fill that slot without
 * an article. Do not apply this to relative clauses like "the people
 * that lead us", to "that lead" in isolation or to a second sentence. */
static inline int lead_clause_subject(delta_state *d, int32_t start,
                                      char (*left)[32], char (*right)[32])
{
    const char *before = left[0];
    if (*before && !english_member(before, "that because although though whether when whenever "
                                "where if unless until while once since")) return 0;
    unsigned i = english_member(right[0], "also often sometimes usually rarely still "
                             "already even generally frequently") ? 1 : 0;
    /* At the beginning of a sentence a plural noun in "lead actors"
     * can look just like a singular verb. Require a predicate with a
     * material subject. Keep "causes of" available as a noun phrase. */
    if (!strcmp(right[i], "causes") && !strcmp(right[i+1], "of")) return 0;
    int material = english_member(right[i], "causes affects damages harms hurts impairs "
                       "contaminates pollutes poisons disrupts accumulates occurs "
                       "melts freezes boils dissolves oxidizes oxidises reacts leaks "
                       "enters spreads corrodes conducts weighs");
    if (!*before) return material;
    if (!material && !english_member(right[i], "is was has had does did can could will would "
                                  "may might must should cannot")) return 0;
    if (strcmp(before, "that")) return 1;
    if (!left[1][0]) return 0;
    struct english_read_cursor scan = {.words = start, .letters = start};
    const char *word = english_read_previous(d, &scan);
    if (!word || strcmp(word, "that")) return 0;
    word = english_read_previous(d, &scan);
    /* Skip an object pronoun or a particle in "warned us that",
     * "pointed out that". A noun phrase is not a reporting verb. */
    if (word && ((scan.kind == 14 && scan.form == 21) || !strcmp(word, "out")))
        word = english_read_previous(d, &scan);
    if (!word) return 0;
    /* Verbs, possible verbs and participles. The irregular "found"
     * can be marked as an adjective with the participle subcategory. */
    return scan.kind == 18 || scan.kind == 22 || scan.kind == 24 ||
           scan.kind == 25 || (scan.kind == 1 && scan.form == 7) ||
           (english_member(left[2], "is was seems seemed") &&
            english_member(word, "clear likely possible obvious known evident true")) ||
           english_member(word, "evidence fact sign proof risk possibility aware sure");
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
    english_neighbours(d, start, 1, left, 4);
    english_neighbours(d, end, 0, right, 5);
    const char *prev = left[0], *next = right[0];
    enum lead_sense head = lead_follower(next);

    /* A job title takes precedence over a remote mention of a metal.
       In particular, keep the two senses separate in 'the lead scientist
       tested the paint for lead'. */
    if (head == LEAD_FRONT && !english_member(next, "off up down back around straight"))
        return LEAD_FRONT;
    if (head == LEAD_METAL && strcmp(next, "out")) return LEAD_METAL;
    if (lead_clause_subject(d, start, left, right)) return LEAD_METAL;
    if ((!strcmp(prev, "to") && english_member(left[1], "exposure exposed allergic sensitive")) ||
        (!strcmp(prev, "for") &&
            (english_member(left[1], "tested testing test screened screen") ||
             (english_member(left[1], "paint dust water soil blood samples") &&
              english_member(left[2 + english_member(left[2], "the this that our")],
                          "tested testing test screened screen")))) ||
        (!strcmp(prev, "with") && english_member(left[1], "contaminated tainted polluted")) ||
        english_member(prev, "contains containing contained ingested inhaled detected "
                    "metal element") ||
        (!strcmp(prev, "much") && !strcmp(left[1], "how")) ||
        (!strcmp(next, "is") && english_member(right[1], "toxic poisonous radioactive")) ||
        (!strcmp(next, "is") && !strcmp(right[1], "a") &&
            english_member(right[2], "metal toxin contaminant pollutant")) ||
        (english_member(prev, "and or with plus") && lead_substance(left[1])) ||
        (english_member(next, "and or with plus") && lead_substance(right[1])) ||
        english_member(prev, "molten pure metallic elemental toxic inorganic organic "
                    "dissolved powdered radioactive liquid scrap recycled "
                    "pencil smelted") ||
        (!strcmp(prev, "of") && lead_noun(left[1], "amount trace level concentration "
                    "gram kilogram milligram microgram ounce pound presence exposure "
                    "sample particle atom isotope piece sheet block bar")))
        return LEAD_METAL;

    if (!strcmp(prev, "of") && !strcmp(left[1], "point") &&
        english_member(left[2], "melting boiling freezing")) return LEAD_METAL;

    /* Only inspect the complement of this noun. 'The lead in the film'
       and 'the lead in the drinking water' have the same syntactic frame. */
    const char *object = "";
    if (english_member(next, "in from on")) {
        unsigned i = 1;
        if (english_member(right[i], "a an the our their your his her my its this that "
                        "today's yesterday's tomorrow's")) ++i;
        if (english_member(right[i], "new local daily national drinking tap contaminated "
                        "old public first latest upcoming next")) ++i;
        object = right[i];
        if (english_member(object, "water paint blood dust air pipes soil gasoline fuel "
                        "food products plumbing toys glaze pottery cosmetics batteries"))
            return LEAD_METAL;
    }
    if (!strcmp(prev, "solid") && !english_member(left[1], "a an his her your my our their its"))
        return LEAD_METAL;
    if (english_member(prev, "can could should shall will would must might may please") ||
        english_member(next, "us them him her me you to")) return LEAD_FRONT;

    if (lead_noun(object, "play film movie show production musical opera drama series "
                  "newspaper paper magazine article story report race tournament "
                  "league poll game match election competition championship "
                  "case investigation project campaign team division ranking") ||
        english_member(object, "stage television polls print"))
        return LEAD_FRONT;

    /* A countable lead can be a clue or an advantage. Following
     * material nouns such as "a lead pipe" were checked above. */
    if (english_member(prev, "a an") && english_member(next, "is was has had does did can "
                    "could will would may might must should")) return LEAD_FRONT;

    /* A change of position, its extent, or a gap to another player. */
    if (english_member(prev, "the his her its our their your my a an")) {
        if (lead_position_frame(left) || english_member(next, "grows grew widened widens increased increases "
                        "shrinks shrank narrowed narrows disappeared evaporated "
                        "doubled over") ||
            (english_member(next, "changes changed") && !strcmp(right[1], "hands")) ||
            (english_member(next, "starts began begins") && !strcmp(right[1], "on") &&
             !strcmp(right[2], "page")) ||
            (!strcmp(left[1], "as") && english_member(left[2], "cast chosen selected starred")))
            return LEAD_FRONT;
    }
    /* A measure of advantage or a role may be separated from its
       determiner by one or two modifiers. */
    if (english_member(prev, "point goal stroke run lap seat length vote percentage second minute"))
        return LEAD_FRONT;
    if (lead_modified_position(left)) return LEAD_FRONT;
    return LEAD_UNRESOLVED;
}
#endif
