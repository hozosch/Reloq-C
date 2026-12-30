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
                  "violinist sponsor writer planner "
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

/* The analysis of a neighboring word may have restored a silent e or
 * removed a doubled consonant before the suffix. Its spelling on the
 * input track then differs from the original, but the two character
 * counts at the word boundary still measure the original span. Only
 * undo one of these changes when the counts confirm it. */
static inline int lead_count(delta_state *d, int32_t at, int back)
{
    for (unsigned i = 0; i < 16 && at; ++i) {
        int32_t node = vgetsc(d, back, 0, at, 0);
        if (!node || node == at) return back && i ? 0 : -1;
        if (!(*EVV_AT(const int32_t *, node) & 2)) {
            uint16_t count;
            memcpy(&count, TFLDS(EVV_AT(void *, node)), sizeof count);
            return count;
        }
        at = node;
    }
    return -1;
}

static inline void lead_context_spelling(delta_state *d, int32_t at, int back, char word[32])
{
    size_t n = strlen(word);
    /* A consonant followed by y can reappear when an -ied or -ies
       ending is split. Vowel + y stays intact, as in "played". */
    if (n >= 4 && lead_member(word + n - 3, "yed yes") &&
        strchr("bcdfghjklmnpqrstvwxz", word[n-4])) word[n-3] = 'i';
    if (n < 5) return;
    size_t end;
    if (word[n-1] == 'y' && word[n-2] == 'e') end = n - 1;
    else if (lead_member(word + n - 2, "ed er es")) end = n - 2;
    else if (lead_member(word + n - 3, "ing est")) end = n - 3;
    else return;
    if (!back) {
        /* A forward token ends just before the separator. Return to
         * its beginning to read both neighbors on the count track. */
        for (size_t i = n; i; --i)
            if (reloq61_english_context_character(d, &at, 1) != word[i-1]) return;
    }
    int before = lead_count(d, at, 1), after = lead_count(d, at, 0);
    if (before < 0 || after <= before) return;
    size_t width = (size_t)(after - before);
    if (width + 1 == n && word[end-1] == 'e') {
        memmove(word + end - 1, word + end, n - end + 1);
    } else if (width == n + 1 && width < 32 && end >= 3 &&
               strchr("bdfgklmnprstz", word[end-1]) && strchr("aeiou", word[end-2])) {
        memmove(word + end + 1, word + end, n - end + 1);
        word[end] = word[end-1];
    }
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
        lead_context_spelling(d, at, back, w);
        strcpy(words[i], w);
    }
}

/* The same noun phrase can follow different verbs and particles, as
 * in "kept their lead" and "held on to their lead". Only join a
 * particle to a verb that licenses it. */
static inline int lead_position_frame(char (*left)[32])
{
    const char *before = left[1];
    if (!strcmp(before, "on") || !strcmp(before, "onto"))
        return lead_member(left[2], "hold holds holding held hang hangs hanging hung");
    if (!strcmp(before, "to") && !strcmp(left[2], "on"))
        return lead_member(left[3], "hold holds holding held hang hangs hanging hung");
    if (!strcmp(before, "over"))
        return lead_member(left[2], "take takes taking taken took");
    if (!strcmp(before, "for"))
        return lead_member(left[2], "tie tied tying compete competed competing challenge "
                                    "challenged challenging battle battling battled");
    return lead_member(before, "in into with took take takes taking taken held hold "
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
    if (!lead_member(left[0], "narrow slim slight small wide huge big large early late "
                    "comfortable substantial commanding healthy decisive clear double "
                    "significant outright overall marginal slender growing strong "
                    "unassailable insurmountable dramatic romantic male female starring "
                    "comic principal joint sole shared opening tiny short solid thin "
                    "staggering convincing impressive modest sizeable sizable"))
        return 0;
    unsigned article = 1;
    size_t n = strlen(left[1]);
    if (lead_member(left[1], "very quite rather so too more less") ||
        (n > 3 && !strcmp(left[1] + n - 2, "ly"))) article = 2;
    else if (lead_member(left[1], "and but") && left[2][0]) article = 3;
    return lead_member(left[article], "a an the his her its our their your my");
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
    if (*before && !lead_member(before, "that because although though whether when whenever "
                                "where if unless until while once since")) return 0;
    unsigned i = lead_member(right[0], "also often sometimes usually rarely still "
                             "already even generally frequently") ? 1 : 0;
    /* At the beginning of a sentence a plural noun in "lead actors"
     * can look just like a singular verb. Require a predicate with a
     * material subject. Keep "causes of" available as a noun phrase. */
    if (!strcmp(right[i], "causes") && !strcmp(right[i+1], "of")) return 0;
    int material = lead_member(right[i], "causes affects damages harms hurts impairs "
                       "contaminates pollutes poisons disrupts accumulates occurs "
                       "melts freezes boils dissolves oxidizes oxidises reacts leaks "
                       "enters spreads corrodes conducts weighs");
    if (!*before) return material;
    if (!material && !lead_member(right[i], "is was has had does did can could will would "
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
           (lead_member(left[2], "is was seems seemed") &&
            lead_member(word, "clear likely possible obvious known evident true")) ||
           lead_member(word, "evidence fact sign proof risk possibility aware sure");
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
    if (lead_clause_subject(d, start, left, right)) return LEAD_METAL;
    if ((!strcmp(prev, "to") && lead_member(left[1], "exposure exposed allergic sensitive")) ||
        (!strcmp(prev, "for") &&
            (lead_member(left[1], "tested testing test screened screen") ||
             (lead_member(left[1], "paint dust water soil blood samples") &&
              lead_member(left[2 + lead_member(left[2], "the this that our")],
                          "tested testing test screened screen")))) ||
        (!strcmp(prev, "with") && lead_member(left[1], "contaminated tainted polluted")) ||
        lead_member(prev, "contains containing contained ingested inhaled detected "
                    "metal element") ||
        (!strcmp(prev, "much") && !strcmp(left[1], "how")) ||
        (!strcmp(next, "is") && lead_member(right[1], "toxic poisonous radioactive")) ||
        (!strcmp(next, "is") && !strcmp(right[1], "a") &&
            lead_member(right[2], "metal toxin contaminant pollutant")) ||
        (lead_member(prev, "and or with plus") && lead_substance(left[1])) ||
        (lead_member(next, "and or with plus") && lead_substance(right[1])) ||
        lead_member(prev, "molten pure metallic elemental toxic inorganic organic "
                    "dissolved powdered radioactive liquid scrap recycled "
                    "pencil smelted") ||
        (!strcmp(prev, "of") && lead_noun(left[1], "amount trace level concentration "
                    "gram kilogram milligram microgram ounce pound presence exposure "
                    "sample particle atom isotope piece sheet block bar")))
        return LEAD_METAL;

    if (!strcmp(prev, "of") && !strcmp(left[1], "point") &&
        lead_member(left[2], "melting boiling freezing")) return LEAD_METAL;

    /* Only inspect the complement of this noun. 'The lead in the film'
       and 'the lead in the drinking water' have the same syntactic frame. */
    const char *object = "";
    if (lead_member(next, "in from on")) {
        unsigned i = 1;
        if (lead_member(right[i], "a an the our their your his her my its this that "
                        "today's yesterday's tomorrow's")) ++i;
        if (lead_member(right[i], "new local daily national drinking tap contaminated "
                        "old public first latest upcoming next")) ++i;
        object = right[i];
        if (lead_member(object, "water paint blood dust air pipes soil gasoline fuel "
                        "food products plumbing toys glaze pottery cosmetics batteries"))
            return LEAD_METAL;
    }
    if (!strcmp(prev, "solid") && !lead_member(left[1], "a an his her your my our their its"))
        return LEAD_METAL;
    if (lead_member(prev, "can could should shall will would must might may please") ||
        lead_member(next, "us them him her me you to")) return LEAD_FRONT;

    if (lead_noun(object, "play film movie show production musical opera drama series "
                  "newspaper paper magazine article story report race tournament "
                  "league poll game match election competition championship "
                  "case investigation project campaign team division ranking") ||
        lead_member(object, "stage television polls print"))
        return LEAD_FRONT;

    /* A countable lead can be a clue or an advantage. Following
     * material nouns such as "a lead pipe" were checked above. */
    if (lead_member(prev, "a an") && lead_member(next, "is was has had does did can "
                    "could will would may might must should")) return LEAD_FRONT;

    /* A change of position, its extent, or a gap to another player. */
    if (lead_member(prev, "the his her its our their your my a an")) {
        if (lead_position_frame(left) || lead_member(next, "grows grew widened widens increased increases "
                        "shrinks shrank narrowed narrows disappeared evaporated "
                        "doubled over") ||
            (lead_member(next, "changes changed") && !strcmp(right[1], "hands")) ||
            (lead_member(next, "starts began begins") && !strcmp(right[1], "on") &&
             !strcmp(right[2], "page")) ||
            (!strcmp(left[1], "as") && lead_member(left[2], "cast chosen selected starred")))
            return LEAD_FRONT;
    }
    /* A measure of advantage or a role may be separated from its
       determiner by one or two modifiers. */
    if (lead_member(prev, "point goal stroke run lap seat length vote percentage second minute"))
        return LEAD_FRONT;
    if (lead_modified_position(left)) return LEAD_FRONT;
    return LEAD_UNRESOLVED;
}
#endif
