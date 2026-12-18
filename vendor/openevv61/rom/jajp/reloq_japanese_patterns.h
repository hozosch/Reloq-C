/* Shared English spelling patterns for the Japanese reader. The caller
 * supplies a padded, lower-case word and a separate stress accumulator. */
#ifndef RELOQ_JAPANESE_PATTERNS_H
#define RELOQ_JAPANESE_PATTERNS_H

static inline int jp_begins(const char *p, const char *part)
{
    return !strncmp(p, part, strlen(part));
}

/* The geminate closure of up- is shared with the stressed cup- syllable.
 * Double p leaves the second stop for the following onset. */
static inline int jp_up_syllable(struct jp_sounds *s, int doubled, int onset)
{
    if (onset) jp_emit(s, "k", 0);
    jp_emit(s, "aQ", doubled || onset ? 2 : 1);
    if (!doubled) jp_emit(s, jp_closed_sound('p'), 0);
    return 2 + onset;
}

/* Within a consonant cluster an initial short vowel can lose the
 * long-vowel reading of the corresponding word-internal spelling. */
static inline int jp_prefix_cluster(struct jp_sounds *s, const char *p)
{
    if (*p == 'i' && ((p[1] == 'n' && p[2] == 'd') || (p[1] == 'g' && p[2] == 'n'))) {
        jp_emit(s, "i", 1);
        return jp_part(s, 2, jp_closed_sound(p[1]), 0);
    }
    if (*p == 'c' && jp_begins(p+1, "omm")) return jp_part(s, 3, "ko", 1);
    /* Productive negative and subordinate prefixes. The closing
     * consonant has no independent stress. */
    if ((*p == 'd' && jp_begins(p+1, "is")) ||
        (*p == 'n' && jp_begins(p+1, "on")) ||
        (*p == 's' && jp_begins(p+1, "ub") && jp_checked(p[3]))) {
        char onset[] = {*p, p[1] == 'u' ? 'a' : p[1], 0};
        jp_emit(s, onset, 1);
        return jp_part(s, 3, jp_closed_sound(p[2]), 0);
    }
    return 0;
}

/* Initial vowel prefixes often share a consonant with the stem. Leave
 * that consonant in the input, so it can join the following nucleus. */
static inline int jp_initial(struct jp_sounds *s, const char *p)
{
    const struct jp_component *modifier = jp_component_find(jp_modifiers, JP_COUNT(jp_modifiers), p, 0);
    if (modifier) {
        /* Do not detach inter- or our- from the start of a vowel group. */
        int guarded = jp_begins(p, "inter") || jp_begins(p, "our");
        if (!guarded || jp_checked(p[modifier->used])) {
            int stress = 1;
            if (jp_begins(p, "any")) stress = 3;
            else if (jp_begins(p, "after") || jp_begins(p, "aqua") ||
                     jp_begins(p, "hum") || jp_begins(p, "iden")) stress = 2;
            return jp_part(s, modifier->used, modifier->sounds, stress);
        }
    }
    /* Treat initial y as a short vowel after the sibilant. */
    if (*p == 's' && p[1] == 'y') return jp_part(s, 2, "si", 2);
    int cluster = jp_prefix_cluster(s, p);
    if (cluster) return cluster;
    char a = p[0], b = p[1], c = p[2];
    if (a == 'a' && b == 'c' && c == 'c' && jp_among(p[3], "ei"))
        return jp_part(s, 2, "aku", 2);
    int doubled = b == c && ((a == 'a' && jp_among(b, "nmtr")) || (a == 'i' && b == 'r'));
    if ((a == 'a' && b == 'b') || (a == 'e' && b == 'n') || doubled) {
        char vowel[] = {a, 0};
        return jp_part(s, 1 + doubled, vowel, 1);
    }
    if (a == 'b' && b == 'e' && jp_checked(c)) {
        if (jp_among(c, "nd")) return jp_part(s, 2, c == 'd' ? "beQ" : "be", 2);
        return jp_part(s, 2, "bi", 1);
    }
    if (a == 'u' && b == 'n') return jp_part(s, c == 'i' ? 2 : 1, c == 'i' ? "yun" : "a", 1);
    if (a == 's' && b == 'c' && jp_among(c, "ei"))
        return jp_part(s, c == 'e' ? 2 : 3, c == 'e' ? "s" : "sai", c == 'e' ? 0 : 2);
    if (a == 'p' && b == 's') return 1;
    if (jp_among(a, "cg") && b == 'a' && jp_checked(c)) {
        char syllable[] = {a == 'c' ? 'k' : 'g', 'y', 'a', 0};
        return jp_part(s, 2, syllable, 2);
    }
    if (jp_among(a, "bv") && b == 'i' && c == 'o') return jp_part(s, 3, "baio", 2);
    /* re- and pre- take a long English E before most consonants.
     * With pre-, the vowel after the cluster carries the accent. */
    int lead = a == 'p';
    if (jp_begins(p + lead, "re")) {
        char next = p[lead+2];
        if (jp_checked(next) || (!lead && jp_among(next, "rw"))) {
            if (lead) jp_emit(s, jp_closed_sound('p'), 0);
            return jp_part(s, lead+2, lead && next == 's' ? "re" : "ri", lead+1);
        }
    }
    if (a == 'u' && b == 'p' && (jp_checked(c) || jp_among(c, "rw")))
        return jp_up_syllable(s, c == b, 0);
    if (jp_begins(p, "trans")) {
        jp_emit(s, "toraN", 1);
        if (!jp_checked(p[5])) return 4;
        return jp_part(s, 5, jp_closed_sound('s'), 0);
    }
    return 0;
}

/* Model -tion and its relatives as an onset and a common ending.
 * A long vowel immediately before the ending attracts the accent. */
static inline int jp_palatal_ending(struct jp_sounds *s, const char *p)
{
    int long_vowel = jp_among(*p, "aou");
    const char *q = p + long_vowel;
    if (jp_among(*q, "st") && jp_begins(q+1, "ion") &&
        !(*p == 'u' && *q == 's')) {
        if (long_vowel) jp_emit(s, jp_long_spelling(*p), 7);
        return jp_part(s, 4+long_vowel, *q == 's' ? "joN" : "shoN", long_vowel ? 0 : -8);
    }
    if (jp_begins(p, "ssion") || jp_begins(p, "shion")) {
        if (p[1] == 's') jp_emit(s, "Q", 0);
        return jp_part(s, 5, "shoN", -8);
    }
    if (jp_among(*p, "ct") && jp_begins(p+1, "ial"))
        return jp_part(s, 4, "sharu", p[4] == '#' ? -9 : 2);
    if (jp_among(*p, "cst") && jp_begins(p+1, "ian#"))
        return jp_part(s, 4, "shaN", 2);
    if (jp_begins(p, "cian")) return jp_part(s, 4, "shan", -8);
    if (jp_among(*p, "ct") && p[1] == 'i') {
        if (jp_begins(p+2, "ent#")) return jp_part(s, 5, "sheNto", 1);
        if (jp_begins(p+2, "ous#")) return jp_part(s, 5, "shasu", -9);
    }
    return 0;
}

/* A final head takes precedence over a free stem. For example, the
 * head of a compound in -land can take stress from its modifier. */
static inline int jp_compound_stem(struct jp_sounds *s, const char *p, int n)
{
    if (n < 3) return 0;
    if (n <= 6) {
        const struct jp_component *head = jp_component_find(jp_heads, JP_COUNT(jp_heads), p, n);
        if (head) return jp_part(s, n, head->sounds, 7);
    }
    /* Read the Greek combining form literally, preserving hiatus. */
    if (jp_begins(p, "aero")) {
        char literal[] = {p[0], p[1], p[2], p[3], 0};
        return jp_part(s, 4, literal, 5);
    }
    const struct jp_component *root = jp_component_find(jp_roots, JP_COUNT(jp_roots), p, 0);
    if (!root) return 0;
    /* Check the letter following the component before shortening a
     * vowel or forming a long one in a closed syllable. */
    if ((jp_begins(p, "how") || jp_begins(p, "accu") ||
         jp_begins(p, "brea") || jp_begins(p, "bui")) &&
        !jp_checked(p[root->used])) return 0;
    int stress = 2;
    if (jp_begins(p, "two")) stress = 0;
    else if (jp_begins(p, "down") || jp_begins(p, "ysis")) stress = 1;
    else if (jp_begins(p, "door") || jp_begins(p, "heart") || jp_begins(p, "cei")) stress = 3;
    else if (jp_begins(p, "accu") || jp_begins(p, "creat") || jp_begins(p, "ouble")) stress = 5;
    else if (jp_begins(p, "stion")) stress = -8;
    return jp_part(s, root->used, root->sounds, stress);
}

/* Append the allomorph selected by the final consonant. The plural
 * and the nominal ending never introduce a second stress. */
static inline int jp_inflect_head(struct jp_sounds *s, const char *p, int n)
{
    if (n < 4 || n > 6 || !jp_among(p[n-1], "sy")) return 0;
    int nominal = p[n-1] == 'y';
    char final = p[n-2];
    int ph = final == 'h' && p[n-3] == 'p';
    int sibilant = final == 'e' && p[n-3] == 's';
    if (!ph && (nominal || (!sibilant && !jp_among(final, "dlmry")))) return 0;
    const struct jp_component *head = jp_component_find(jp_heads, JP_COUNT(jp_heads), p, n-1);
    if (!head) return 0;
    char root[sizeof head->sounds];
    memcpy(root, head->sounds, sizeof root);
    size_t len = strlen(root);
    if (len < 2) return 0;
    if (final == 'd') root[len-2] = 0;
    else if (nominal || sibilant) root[len-1] = 'i';
    jp_emit(s, root, 7);
    return jp_part(s, n, nominal ? "-" : ph ? "su" : "zu", 0);
}

/* Split the consonant preceding -ive and -ual from the common tail.
 * The ending, rather than a separate lexical entry, sets the stress. */
static inline int jp_adjective(struct jp_sounds *s, const char *p, int n)
{
    int initial_i = *p == 'i';
    if (n == 4 + initial_i && jp_begins(p + initial_i, "able")) {
        if (initial_i) jp_emit(s, jp_long_spelling('i'), 7);
        return jp_part(s, n, "aburu", initial_i ? 0 : -9);
    }
    if (n >= 3 && n <= 6 && jp_begins(p+n-3, "ive")) {
        int onset = n - 3;
        if (onset == 1 && jp_among(*p, "st")) jp_emit(s, *p == 't' ? "t" : "j", 0);
        else if (onset == 2 && jp_begins(p, "ss")) jp_emit(s, "Qsh", 0);
        else if (onset == 3 && jp_begins(p, "sit")) {
            jp_emit(s, "jit", 2);
            return jp_part(s, n, "ibu", 0);
        } else if (onset) return 0;
        return jp_part(s, n, "ibu", onset ? 1 : -7);
    }
    if (n == 3 && jp_begins(p, "is") && jp_among(p[2], "tm")) {
        jp_emit(s, p[2] == 't' ? "isu" : "izu", 8);
        return jp_part(s, n, jp_closed_sound(p[2]), 0);
    }
    if (n == 4 && jp_begins(p, "ural")) return jp_part(s, n, "yuraru", -9);
    if (n == 3 && jp_begins(p, "ual")) return jp_part(s, n, "yuaru", -9);
    if (n == 4 && jp_among(*p, "st") && jp_begins(p+1, "ual"))
        return jp_part(s, n, *p == 's' ? "juaru" : "charu", -9);
    int initial_e = *p == 'e';
    if (n == 3 + initial_e && jp_begins(p + initial_e, "ous")) {
        if (initial_e) jp_emit(s, "e", 1);
        return jp_part(s, n, "asu", initial_e ? 0 : 1);
    }
    return 0;
}

/* Inflect a single stressed stem without repeating its spelling or
 * shifting the accent to the inflection. */
static inline int jp_derived_end(struct jp_sounds *s, const char *p, int n)
{
    int used = jp_adjective(s, p, n);
    if (used) return used;
    if (n == 4 && jp_among(*p, "aeou") && jp_begins(p+1, "yer")) {
        const char *root = *p == 'o' ? "oi" : *p == 'u' ? "ai" : jp_long_spelling(*p);
        jp_emit(s, root, 7);
        return jp_part(s, n, "ya-", 0);
    }
    if (jp_begins(p, "end")) {
        const char *tail = p+3;
        const char *ending = NULL;
        if (n == 3) ending = jp_closed_sound('d');
        if (jp_begins(tail, "s#")) ending = "zu";
        if (jp_begins(tail, "ing#")) ending = "diNgu";
        if (jp_begins(tail, "ed#")) ending = "diQdo";
        if (jp_begins(tail, "er#")) ending = "da-";
        if (ending) {
            jp_emit(s, "eN", 7);
            return jp_part(s, n, ending, 0);
        }
    }
    if (jp_begins(p, "if")) {
        const char *ending = NULL;
        if (jp_begins(p+2, "y#")) ending = "";
        if (jp_begins(p+2, "ier#")) ending = "a-";
        if (jp_begins(p+2, "ies#")) ending = "zu";
        if (jp_begins(p+2, "ied#")) ending = jp_closed_sound('d');
        if (ending) {
            jp_emit(s, "ifai", 1);
            return jp_part(s, n, ending, 0);
        }
    }
    if (jp_begins(p, "ic")) {
        if (n == 4 && jp_begins(p+2, "al")) return jp_part(s, n, "ikaru", -9);
        if (n == 2 || (n == 3 && p[2] == 's')) {
            jp_emit(s, "iQku", -9);
            return jp_part(s, n, n == 2 ? "" : jp_closed_sound('s'), 0);
        }
    }
    if (jp_begins(p, "ward") && (n == 4 || (n == 5 && p[4] == 's'))) {
        jp_emit(s, "wa-", 1);
        return jp_part(s, n, n == 5 ? "zu" : jp_closed_sound('d'), 0);
    }
    if (jp_among(*p, "ei") && jp_begins(p+1, "re")) {
        int high = *p == 'i';
        if (n == 3 || (n == 4 && (p[3] == 's' || (high && p[3] == 'd')))) {
            jp_emit(s, high ? "aia-" : "a-", high ? 7 : 2);
            if (n == 3) return n;
            return jp_part(s, n, p[3] == 's' ? "zu" : jp_closed_sound('d'), 0);
        }
    }
    return 0;
}

/* Unlike a short vowel before a doubled stop, the vowel before a
 * doubled liquid can link directly to the next syllable. */
static inline int jp_liquid(struct jp_sounds *s, const char *p)
{
    char first = *p, next = p[2];
    if (p[1] == 'l') {
        if (first == 'a' && next == 'l') {
            if (jp_among(p[3], "aeiouy")) return jp_part(s, 3, "ar", 2);
            return jp_part(s, 2, "o-", 3);
        }
        if (next == 'k' && jp_among(first, "ao")) return jp_part(s, 2, "o-", 3);
        if (next == 't' && jp_among(first, "au")) return jp_part(s, 2, "aru", 2);
    }
    if ((first == 's' && jp_begins(p+1, "tle")) ||
        (first == 'z' && jp_begins(p+1, "zle"))) {
        if (first == 's') jp_emit(s, "Q", 0);
        jp_emit(s, jp_closed_sound(first), 0);
        return jp_part(s, 4, jp_closed_sound('l'), 0);
    }
    if (jp_among(first, "dt") && p[1] == 'l' && next == 'e') {
        jp_emit(s, jp_closed_sound(first), 0);
        return jp_part(s, 3, jp_closed_sound('l'), 0);
    }
    return 0;
}

/* U in a closed syllable often takes the open A vowel. Resolve the
 * consonant or cluster separately unless it is part of the nucleus. */
static inline int jp_short_u(struct jp_sounds *s, char *p)
{
    char c = p[1], after = p[2];
    if (c == 's' && jp_among(after, "aei")) return jp_part(s, 2, "yu-z", 4);
    if (c == 'l' && after == 'a') return jp_part(s, 1, "yu", 4);
    if (jp_among(c, "mn") && jp_checked(after)) return jp_part(s, 2, "aN", 1);
    if (c == 'c' && after == 'k') return jp_part(s, 2, "aQ", 3);
    if (after == 't' && jp_among(c, "cps")) {
        jp_emit(s, "a", c == 's' ? 2 : 3);
        return jp_part(s, 2, jp_closed_sound(c), 0);
    }
    if (c == 's' && after == 'h') return jp_part(s, 3, "aQshu", 2);
    if (c == 's' && after == '#') return jp_part(s, 2, "asu", 1);
    if (jp_among(c, "glps")) return jp_part(s, 1, "a", 2);
    if (jp_checked(c) && after == 'e') {
        p[2] = c;  /* Keep the consonant for the following syllable. */
        return jp_part(s, 2, jp_long_spelling('u'), 4);
    }
    return 0;
}

static inline int jp_vowel_cluster(struct jp_sounds *s, const char *p)
{
    char first = p[0], second = p[1], third = p[2];
    if (first == 'a' && jp_among(second, "cp") && second == third) {
        char stop = second == 'c' ? 'k' : second;
        if (jp_checked(p[3])) {
            jp_emit(s, "a", 1);
            return jp_part(s, 3, jp_closed_sound(stop), 0);
        }
        char syllable[] = {'a', stop, 0};
        return jp_part(s, 3, syllable, 1);
    }
    if (first == 'a' && second == 'w') {
        if (third == 'e') return jp_part(s, 3, "o-", 5);
        if (jp_checked(third) || jp_among(third, "ry")) return jp_part(s, 2, "o-", 5);
    }
    if (third == 'r' && p[3] == 'y' &&
        ((first == 'a' && second == 'i') || (first == 'e' && second == 'e'))) {
        jp_emit(s, first == 'a' ? "ea" : "ia", 5);
        return jp_part(s, 4, "ri-", 0);
    }
    if (third == 'r') {
        if (first == 'a' && jp_among(second, "ie")) return jp_part(s, 3, "ea-", 5);
        if (first == 'e' && jp_among(second, "ae"))
            return jp_part(s, 3, "ia", second == 'a' ? 3 : 5);
        if (first == 'o' && second == 'u') {
            if (jp_among(p[3], "aeio")) return jp_part(s, 3, "a", 3);
            if (p[3] == 'r') return jp_part(s, 3, "a-", 3);
            return jp_part(s, 3, "awa", 3);
        }
    }
    if (first == 'o' && second == 'u' && third == 'g' && p[3] == 'h') {
        if (p[4] == 't') return jp_part(s, 4, "o-", 3);
        return jp_part(s, 4, p[4] == '#' ? "afu" : "af", 3);
    }
    if (first == 'o' && second == 'o' && jp_among(third, "kt"))
        return jp_part(s, 2, "uQ", 3);
    if (first == 'o' && second == 'y' && jp_checked(third))
        return jp_part(s, 3, third == '#' ? "o-i" : "oi", 2);
    if (first == 'u' && second == 'y' && jp_among(third, "s#"))
        return jp_part(s, 2, "ai", third == '#' ? 1 : 5);
    if (first == 'e' && second == 'a' && third == 'u')
        return jp_part(s, 3, "o-", p[3] == '#' ? 1 : 5);
    /* Silent GH after I, including the longer EI spelling. */
    if (first == 'e' && jp_begins(p+1, "igh")) return jp_part(s, 4, "ai", 3);
    if (first == 'i' && second == 'g' && (third == 'n' || third == 'h'))
        return jp_part(s, third == 'h' ? 3 : 2, jp_long_spelling('i'), 7);
    return 0;
}

static inline int jp_s_cluster(struct jp_sounds *s, char *p)
{
    char a = p[1], b = p[2];
    if (a == 'u') {
        int doubled = b == p[3];
        if (jp_among(b, "bf") || (b == 'p' && doubled)) return jp_part(s, 2 + (b == 'p'), "sa", 2);
        if (b == 'r' && doubled) return jp_part(s, 3, "sa", 1);
    }
    if (a == 'c') {
        if (jp_begins(p+2, "ious")) return jp_part(s, 6, "shasu", 0);
        if (b == 'i') return jp_part(s, 3, "sai", 2);
        jp_emit(s, jp_closed_sound('s'), 0);
        if (b == 'h') {
            p[2] = 'k';
            return 2;
        }
        return jp_part(s, 2, jp_checked(b) ? jp_closed_sound('k') : "k", 0);
    }
    if (a == 'w') {
        if (jp_among(b, "ei")) return jp_part(s, 2, "suw", 0);
        if (b == 'u' && jp_checked(p[3])) {
            jp_emit(s, jp_closed_sound('s'), 0);
            return jp_part(s, 3, "wa", 2);
        }
    }
    if (a == 't' && b == 'r') {
        jp_emit(s, jp_closed_sound('s'), 0);
        return jp_part(s, 2, jp_closed_sound('t'), 0);
    }
    return 0;
}

/* In QU the U represents a glide. The following A rounds before
 * liquids and nasals, with the liquid determining its length. */
static inline int jp_qu_group(struct jp_sounds *s, char *p)
{
    int lead = p[0] == 'c';
    if (!jp_begins(p+lead, "qu")) return 0;
    if (p[lead+2] == 'y') return jp_part(s, lead+3, "ki-", lead ? 0 : 2);
    if (lead || p[2] != 'a') return 0;
    if (jp_among(p[3], "rln")) {
        jp_emit(s, jp_closed_sound('k'), 0);
        return jp_part(s, p[3] == 'r' ? 4 : 3, p[3] == 'n' ? "o" : "o-", 2);
    }
    p[2] = 'o';
    return jp_part(s, 2, jp_closed_sound('k'), 0);
}

/* Vowel plus r. A written e after r opens a second vowel in the
 * Japanese reading. A preceding double vowel may instead supply it. */
static inline int jp_r_vowel(struct jp_sounds *s, const char *p)
{
    if (p[1] == 'r') {
        if (p[2] == 'e' && jp_among(*p, "ao")) {
            jp_emit(s, *p == 'a' ? "e" : "o", *p == 'a' ? 5 : 2);
            return jp_part(s, 3, *p == 'a' ? "a-" : "a", 0);
        }
        if (*p == 'o' && p[2] == 's' && p[3] == '#') {
            jp_emit(s, "a-", -7);
            return jp_part(s, 3, jp_closed_sound('z'), 0);
        }
        return 0;
    }
    if (p[2] != 'r') return 0;
    if (*p == 'i' && p[1] == 'e' && jp_checked(p[3])) return jp_part(s, 3, "ia-", 2);
    if (*p != 'o') return 0;
    if (p[1] == 'a') return jp_part(s, 3, jp_long_spelling(*p), 5);
    if (p[1] == 'o') return jp_part(s, 3, "ua", 3);
    if (p[1] == 'u' && p[3] == 'y') {
        jp_emit(s, "a", 3);
        return jp_part(s, 4, "ri-", 0);
    }
    return 0;
}

/* Before d, adapt a nasal as one mora and an l as a supported liquid.
 * Keep d available to a possible following vowel. */
static inline int jp_before_d(struct jp_sounds *s, const char *p)
{
    if (p[2] == 'd') {
        if (p[1] == 'n' && jp_among(*p, "ei")) {
            int high = *p == 'i';
            jp_emit(s, high ? jp_long_spelling(*p) : "e", high ? 5 : 7);
            return jp_part(s, 2, jp_closed_sound('n'), 0);
        }
        if (*p == 'o' && p[1] == 'l') {
            jp_emit(s, jp_long_spelling(*p), 3);
            jp_emit(s, jp_closed_sound('l'), 0);
            return jp_part(s, 3, jp_closed_sound('d'), 0);
        }
        if (*p == 'e' && p[1] == 'a') return jp_part(s, 2, "eQ", 3);
    }
    if (p[0] == 'w' && p[3] == 'd') {
        if (p[1] == 'i' && p[2] == 'l') {
            jp_emit(s, "w", 0);
            jp_emit(s, jp_long_spelling('i'), 2);
            return jp_part(s, 3, jp_closed_sound('l'), 0);
        }
        if (p[1] == 'o' && p[2] == 'o') return jp_part(s, 3, "uQ", 2);
    }
    return 0;
}

static inline int jp_spelling_group(struct jp_sounds *s, char *p)
{
    if (*p == 'c') {
        if (jp_begins(p+1, "omm")) return jp_part(s, 3, "ko", 5);
        if (jp_begins(p+1, "ast")) return jp_part(s, 2, "kya", 2);
    }
    if (*p == 't' && p[1] == 'u' && p[2] == 'a') return jp_part(s, 2, "chu", 2);
    /* Silent b before t. A short e closes the syllable, whereas the
     * diphthong leaves t to start the next syllable. */
    if (*p == 'e' && p[1] == 'b' && p[2] == 't') {
        jp_emit(s, "eQ", 2);
        return jp_part(s, 3, jp_closed_sound('t'), 0);
    }
    if (*p == 'o' && jp_begins(p+1, "ubt")) return jp_part(s, 3, "au", 5);
    /* Short ea before a voiced s or th. Preserve the final consonant
     * for the next syllable. */
    int lead = *p == 'e' && p[1] == 'a' ? 2 : 0;
    if (jp_begins(p+lead, "sant")) {
        if (lead) jp_emit(s, "e", 3);
        return jp_part(s, lead+3, "zaN", lead ? 0 : 3);
    }
    if (lead) {
        if (jp_begins(p+2, "ther")) return jp_part(s, 4, "ez", 2);
        if (jp_begins(p+2, "lth")) {
            jp_emit(s, "e", 2);
            return jp_part(s, 3, jp_closed_sound('l'), 0);
        }
    }
    if (p[2] == 'd' || (*p == 'w' && p[3] == 'd')) {
        int used = jp_before_d(s, p);
        if (used) return used;
    }
    if (*p == 'm' && p[1] == 'b' && p[2] == 'l') {
        p[2] = 'r';
        jp_emit(s, jp_closed_sound('n'), 0);
        return jp_part(s, 2, jp_closed_sound('b'), 0);
    }
    if (*p == 'w') {
        /* Round a in a closed wa- syllable. */
        if (p[1] == 'a' && jp_among(p[2], "rn") && jp_checked(p[3])) {
            if (p[2] == 'r') return jp_part(s, 3, "wo-", 2);
            return jp_part(s, 3, "woN", 2);
        }
        if (p[1] == 'o' && p[2] == 'r' && jp_checked(p[3])) return jp_part(s, 3, "wa-", 2);
        if (p[1] == 'a' && (jp_begins(p+2, "sh") || jp_begins(p+2, "tch"))) {
            jp_emit(s, "woQ", 2);
            if (p[2] == 's') return 2;
            return jp_part(s, 5, "ch", 0);
        }
    }
    if (jp_begins(p, "cup") && jp_checked(p[3])) return jp_up_syllable(s, p[3] == 'p', 1);
    if (jp_begins(p, "you")) return jp_part(s, p[3] == 'r' ? 4 : 3, p[3] == 'r' ? "yua" : "yu-", 2);
    if (jp_begins(p, "ur") && jp_among(p[2], "ey")) {
        if (p[2] == 'e') return jp_part(s, 3, "yua", 5);
        jp_emit(s, "yu", 2);
        return jp_part(s, 3, "ri", 0);
    }
    if (p[1] == 'l' || p[2] == 'l') {
        int used = jp_liquid(s, p);
        if (used) return used;
    }
    if (jp_vowel(*p)) {
        int used = jp_r_vowel(s, p);
        if (!used) used = jp_vowel_cluster(s, p);
        if (used) return used;
        return *p == 'u' ? jp_short_u(s, p) : 0;
    }
    if (*p == 'c' && ((p[1] == 'h' && jp_among(p[2], "rn")) ||
                      (p[1] == 'k' && p[2] == 'n')))
        return jp_part(s, 2, jp_closed_sound('k'), p[1] == 'h' && p[2] == 'n');
    if (*p == 'q' || *p == 'c') return jp_qu_group(s, p);
    if (*p == 's') return jp_s_cluster(s, p);
    if (p[1] == 'u') {
        if (jp_among(*p, "bf") && p[2] == 'l') {
            char full[] = {*p, 'u', 0};
            return jp_part(s, 2, full, 2);
        }
        if ((*p == 'm' && p[2] == 'l' && jp_checked(p[3])) ||
            (*p == 'p' && p[2] == 'b' && jp_checked(p[3])) ||
            (*p == 'r' && p[2] == 'b')) {
            char short_u[] = {*p, 'a', 0};
            return jp_part(s, 2, short_u, 2);
        }
    }
    if (*p == 'y' && jp_among(p[1], "sz") && p[2] == 'e')
        return jp_part(s, 3, "aizu", 2);
    return 0;
}
#endif
