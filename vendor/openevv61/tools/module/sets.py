#!/usr/bin/env python3
"""Read the historical module formats and emit the language link functions.

Word groups and actions have their own generators. Keep the historical
readers available for checking complete migrations from a release checkout.
"""

import hashlib
import importlib.util
import os
import re
import sys

TAIL = r"""
/* Shared language callbacks. Lookup data are immutable across engines. */
void %%(tag)s_set_dict_new(delta_state *d)
{
    d->set_store = EVV_REF(0);
}

void %%(tag)s_set_dict_delete(delta_state *d)
{
    (void)d;
}

void %%(tag)s_act_dict_new(delta_state *d)
{
    d->act_store = EVV_REF(0);
}

void %%(tag)s_act_dict_delete(delta_state *d)
{
    (void)d;
}

void %%(tag)s_link_new(delta_state *d)
{
    d->fence_room = %d;

    d->fence_chars = EVV_REF(malloc(%d));
    d->fence_chars_base = d->fence_chars;
    if (d->fence_chars == 0) { delta_delete(d); return; }
    d->fence_index = EVV_REF(malloc(%d));
    d->fence_index_base = d->fence_index;
    if (d->fence_index == 0) { delta_delete(d); return; }
    d->fence_marks = EVV_REF(malloc(%d));
    d->fence_marks_base = d->fence_marks;
    if (d->fence_marks == 0) { delta_delete(d); return; }

    d->nstmts = %d;
    d->lang_a = %d;
    d->lang_b = %d;
    d->lfnames = EVV_REF(delta_low_copy(lfnames, sizeof lfnames));
    d->nlfnames = %d;
    d->nsets = 0;
    d->sets = EVV_REF(0);
    d->dictfile = EVV_REF(delta_low_copy(dictfile, sizeof dictfile));
    d->nactions = 0;
    d->act_table = EVV_REF(0);
}

void %%(tag)s_link_delete(delta_state *d)
{
    if (d == 0)
        return;
    free(EVV_AT(uint8_t *, d->fence_index_base));
    d->fence_index_base = EVV_REF(0);
    free(EVV_AT(uint8_t *, d->fence_chars_base));
    d->fence_chars_base = EVV_REF(0);
    free(EVV_AT(uint8_t *, d->fence_marks_base));
    d->fence_marks_base = EVV_REF(0);
}
"""

# tools/evv.py says where the tree is, so that no tool counts directories to
# find it. The one thing this line has to know is that the directory above a
# tool's group is tools itself.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from evv import ROOT, sibling

dlk = sibling("module/link")


def installed(o, func, suffix):
    """(slot, name) for each pointer a *_dict_new writes into its array.

    The shape is always the same: fetch the array out of the machine, then
    store the address of one blob into one slot of it.
    """
    section, value = o.symbol[func]
    code = o.section[section]
    fixups = o.reloc[section]
    end = value + len(code)
    out = []
    i = value
    while i < len(code) - 6:
        if code[i] == 0xc7 and code[i + 1] == 0x00:        # movl $x, (%eax)
            slot, at = 0, i + 2
        elif code[i] == 0xc7 and code[i + 1] == 0x40:      # movl $x, d8(%eax)
            slot, at = code[i + 2], i + 3
        elif code[i] == 0xc7 and code[i + 1] == 0x80:      # movl $x, d32(%eax)
            slot = int.from_bytes(code[i + 2:i + 6], "little")
            at = i + 6
        else:
            i += 1
            continue
        who = fixups.get(at)
        if who is None or not who.endswith(suffix):
            i = at + 4
            continue
        out.append((slot // 4, who))
        i = at + 4
    return out


def bytes_as_c(data, per_line=16):
    lines = []
    for i in range(0, len(data), per_line):
        lines.append("    " + ",".join(str(b) for b in data[i:i + per_line]))
    return ",\n".join(lines)


def blob(o, name, size, per_line=16):
    section, value = o.symbol[name]
    size = max(size, 0)
    data = o.section[section][value:value + size]
    if len(data) != size:
        raise ValueError("%s is %d bytes, not %d" % (name, len(data), size))
    return bytes_as_c(data, per_line)


def store(o, tag, suffix, func, out, name):
    """One store: the blob it all lives in, and a pointer per set into it.

    The blob is emitted whole rather than cut into one array per set,
    because that is how the original lies in memory and there is nothing
    to say a set never reads past its own last entry.
    """
    order = installed(o, func, suffix)
    if not order:
        raise ValueError("%s installs nothing" % func)

    section = o.symbol[order[0][1]][0]
    data = o.section[section]

    out.write("\n/* The %s, as they lie. */\n"
              "static const uint8_t %s_store[] = {\n%s\n};\n"
              % (tag, name, bytes_as_c(data)))

    out.write("\n/* Where each one starts in it. */\n"
              "static const uint8_t *const %s_all[] = {\n" % name)
    for slot, who in sorted(order):
        s, v = o.symbol[who]
        if s != section:
            raise ValueError("%s is not in the store" % who)
        out.write("    %s_store + %d,   /* %s */\n"
                  % (name, v, who.lstrip("_")))
    out.write("};\n")
    return order, len(data)

def store_model(o, func, suffix):
    """One store: the blob it all lies in, and where each set starts in it."""
    order = installed(o, func, suffix)
    if not order:
        raise ValueError("%s installs nothing" % func)
    section = o.symbol[order[0][1]][0]
    at = []
    for slot, who in sorted(order):
        s, v = o.symbol[who]
        if s != section:
            raise ValueError("%s is not in the store" % who)
        at.append((slot, who.lstrip("_"), v))
    return {"store": bytes(o.section[section]), "at": at}


def model_of(where):
    """Everything in the file as values, with nothing of the objects left."""
    link = dlk.Coff(os.path.join(where, "link.obj"))
    sets = dlk.Coff(os.path.join(where, "setentry.obj"))
    acts = dlk.Coff(os.path.join(where, "actentry.obj"))

    nsets = link.word(*link.symbol["_vsetdct_glob"])
    nacts = link.word(*link.symbol["_vactdct_glob"])

    def table(name, size):
        section, value = link.symbol[name]
        data = link.section[section][value:value + size]
        if len(data) != size:
            raise ValueError("%s is %d bytes, not %d"
                             % (name, len(data), size))
        return bytes(data)

    lsec, lval = link.symbol["_vlfnames_glob"]
    streams = []
    i = 0
    while True:
        who = link.reloc[lsec].get(lval + i * 4)
        if who is None:
            break
        streams.append(link.string(who))
        i += 1
    dsec, dval = link.symbol["_vdictfile_glob"]

    return {
        "set_table": table("_vsetdtbl_glob", nsets * 0x24),
        "act_table": table("_vactdtbl_glob", nacts * 0x28),
        "sets": store_model(sets, "_set_dict_new", "_setentries"),
        "acts": store_model(acts, "_act_dict_new", "_actentries"),
        "streams": streams,
        "dictfile": link.string(link.reloc[dsec][dval]),
    }


# What every language IBM shipped allocates for its fences and its tables:
# ten statement types, room for 574 sets and 29 actions. A language lifted
# from 6.1 says its own, which tools/module/lift61.py reads out of its
# link_new, and a `link' line in the text carries them.
LINK = {"fence_room": 0x19, "chars": 10, "index": 10, "marks": 11,
        "statements": 10, "set_room": 0x50b8, "act_room": 0x488}
LINK_ORDER = ("fence_room", "chars", "index", "marks", "statements",
              "set_room", "act_room")


# The grammar still uses the same slot numbers for every other dictionary.
# English spells in the language adapter. The other modules dispatch the
# character field in reloq61_spelling.h, separately from ordinary words.
CHARACTER_ACTIONS = {
    "enus61": ("eng", 20), "engb61": ("eng", 20),
    "dede61": ("ger", 12), "fifi": ("fin", 4),
    "eses61": ("span", 2), "esmx61": ("span", 2),
    "frfr61": ("fren", 3), "frca61": ("fren", 3),
    "itit61": ("ital", 8), "ptbr": ("por", 3),
    "kokr61": ("kor", 0), "zhcn61": ("chi", 1), "zhtw61": ("chi", 1),
}


def without_characters(m, tag):
    """Keep retired character actions out of regenerated modules and text."""
    if tag not in CHARACTER_ACTIONS:
        return m
    prefix, expected = CHARACTER_ACTIONS[tag]
    entries = m["acts"]["at"]
    found = [(slot, off) for slot, name, off in entries
             if name == f"{prefix}_char_name_actentries"]
    if not found:
        return m
    (slot, first), = found
    store = m["acts"]["store"]
    end = min((n for _, _, n in entries if n > first), default=len(store))
    table = m["act_table"]
    if (slot != expected or len(table) != 40 * len(entries) or
            not 0 <= first < end <= len(store) or
            any(i != slot and off == first for i, _, off in entries)):
        raise ValueError(f"{tag}: inconsistent character action range")
    # Keep all other action IDs stable. A vacant descriptor has no keys.
    positions = [(i, "vacant", 0) if i == slot else
                 (i, name, off if off < first else off - (end - first))
                 for i, name, off in entries]
    return dict(m, acts=dict(at=positions, store=store[:first] + store[end:]),
                act_table=table[:40*slot] + bytes(40) + table[40*(slot+1):])


def without_lead(m, tag):
    """Retire the two following-word tests replaced by the English lead rule."""
    if tag not in ("enus61", "engb61"):
        return m
    entries = m["sets"]["at"]
    names = ("leading_words_setentries", "Pb_words_setentries")
    old = [(i, name, off) for i, name, off in entries if name in names]
    if not old:
        return m
    table = m["set_table"]
    store = m["sets"]["store"]
    if ([(i, name) for i, name, _ in old] != [(201, names[0]), (202, names[1])] or
            len(table) != 36 * len(entries)):
        raise ValueError(f"{tag}: unexpected lead set layout")
    first, second = old[0][2], old[1][2]
    end = min((n for _, _, n in entries if n > second), default=len(store))
    if (not 0 <= first < second < end <= len(store) or
            any(first <= off < end and i not in (201, 202) for i, _, off in entries)):
        raise ValueError(f"{tag}: overlapping lead sets")
    for slot, begin, stop in ((201, first, second), (202, second, end)):
        size = int.from_bytes(table[36*slot+16:36*slot+20], "little")
        if not size or not 0 <= stop - begin - size < 16 or store[begin+size-1]:
            raise ValueError(f"{tag}: invalid lead set boundaries")
    positions = [(i, "vacant", 0) if i in (201, 202) else
                 (i, name, off if off < first else off - (end - first))
                 for i, name, off in entries]
    return dict(m, sets=dict(at=positions, store=store[:first] + store[end:]),
                set_table=table[:36*201] + bytes(72) + table[36*203:])


# Calendar requests keep their slot numbers. The text grammar now
# supplies the word, and the calendar rule checks the spelling.
CALENDAR_SLOTS = {
    "enus61": (394, 395, 396), "engb61": (395, 396, 397),
    "frfr61": (58, 59, 165), "frca61": (58, 59, 165),
    "eses61": (46,), "esmx61": (46,), "dede61": (33, 114, 115),
    "itit61": (16, 17, 20), "ptbr": (53,), "fifi": (97,),
}


def without_calendar(m, tag):
    slots = CALENDAR_SLOTS.get(tag)
    if not slots:
        return m
    entries = m["sets"]["at"]
    table, store = m["set_table"], m["sets"]["store"]
    if len(table) != 36 * len(entries) or max(slots) >= len(entries):
        raise ValueError(f"{tag}: unexpected calendar layout")
    if all(entries[i] == (i, "vacant", 0) and not any(table[36*i:36*i+36]) for i in slots):
        return m
    cuts = []
    for i in slots:
        number, name, begin = entries[i]
        end = min((n for _, _, n in entries if n > begin), default=len(store))
        record = table[36*i:36*i+36]
        size = int.from_bytes(record[16:20], "little")
        if (number != i or record[8] != 1 or
                not name.endswith(("months_setentries", "months_unprocessed_setentries",
                                   "days_of_the_week_setentries", "days_expr_setentries")) or
                not 0 <= begin < end <= len(store) or not size or
                not 0 <= end - begin - size < 16 or any(store[begin+size-1:end]) or
                any(j != i and off == begin for j, _, off in entries)):
            raise ValueError(f"{tag}: unexpected calendar set {i}")
        cuts.append((begin, end))
        table = table[:36*i] + bytes(36) + table[36*i+36:]
    positions = [(i, "vacant", 0) if i in slots else
                 (i, name, off - sum(b-a for a, b in cuts if b <= off))
                 for i, name, off in entries]
    for begin, end in sorted(cuts, reverse=True):
        store = store[:begin] + store[end:]
    return dict(m, sets=dict(at=positions, store=store), set_table=table)


# Names and positions both matter. The language bindings in
# reloq61_numerals.h check the positions, while regenerating a module
# must also check that the corresponding rule has not been reordered.
NUMBER_SETS = {
    "dede61": {48: "ger_cardinal_numbers_to_zwoelf", 49: "ger_multiples_of_ten",
               50: "not_ger_numbers", 51: "ger_ordinal_numbers_to_zwoelf"},
    "enus61": {207: "ordinals", 293: "numbers"},
    "eses61": {69: "ordinal_quants", 72: "no_morph_numbers", 73: "morph_numbers"},
    "frfr61": {158: "fren_second_number", 159: "fren_numbers", 160: "fren_single_digits"},
    "fifi": {21: "nominative_cardinals", 22: "partitive_cardinals",
             23: "illative_cardinals", 24: "cardinal_stems"},
    "itit61": {133: "ital_number_set", 134: "ital_irreg_ordinals"},
    "ptbr": {26: "cardinal_nums", 27: "ordinal_nums"},
}
for dialect, shared in (("engb61", "enus61"), ("frca61", "frfr61"), ("esmx61", "eses61")):
    NUMBER_SETS[dialect] = NUMBER_SETS[shared]
NUMERIC_ACTIONS = {
    "fifi": {6: "fin_digits", 7: "fin_symbols"},
    "itit61": {5: "ital_numbers"},
}


ENGLISH_STRESS_SETS = {
    tag: {start + offset: "noun_verb_" + pattern
          for offset, pattern in enumerate(("12", "10", "01", "21", "100"))}
    for tag, start in (("enus61", 454), ("engb61", 455))
}


# Shared English phrase roles, in the same positions in both dialects.
# Check the name in addition to the slot before vacating any descriptor.
ENGLISH_PHRASE_SETS = {
    248: "stress1_prepositions", 249: "stress0_prepositions", 250: "foreign_prepositions",
    251: "preps_or_conjs", 252: "subord_conjs", 253: "wh_words", 254: "refl_pronouns",
    256: "quantifiers", 291: "record_words", 294: "phr_final_1stress_words",
    295: "phr_final_0stress_words", 296: "phr_final_nonreduced_words", 297: "phr_final_str_preps",
    306: "post_do1_words", 307: "pre_finaldo1_words", 313: "short_verbs",
    314: "phr_final_short_verbs", 315: "short_verbs_before_funct", 316: "short_verbs_after_to",
    317: "short_verbs_before_of", 318: "short_verbs_before_prep",
}


def without_word_blocks(m, tag, names, actions=False):
    """Retire only complete, named blocks and preserve slot numbers."""
    if not names:
        return m
    section, key, width, suffix = (("acts", "act_table", 40, "_actentries") if actions else
                                   ("sets", "set_table", 36, "_setentries"))
    entries, data = m[section]["at"], m[section]["store"]
    table = m[key]
    if len(table) != width * len(entries) or max(names) >= len(entries):
        raise ValueError(f"{tag}: unexpected {section} layout")
    if all(entries[i] == (i, "vacant", 0) and not any(table[i*width:(i+1)*width])
           for i in names):
        return m
    offsets = {off for _, _, off in entries}
    cuts = []
    for i, label in names.items():
        slot, name, start = entries[i]
        end = min((n for n in offsets if n > start), default=len(data))
        record = table[i*width:(i+1)*width]
        if (slot != i or name != label + suffix or record[8] != 1 or
                not 0 <= start < end <= len(data) or
                any(j != i and off == start and (not actions or other != "vacant")
                    for j, other, off in entries)):
            raise ValueError(f"{tag}: unexpected {section} record {i}")
        count = int.from_bytes(record[12:16], "little")
        if actions:
            # Each key has a 16-bit index followed in the payload by
            # its terminator, two endpoints and a case number.
            stop = start + 2 * count
            for j in range(count):
                off = int.from_bytes(data[start+2*j:start+2*j+2], "little")
                pos = start + 2 * count + off
                nul = data.find(b"\0", pos, end)
                if nul <= pos or nul + 5 > end:
                    raise ValueError(f"{tag}: truncated word action {i}")
                left, right = data[nul+1:nul+3]
                if label in ("compounds", "fin_compounds", "ger_compounds"):
                    if not (0 < left < nul - pos and right == 255 and
                            data[nul+3:nul+5] == bytes((1, 0))):
                        raise ValueError(f"{tag}: invalid compound split")
                elif label in ("ger_pseudo_morphs", "ger_homog_words"):
                    if not (0 < left < nul - pos and right == 255):
                        raise ValueError(f"{tag}: invalid stem split")
                elif left != 255 or right != 255:
                    raise ValueError(f"{tag}: malformed word action {i}")
                stop = max(stop, nul + 5)
        else:
            stop = start + int.from_bytes(record[16:20], "little")
            if stop <= start or stop > end or data[stop-1] or data.count(b"\0", start, stop) != count:
                raise ValueError(f"{tag}: malformed word set {i}")
        if not count or not 0 <= end-stop < 16 or any(data[stop:end]):
            raise ValueError(f"{tag}: unexpected {section} boundary {i}")
        cuts.append((start, end))
        table = table[:width*i] + bytes(width) + table[width*(i+1):]
    at = [(i, "vacant", 0) if i in names else
          (i, name, off - sum(b-a for a, b in cuts if b <= off))
          for i, name, off in entries]
    for start, end in sorted(cuts, reverse=True):
        data = data[:start] + data[end:]
    if actions and not data:
        if any(table):
            raise ValueError(f"{tag}: empty store with active word descriptors")
        data = bytes(1)  # also accept the dev60 vacant-store convention
    return {**m, section: dict(at=at, store=data), key: table}


def without_numerals(m, tag, actions=False):
    names = (NUMERIC_ACTIONS if actions else NUMBER_SETS).get(tag)
    return without_word_blocks(m, tag, names, actions)


KOREAN_PARTICLES = {
    12: "ending_aux", 13: "particle_aux_topic", 14: "particle_aux",
    15: "particle_case_gen", 16: "particle_case_accu", 17: "particle_case_nom",
    18: "particle_case_adv", 19: "particle_case_voc", 20: "particle_case_conj",
    21: "particle_case_quote", 37: "kor_particle_only_after_vowel",
    38: "kor_particle_only_after_coda", 39: "ending_a", 43: "ending_nom",
    44: "particle_aux_ip", 45: "kor_wh_words",
}

MANDARIN_WORDS = ("chi_wh_quest_words", "chi_no_funct_shorten", "chi_acronyms",
                  "not_chi_acronym", "accent1_2syllC", "accent2_3syll", "Tone3BecomeTone0")


def without_mandarin_words(m, tag):
    # All seven requests now go directly to the shared Mandarin rules.
    # Preserve the indices and one addressable byte for the installer.
    vacant = [(i, "vacant", 0) for i in range(len(MANDARIN_WORDS))]
    empty = dict(at=vacant, store=bytes(1))
    table = m["set_table"]
    if m["sets"] == empty and table == bytes(36 * len(vacant)):
        return m
    offsets = (0, 8, 16, 155, 176, 224, 608)
    names = [(i, name + "_setentries", offsets[i]) for i, name in enumerate(MANDARIN_WORDS)]
    data = m["sets"]["store"]
    if len(table) != 36 * len(names) or m["sets"]["at"] != names or len(data) != 744:
        raise ValueError(f"{tag}: unexpected Mandarin word layout")
    for i, count in enumerate((1, 1, 36, 1, 4, 29, 15)):
        row = table[i*36:(i+1)*36]
        size = int.from_bytes(row[16:20], "little")
        if (row[8] != 1 or int.from_bytes(row[12:16], "little") != count or
                size != (8, 8, 139, 8, 42, 379, 136)[i]):
            raise ValueError(f"{tag}: unexpected Mandarin word descriptor {i}")
        start = offsets[i]
        end = offsets[i+1] if i+1 < len(offsets) else len(data)
        # Slot 5 includes twelve extra bytes copied from the following
        # group. The old search cannot reach them. Check the overlap
        # explicitly rather than treating them as two additional keys.
        padding = start + size
        if i == 5:
            if data[start+size-12:start+size] != data[end:end+12]:
                raise ValueError(f"{tag}: unexpected middle-accent overlap")
            size -= 12
        if data[start+size-1] or data.count(b"\0", start, start+size) != count or any(data[padding:end]):
            raise ValueError(f"{tag}: unexpected Mandarin word span {i}")
    return dict(m, set_table=bytes(len(table)), sets=empty)


def remaining_sets(m, tag):
    m = without_numerals(without_calendar(without_lead(m, tag), tag), tag)
    m = without_word_blocks(m, tag, ENGLISH_STRESS_SETS.get(tag))
    if tag in ("enus61", "engb61"):
        m = without_word_blocks(m, tag, ENGLISH_PHRASE_SETS)
    if tag == "kokr61":
        m = without_word_blocks(m, tag, KOREAN_PARTICLES)
    if tag in ("zhcn61", "zhtw61"):
        m = without_mandarin_words(m, tag)
    return m


# English root requests after slot 23 are dialect-specific. Korean
# slot 0 and English slot 20 were already retired by without_characters.
ENGLISH_WORD_ACTIONS = {
    0: "noun_cmpnd1", 1: "noun_cmpnd2", 2: "eng_gramm_cat_dict",
    3: "eng_gramm_cat_disambig_dict", 4: "homog_roots", 5: "eng_homog_words",
    6: "compounds", 7: "nonlex_prefixes", 8: "lex_prefixes", 9: "clitics",
    10: "suffixes", 11: "pnames", 12: "places", 13: "roots1a", 14: "roots1b",
    15: "roots2", 16: "roots3", 17: "roots4", 18: "roots5", 19: "eng_abbr",
    21: "eng_tok_dict", 22: "eng_months", 23: "eng_words",
}
KOREAN_WORD_ACTIONS = {
    1: "lookup_kor_ending_a", 2: "handle_kor_preending", 3: "is_kor_modal",
    4: "kor_words_no_insert_l_bef_y", 5: "kor_words_to_insert_l_bef_i",
    6: "kor_words_no_insert_n_bef_y", 7: "kor_words_to_insert_n_bef_i",
    8: "kor_words_to_lateralize", 9: "kor_words_not_to_palatalize",
    10: "kor_words_not_to_resyllabify", 11: "kor_words_to_neutralize",
    12: "kor_words_to_tensify", 13: "is_kor_idiomatic_exp", 14: "words_that_makes_inton_phr",
    15: "mark_kor_bound_nouns", 16: "kor_roots", 17: "kor_words",
    18: "kor_pnames", 19: "kor_places",
}


# Names are used only to identify and check the historical blocks.
SPANISH_ACTIONS = {
    0: "span_funct_dict", 1: "span_abbr", 3: "span_tok_dict", 4: "span_words",
    5: "word_category_dictionary",
}
FRENCH_ACTIONS = {
    0: "fren_gramm_cat_dict", 1: "fren_gramm_cat_disambig_dict", 2: "fren_abbr",
    4: "fren_tok_dict", 5: "fren_words", 6: "fren_roots", 7: "fren_homog_words",
    8: "fren_homog_roots", 9: "fren_pnames",
}
MANDARIN_ACTIONS = {
    0: "chi_abbr", 2: "chi_tok_dict", 3: "chi_words",
}
OTHER_WORD_ACTIONS = {
    "enus61": {24: "GAroots"},
    "engb61": {24: "UKroots1", 25: "UKroots2", 26: "UK_except_stress"},
    "eses61": SPANISH_ACTIONS, "esmx61": SPANISH_ACTIONS,
    "frfr61": FRENCH_ACTIONS,
    "frca61": {**FRENCH_ACTIONS, 10: "canfren_roots", 11: "canfren_words"},
    "zhcn61": MANDARIN_ACTIONS, "zhtw61": MANDARIN_ACTIONS,
    "dede61": {
        0: "ger_gramm_cat_dict", 1: "ger_particles", 2: "ger_prefixes", 3: "ger_inflections",
        4: "ger_suffixes", 5: "ger_compounds", 6: "ger_roots", 7: "ger_homog_roots",
        8: "ger_pseudo_morphs", 9: "ger_homog_words", 10: "ger_abbr", 11: "ger_compound_abbr",
        13: "ger_tok_dict", 14: "ger_words",
    },
    "fifi": {
        0: "fin_gramm_cat_dict", 1: "fin_compounds", 2: "fin_roots", 3: "fin_abbr",
        5: "fin_tok_dict",
    },
    "itit61": {
        0: "ital_funct_words", 1: "ital_roots", 2: "proclitics", 3: "prod_prefixes",
        4: "assign_enclitic_pronun", 6: "assign_homogr_stress", 7: "ital_abbr",
        9: "ital_tok_dict", 10: "ital_words", 11: "assign_homogr_E_e",
        12: "assign_homogr_c_o",
    },
    "ptbr": {
        0: "por_gramm_cat_dict", 1: "por_roots", 2: "suffixes", 4: "por_abbr",
        5: "por_tok_dict", 6: "por_words",
    },
}


def native_actions(m, tag):
    """Validate all historical requests before dropping the entire store."""
    if not m["acts"]["at"]:
        if m["acts"]["store"] or m["act_table"]:
            raise ValueError(f"{tag}: unexpected dictionary without slots")
        return m
    m = without_numerals(without_characters(m, tag), tag, actions=True)
    if tag in ("enus61", "engb61"):
        m = without_word_blocks(m, tag, ENGLISH_WORD_ACTIONS, actions=True)
    if tag == "kokr61":
        m = without_word_blocks(m, tag, KOREAN_WORD_ACTIONS, actions=True)
    m = without_word_blocks(m, tag, OTHER_WORD_ACTIONS.get(tag), actions=True)
    slots = m["acts"]["at"]
    if (m["acts"]["store"] != bytes(1) or m["act_table"] != bytes(40 * len(slots)) or
            any(row != (i, "vacant", 0) for i, row in enumerate(slots))):
        raise ValueError(f"{tag}: unhandled word actions")
    out = dict(m, act_table=b"", acts=dict(at=[], store=b""))
    if "link" in m:
        out["link"] = dict(m["link"], act_room=0)
    return out


# Test-only identity of the complete membership tables still present in
# dev61. Reject an unknown legacy table instead of silently discarding
# edits when regenerating from a historical source or a text export.
LEGACY_GROUPS = {
    "dede61": "a800248dd315862a72b95c94d6a489e1e3be4522431789b3c0a6bc03fb2cefe7",
    "engb61": "a0bf5b28244735506c521f5aded73c6d6ecf65fa10cd02b0ea18f68ab960628a",
    "enus61": "b2f9ae2bc25078198fa75f6a08a4be429c844b1c5b7417723f0304acb885bffd",
    "eses61": "26919f893986783fbaaeda7d5b0e902b0175c9d3bf323f6c9aaa924849dbd807",
    "esmx61": "26919f893986783fbaaeda7d5b0e902b0175c9d3bf323f6c9aaa924849dbd807",
    "fifi": "6ca811630b6dedd18957d5bc76ce02063f397553a0f6b08f16d0fb1b016934b5",
    "frca61": "55478f73f435954722f8d3731a79d4b963c7fa8f0b725dbf7d9eaa34e07cf831",
    "frfr61": "3a4d0d7fdb6b9ea318a94150c95946ecf609fe591dbff7a0e9d7bae4662d8b5d",
    "itit61": "ff54ce58041cea1416cc2b99a5bc1da477d2cb929310711efbfb2efa2a398df1",
    "kokr61": "ab1aa81cb7b1b2b8f5fe4e681d08f233679eb10bc3bd0aea5704b58d1c971306",
    "ptbr": "869ae8e7546745b4bb2845dd83f8e8e636b771eea55f91070d755f50c790b235",
    "zhcn61": "a786597e051d632584b808ab3931dfd7ef59b3cf0920dc11cf0aa4e3c0751717",
    "zhtw61": "a786597e051d632584b808ab3931dfd7ef59b3cf0920dc11cf0aa4e3c0751717",
}


def native_sets(m, tag):
    if not m["sets"]["at"]:
        if m["sets"]["store"] or m["set_table"]:
            raise ValueError(f"{tag}: unexpected set data without slots")
        return m
    m = remaining_sets(m, tag)
    source = m["set_table"] + m["sets"]["store"] + repr(m["sets"]["at"]).encode("ascii")
    if hashlib.sha256(source).hexdigest() != LEGACY_GROUPS.get(tag):
        raise ValueError(f"{tag}: unrecognized legacy word groups")
    out = dict(m, set_table=b"", sets=dict(at=[], store=b""))
    if "link" in m:
        out["link"] = dict(m["link"], set_room=0)
    return out


def emit(m, out_c, tag):
    """One writer, whether the model came out of the objects or out of text."""
    m = native_sets(native_actions(m, tag), tag)

    with open(out_c, "w", encoding="utf-8") as f:
        f.write("/* Generated by tools/module/sets.py. Do not edit.\n"
                "   See data/word-actions and data/word-groups for the word sources. */\n"
                "\n#include <stdlib.h>\n"
                "\n#include \"delta.h\"\n"
                "#include \"delta_rules_c.h\"\n")

        f.write("\n/* The streams the language can open by name, and the\n"
                "   dictionary it looks its words up in. */\n"
                "static const char *const lfnames[] = {\n")
        for n in m["streams"]:
            f.write("    %s,\n" % dlk.c_string(n))
        f.write("};\n\nstatic const char dictfile[] = %s;\n"
                % dlk.c_string(m["dictfile"]))

        # The names in the tail carry the language, because a program may
        # have more than one module in it; the numbers above are put in
        # first, so this is a second pass rather than another placeholder.
        k = dict(LINK, **m.get("link", {}))
        f.write((TAIL % (k["fence_room"], k["chars"], k["index"], k["marks"],
                         k["statements"], 1, 2, len(m["streams"])))
                % {"tag": tag})

    return 0, 0


# ---- the model back out of the C ---------------------------------------
#
# Not out of the objects, which is the one thing this file must not be lifted
# from again: the dictionary's three arrays in it are laid down by
# tools/module/dict.py out of the words, so IBM's objects hold what the
# dictionary said before anything was added to it. The C in the tree is what
# the language is, so that is what the text is written from, and the text and
# the C then say the same thing whatever has been edited.


def numbers(s, name):
    m = re.search(r"static const uint8_t %s\[\] = \{(.*?)\};" % name, s,
                  re.S)
    if m is None:
        raise SystemExit("module/sets: no %s in there" % name)
    return bytes(int(x) for x in m.group(1).replace("\n", "").split(",")
                 if x.strip())


def from_c_string(text):
    out = []
    i = 0
    while i < len(text):
        if text[i] == "\\":
            nxt = text[i + 1]
            if nxt == "\\" or nxt == '"':
                out.append(nxt)
                i += 2
            else:
                out.append(chr(int(text[i + 1:i + 4], 8)))
                i += 4
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def model_from_c(path):
    s = open(path, encoding="utf-8").read()
    m = {"set_table": b"", "act_table": b"",
         "acts": {"store": b"", "at": []}, "sets": {"store": b"", "at": []}}
    tables = []
    packed = "setent_store" in s
    if packed:
        m["set_table"] = numbers(s, "set_table")
        m["sets"]["store"] = numbers(s, "setent_store")
        tables.append(("sets", "setent"))
    elif ("d->nsets = 0;" not in s or "setent_all" in s or "set_table[]" in s):
        raise ValueError(f"{path}: incomplete set table")
    legacy = "actent_store" in s
    if legacy:
        m["act_table"] = numbers(s, "act_table")
        m["acts"]["store"] = numbers(s, "actent_store")
        tables.append(("acts", "actent"))
    elif ("d->nactions = 0;" not in s or "actent_all" in s or "act_table[]" in s):
        raise ValueError(f"{path}: incomplete word table")
    for which, name in tables:
        body = re.search(r"static const uint8_t \*const %s_all\[\] = \{"
                         r"(.*?)\};" % name, s, re.S)
        if body is None:
            raise SystemExit("module/sets: no %s_all in there" % name)
        found = re.findall(r"%s_store \+ (\d+),\s*/\* (\S+) \*/"
                           % name, body.group(1))
        for slot, (off, who) in enumerate(found):
            m[which]["at"].append((slot, who, int(off)))
    lf = re.search(r"static const char \*const lfnames\[\] = \{(.*?)\};",
                   s, re.S)
    m["streams"] = [from_c_string(x)
                    for x in re.findall(r'"((?:[^"\\]|\\.)*)"', lf.group(1))]
    df = re.search(r'static const char dictfile\[\] = "((?:[^"\\]|\\.)*)";',
                   s)
    m["dictfile"] = from_c_string(df.group(1))
    found = [re.search(pat, s) for pat in (
        r"d->fence_room = (\d+);", r"d->fence_chars = EVV_REF\(malloc\((\d+)",
        r"d->fence_index = EVV_REF\(malloc\((\d+)",
        r"d->fence_marks = EVV_REF\(malloc\((\d+)", r"d->nstmts = (\d+);",
        r"d->sets = EVV_REF\(malloc\((\d+)",
        r"d->act_table = EVV_REF\(malloc\((\d+)")]
    required = found if legacy else found[:-1] if packed else found[:-2]
    if all(required):
        m["link"] = {"act_room": 0, "set_room": 0, **dict(zip(LINK_ORDER, (int(x.group(1)) for x in required)))}
    return m


# ---- the same sets as text ---------------------------------------------
#
# The contents of a set are bytes and nothing else -- one entry after another,
# a key and what the rules do with it -- so as text they are bytes too, at
# thirty-two to a line. What the text adds over the C is that the structure is
# separated from the contents: which sets there are, where each one starts, and
# which streams the language can open, each on a line of its own.
#
# Native words come from the separate ReLoq word sources.

HEAD = """# The language links of %(tag)s.
#
# `table' is what each one is -- how many entries, how wide, where in its blob
# to start -- and `store' is the blob, both as bytes at thirty-two to a line.
# `at' says where a set begins in the store: the slot the language installs it
# in, the name the original's compiler gave it, and how far in it lies.
#
# `stream' is a stream the language can open by name, in order, and
# `dictionary' the file it looks its words up in. `link', where there is one,
# is what the language allocates when a machine is made, if it is not what
# every language IBM shipped allocates: the fence room, the three fence
# arrays, how many statement types, and the bytes of room for the set and
# action tables. Both widths are zero for the native word lookup.
#
# Written by tools/module/sets.py. See data/word-groups and data/word-actions.
"""


def hexes(word, data, out):
    for i in range(0, len(data), 32):
        out.append("%s %s" % (word, " ".join("%02x" % b
                                             for b in data[i:i + 32])))


def write_text(m, path, tag):
    m = native_sets(native_actions(m, tag), tag)
    out = [HEAD % {"tag": tag}, ""]
    if m.get("link") and dict(LINK, **m["link"]) != LINK:
        k = dict(LINK, **m["link"])
        out.append("link %s" % " ".join(str(k[n]) for n in LINK_ORDER))
    for n in m["streams"]:
        out.append("stream %s" % n)
    out.append("dictionary %s" % m["dictfile"])
    for which, word in (("sets", "set"), ("acts", "action")):
        out.append("")
        hexes("table %s" % word,
              m["set_table" if which == "sets" else "act_table"], out)
        out.append("")
        for slot, who, off in m[which]["at"]:
            out.append("at %s %d %s %d" % (word, slot, who, off))
        out.append("")
        hexes("store %s" % word, m[which]["store"], out)
    open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")
    return len(m["sets"]["at"]), len(m["acts"]["at"])


def read_text(path):
    m = {"set_table": b"", "act_table": b"", "streams": [], "dictfile": None,
         "sets": {"store": b"", "at": []}, "acts": {"store": b"", "at": []}}
    which = {"set": "sets", "action": "acts"}
    for n, raw in enumerate(open(path, encoding="utf-8"), 1):
        line = raw.split("#")[0].strip()
        if not line:
            continue
        w = line.split()
        where = "%s line %d" % (os.path.basename(path), n)
        if w[0] == "link":
            if len(w) != len(LINK_ORDER) + 1:
                raise SystemExit("%s: a link line says %s" % (
                    where, ", ".join(LINK_ORDER)))
            m["link"] = dict(zip(LINK_ORDER, (int(x) for x in w[1:])))
        elif w[0] == "stream":
            m["streams"].append(" ".join(w[1:]))
        elif w[0] == "dictionary":
            m["dictfile"] = " ".join(w[1:])
        elif w[0] in ("table", "store", "at"):
            if w[1] not in which:
                raise SystemExit("%s: %r is neither the sets nor the actions"
                                 % (where, w[1]))
            one = which[w[1]]
            if w[0] == "table":
                key = "set_table" if one == "sets" else "act_table"
                m[key] += bytes(int(x, 16) for x in w[2:])
            elif w[0] == "store":
                m[one]["store"] += bytes(int(x, 16) for x in w[2:])
            else:
                m[one]["at"].append((int(w[2]), w[3], int(w[4])))
        else:
            raise SystemExit("%s: no line called %r" % (where, w[0]))
    if m["dictfile"] is None:
        raise SystemExit("the text names no dictionary")
    return m


def text_path(tag):
    return os.path.join(ROOT, "lang", tag, "%s.sets" % tag)


def out_path(tag):
    return os.path.join(ROOT, "lang", tag, "delta_sets_%s.c" % tag)


def dump(tag, where=None):
    m = model_of(where) if where else model_from_c(out_path(tag))
    nsets, nacts = write_text(m, text_path(tag), tag)
    print("%d sets and %d actions, %d and %d bytes of entries, in %s"
          % (nsets, nacts, len(m["sets"]["store"]), len(m["acts"]["store"]),
             os.path.relpath(text_path(tag), ROOT)))
    return True


def regenerate(tag, write=False):
    import tempfile
    m = read_text(text_path(tag))
    if write:
        emit(m, out_path(tag), tag)
        print("%s written" % os.path.relpath(out_path(tag), ROOT))
        return True
    with tempfile.TemporaryDirectory() as tmp:
        made = os.path.join(tmp, "sets.c")
        emit(m, made, tag)
        got = open(made, "rb").read()
    want = open(out_path(tag), "rb").read()
    if got == want:
        print("%s: %d bytes, the same as the tree's"
              % (os.path.basename(out_path(tag)), len(got)))
        return True
    print("%s differs: %d bytes against %d"
          % (os.path.basename(out_path(tag)), len(got), len(want)))
    a, b = got.split(b"\n"), want.split(b"\n")
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            print("  first line that differs is %d" % (i + 1))
            print("  made: %s" % a[i][:70])
            print("  tree: %s" % b[i][:70])
            break
    return False


def main(argv=()):
    # As in tools/module/link.py: the objects' directory names the language, and
    # the written file is named for it. No arguments means US English.
    tag = argv[0] if argv else "enus"
    where = argv[1] if len(argv) > 1 else os.path.join(ROOT, "analysis", tag)
    out_c = out_path(tag)
    os.makedirs(os.path.dirname(out_c), exist_ok=True)

    m = model_of(where)
    nsets, nacts = emit(m, out_c, tag)

    print("sets: %d, %d bytes of entries"
          % (len(m["sets"]["at"]), len(m["sets"]["store"])))
    print("actions: %d, %d bytes of entries"
          % (len(m["acts"]["at"]), len(m["acts"]["store"])))
    print("tables: %d and %d bytes" % (nsets * 0x24, nacts * 0x28))
    print("written to %s" % os.path.relpath(out_c, ROOT))
    return 0


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "dump":
        sys.exit(0 if dump(*sys.argv[2:]) else 1)
    if len(sys.argv) == 3 and sys.argv[1] == "regenerate":
        sys.exit(0 if regenerate(sys.argv[2]) else 1)
    if len(sys.argv) == 3 and sys.argv[1] == "write":
        sys.exit(0 if regenerate(sys.argv[2], write=True) else 1)
    sys.exit(main(sys.argv[1:]))
