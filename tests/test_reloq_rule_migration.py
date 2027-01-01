"""Keep the migrated rule bindings stable when generated files are refreshed."""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / "vendor" / "openevv61"
spec = importlib.util.spec_from_file_location(
    "scalar_rules", PROVIDER / "tools/rules/scalar_rules.py"
)
scalar_rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scalar_rules)

TAGS = ("engb61", "eses61", "esmx61", "fifi", "frca61", "frfr61",
        "itit61", "jajp61", "ptbr", "zhcn61", "kokr61")
MATH_TAGS = ("dede61", "enus61", *TAGS)
CASES = [(tag, "set_min_token_vals") for tag in TAGS] + [
    ("zhcn61", "set_chi_min_syll_vals"),
    ("kokr61", "set_kor_min_token_vals"),
]


class AuthoredRuleBindings(unittest.TestCase):
    def test_host_and_provider_share_pitch_records(self):
        def declarations(root):
            text = (root / "include/reloq61.h").read_text(encoding="utf-8")
            section = text[text.index("struct reloq61_accent {"):text.index("struct reloq61_request {")]
            return re.sub(r"/\*.*?\*/", "", section, flags=re.S).split()

        self.assertEqual(declarations(ROOT), declarations(PROVIDER))

    def test_german_computer_term_sources(self):
        source = (PROVIDER / "lang/dede61/computer_terms_dede61.inc").read_text(
            encoding="ascii")
        terms = re.findall(r'^\s*GERMAN_TERM\("([^"]+)", "([^"]+)"\),$', source, re.M)
        keys = [key for key, _ in terms]
        self.assertEqual(len(keys), 52)
        self.assertEqual(keys, sorted(set(keys)))
        self.assertTrue(all(key.isalpha() and key.islower() and 3 <= len(key) <= 13 for key in keys))
        self.assertTrue({"read", "live"}.isdisjoint(keys))
        snapshot = (ROOT / "data/community/DEURoot.dic").read_text(
            encoding="cp1252").splitlines()
        for key, reading in terms:
            self.assertIn(f"{key}\t{reading}", snapshot)

    def test_german_compound_members_are_unique_and_sorted_by_byte(self):
        for kind in ("heads", "modifiers"):
            source = (PROVIDER / "lang/dede61" / f"reloq_german_computer_{kind}.inc").read_text(
                encoding="ascii")
            words = [key.encode("ascii").decode("unicode_escape").encode("latin1")
                     for key in re.findall(r'"([^"]+)",', source)]
            self.assertTrue(words)
            self.assertEqual(words, sorted(set(words)))
            self.assertTrue(all(word.decode("cp1252").isalpha() and
                                word.decode("cp1252").islower() for word in words))

    def test_german_compound_analysis_survives_regeneration(self):
        folder = PROVIDER / "lang/dede61"
        entries = scalar_rules.authored_names("dede61")
        for direction in ("initial", "final"):
            self.assertIn(f"reloq_dede61_split_{direction}_compound", entries)
        unit = (folder / "delta_rules_c11_dede61.c").read_text(encoding="utf-8")
        name = "reloq_dede61_computer_compound"
        start = unit.index(f"    extern int {name}(")
        end = unit.index("\n", unit.index("\n", start) + 1)
        bare = unit[:start] + unit[end + 1:]
        self.assertNotIn(name, bare)
        self.assertEqual(scalar_rules.move("dede61", [("morphs", bare)]), [("morphs", unit)])
        self.assertEqual(scalar_rules.move("dede61", [("morphs", unit)]), [("morphs", unit)])

    def test_catalan_names_precede_parent_lookup_after_regeneration(self):
        unit = (PROVIDER / "lang/eses61/delta_rules_c03_eses61.c").read_text(encoding="utf-8")
        start = unit.index('#include "reloq61_catalan.h"')
        bound = unit[start:unit.index("\n}", start) + 2]
        entry = bound.index("    /* Catalan owns")
        exit_at = bound.index("\n    }", entry) + len("\n    }\n")
        bare = (bound[:entry] + bound[exit_at:]).split("\n", 1)[1]
        self.assertNotIn("reloq61_ca_insert_name", bare)
        self.assertLess(bound.index("reloq61_ca_insert_name"), bound.index("reloq61_typed_actd_lookup"))
        for source in (bare, bound):
            self.assertEqual(scalar_rules.move("eses61", [("span_char_name", source)]),
                             [("span_char_name", bound)])

    def test_english_character_bindings(self):
        shared = (PROVIDER / "src/reloq61_english_characters.h").read_text()
        for tag, unit in (("enus61", "10"), ("engb61", "12")):
            directory = PROVIDER / "lang" / tag
            source = (directory / f"delta_rules_c{unit}_{tag}.c").read_text()
            binding = f"character_rules_{tag}.c"
            name = f"reloq_{tag}_eng_char_name"
            marker = f"/* {name} is implemented in {binding}. */"
            self.assertIn(name, scalar_rules.authored_names(tag))
            self.assertEqual(source.count(marker), 1)
            bare = f"int32_t {name}(void *state, int32_t p0, int32_t p1, int32_t p2)\n{{\n    return 0;\n}}"
            expected = [("eng_char_name", marker)]
            self.assertEqual(scalar_rules.move(tag, [("eng_char_name", bare)]), expected)
            self.assertEqual(scalar_rules.move(tag, expected), expected)
            fields = dict(re.findall(r'#define DG_(s\d+)\s+\(DG_BASE \+\s*(\d+)\)', source))
            for key, slot in (("previous", "s130"), ("mode", "s163"), ("per", "s179"), ("number", "s183")):
                self.assertIn(f".{key} = english_character_field(state, {fields[slot]})", shared)

    def test_english_character_removal_keeps_other_slots(self):
        spec = importlib.util.spec_from_file_location(
            "reloq_sets", PROVIDER / "tools/module/sets.py")
        sets = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sets)
        entries = [(i, f"before{i}", i) for i in range(20)]
        entries.extend([(20, "eng_char_name_actentries", 20), (21, "next", 24)])
        model = dict(acts=dict(at=entries, store=bytes(range(20)) + b"NAMErest"),
                     act_table=b"x" * 800 + b"y" * 40 + b"z" * 40)
        for tag in ("enus61", "engb61"):
            # This fixture ends at slot 21. Only the character pass may
            # accept it. The complete word migration requires all 23 blocks.
            with self.assertRaises(ValueError):
                sets.native_actions(model, tag)
            out = sets.without_characters(model, tag)
            self.assertEqual(out["acts"]["at"], entries[:20] + [(20, "vacant", 0), (21, "next", 20)])
            self.assertEqual(out["act_table"], b"x" * 800 + bytes(40) + b"z" * 40)
            self.assertEqual(out["acts"]["store"], bytes(range(20)) + b"rest")
            self.assertEqual(sets.without_characters(out, tag), out)
        self.assertIs(sets.without_characters(model, "frfr61"), model)
        with self.assertRaises(ValueError):
            sets.native_actions(model, "frfr61")
        with self.assertRaises(ValueError):
            sets.native_actions(dict(acts=dict(at=[], store=b"stale"), act_table=b""), "fifi")

    def test_english_read_survives_regeneration(self):
        spec = importlib.util.spec_from_file_location(
            "english_read", PROVIDER / "tools/rules/english_read.py")
        rule = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rule)
        for tag in ("enus61", "engb61"):
            unit = (PROVIDER / "lang" / tag / f"delta_rules_c00_{tag}.c").read_text(encoding="utf-8")
            start = unit.index('#include "reloq61_english_lead.h"')
            end = unit.index("\n}", start) + 2
            bound = unit[start:end]
            self.assertEqual(bound.count("reloq61_english_lead_test("), 2)
            self.assertEqual(bound.count("reloq61_english_lead_vowel("), 1)
            bare = re.sub(r"    if \(r0 && AT\(int32_t, -40\) == 6 &&\n"
                          r"        reloq61_english_read_long_vowel\(.*?\n        r0 = 0;\n",
                          "", bound.split("\n", 2)[2])
            bare = re.sub(r"    switch \(reloq61_english_lead_vowel[^{}]+\{[^{}]+\}\n",
                          "", bare)
            for slot, sense in ((201, "LEAD_FRONT"), (202, "LEAD_METAL")):
                bare = bare.replace(f"    r0 = reloq61_english_lead_test(state, {sense});",
                                    f"    AT(int32_t, -36) = ({slot});\n"
                                    "    r0 = reloq61_typed_setd_lookup(DELTA_ENTRY_setd_lookup, state, "
                                    "(int32_t)((int32_t)AT(int32_t, -32)), "
                                    "(int16_t)((int32_t)AT(int32_t, -36)));")
            self.assertNotIn("reloq61_english_read_long_vowel", bare)
            self.assertNotIn("reloq61_english_lead_", bare)
            with self.assertRaises(ValueError):
                rule.bind(tag, bare.replace(" = (201);", " = (200);"))
            self.assertEqual(rule.convert_bodies(tag, [("homog_roots", bare)]),
                             [("homog_roots", bound)])
            self.assertEqual(rule.bind(tag, bound), bound)
            self.assertEqual(rule.bind("dede61", bare), bare)
            with self.assertRaises(ValueError):
                rule.bind(tag, "no matching choice")

    def test_english_role_choice_survives_regeneration(self):
        spec = importlib.util.spec_from_file_location(
            "english_read", PROVIDER / "tools/rules/english_read.py")
        rule = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rule)
        for tag, part in (("enus61", "06"), ("engb61", "03")):
            unit = (PROVIDER / "lang" / tag / f"delta_rules_c{part}_{tag}.c").read_text(encoding="utf-8")
            start = unit.index('#include "reloq61_english_roles.h"')
            bound = unit[start:unit.index("\n}", start)+2]
            bare = re.sub(r"    switch\(reloq61_english_role[^{}]+\{[^{}]+\}\n",
                          "", bound.split("\n", 1)[1])
            self.assertNotIn("reloq61_english_role", bare)
            self.assertEqual(rule.convert_bodies(tag, [("test_noun_verb", bare)]),
                             [("test_noun_verb", bound)])
            self.assertEqual(rule.bind_noun_verb(tag, bound), bound)
            self.assertEqual(rule.bind_noun_verb("dede61", bare), bare)
            with self.assertRaises(ValueError):
                rule.bind_noun_verb(tag, "no matching choice")

    def test_digit_rules_stay_bound_and_use_the_expected_character_layout(self):
        defaults5 = (0, 0, 0, 0, 1)
        defaults6 = (0, 0, 0, 0, 0, 1)
        spanish = (0, 0, 0, 1, 0, 1)
        italian = (0, 0, 0, 1, 0, 0, 1)
        layouts = {
            "dede61": defaults5, "enus61": defaults5, "engb61": defaults5,
            "eses61": spanish, "esmx61": spanish, "fifi": defaults5,
            "frca61": defaults6, "frfr61": defaults6, "itit61": italian,
            "jajp61": defaults6, "ptbr": defaults6, "zhcn61": defaults5,
            "kokr61": defaults6,
        }
        for tag in MATH_TAGS:
            with self.subTest(language=tag):
                authored = scalar_rules.authored_names(tag)
                for rule in ("token_to_number", "token_to_digit"):
                    name = f"reloq_{tag}_{rule}"
                    self.assertIn(name, authored)
                    marker = f"/* {name} is implemented in digit_rules_{tag}.c. */"
                    units = []
                    for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"):
                        source = path.read_text(encoding="utf-8")
                        if marker in source:
                            units.append((path, source))
                    self.assertEqual(len(units), 1)
                    self.assertEqual(scalar_rules.move(tag, units), units)

                link = (PROVIDER / "lang" / tag / f"delta_link_{tag}.c").read_text(encoding="utf-8")
                names = dict(re.findall(r'static const char (s\d+)\[\] = "([^"\\]*)";', link))
                symbols = re.search(r'static const char \*const v1_0\[\] = \{([^}]+)\}', link)
                self.assertIsNotNone(symbols)
                ids = re.findall(r'\bs\d+\b', symbols.group(1))
                self.assertEqual([names[key] for key in ids[53:63]], list("0123456789"))
                self.assertEqual((names[ids[65]], names[ids[72]]), (".", " "))
                if tag in {"enus61", "engb61"}:
                    self.assertEqual("".join(names[ids[i]] for i in
                                             (64, 67, 1, 6, 22, 43, 20, 41)), ",:aApPmM")
                raw_default = re.search(r'static const uint8_t d1\[\] = \{([^}]+)\}', link)
                self.assertIsNotNone(raw_default)
                self.assertEqual(tuple(int(x) for x in re.findall(r'\d+', raw_default.group(1))), layouts[tag])
                offsets = re.search(r'static const uint16_t fo1\[\] = \{([^}]+)\}', link)
                self.assertIsNotNone(offsets)
                self.assertEqual(int(re.findall(r'\d+', offsets.group(1))[0]), len(layouts[tag]) - 2)
                field = re.search(r'static const delta_fielddesc f1\[\] = \{\s*\{\s*s\d+,\s*s\d+,\s*v1_0,\s*0,\s*\d+,\s*(-?\d+)', link)
                self.assertIsNotNone(field)
                self.assertEqual(int(field.group(1)), -1)
                entry = re.search(r'\{\s*s\d+,\s*f1,\s*fo1,\s*input_classes,\s*n1,\s*d1,\s*0,\s*0,\s*\d+,\s*(\d+),\s*(\d+),\s*(\d+),', link)
                self.assertIsNotNone(entry)
                self.assertEqual(tuple(map(int, entry.groups())), (len(layouts[tag]), 0, 0))

    def test_case_and_initialization_rules_stay_bound_to_shared_c(self):
        common = ("set_voice_param_constants", "set_f0_wind_and_base",
                  "increment_output_file_number", "init_syll_acoustic_vars",
                  "init_current_word_ptrs", "init_symbolic_vars")
        for tag in TAGS:
            rules = {rule: "scalar" for rule in common}
            rules["convert_to_lowercase"] = "text"
            if tag not in ("frca61", "frfr61"):
                rules["set_syll_stream_word_ptrs"] = "scalar"
            if tag not in ("fifi", "itit61"):
                rules["reset_token_vars"] = "token"
            authored = scalar_rules.authored_names(tag)
            for rule, module in rules.items():
                with self.subTest(language=tag, rule=rule):
                    name = f"reloq_{tag}_{rule}"
                    self.assertIn(name, authored)
                    marker = f"/* {name} is implemented in {module}_rules_{tag}.c. */"
                    units = []
                    for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"):
                        text = path.read_text(encoding="utf-8")
                        if marker in text:
                            units.append((path, text))
                    self.assertEqual(len(units), 1)
                    self.assertEqual(scalar_rules.move(tag, units), units)

        # These languages have additional behavior in the legacy bodies.
        for tag, rule in (("frca61", "set_syll_stream_word_ptrs"),
                          ("frfr61", "set_syll_stream_word_ptrs"),
                          ("fifi", "reset_token_vars"),
                          ("itit61", "reset_token_vars")):
            with self.subTest(language=tag, preserved=rule):
                name = f"reloq_{tag}_{rule}"
                self.assertNotIn(name, scalar_rules.authored_names(tag))
                definitions = sum(bool(re.search(
                    r'^int32_t ' + name + r'\(void \*state,',
                    path.read_text(encoding="utf-8"), re.M))
                    for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"))
                self.assertEqual(definitions, 1)

    def test_input_rules_are_authored_and_generator_pass_is_idempotent(self):
        for tag in TAGS:
            authored = scalar_rules.authored_names(tag)
            rules = ("count_chars", "count_cumulative_chars", "count_sylls",
                     "count_normalized_inp", "count_unnormalized_inp", "count_input",
                     "single_chars_count_inp", "num_words_in_range")
            if tag != "zhcn61":
                rules += ("num_tokens_in_range",)
            for rule in rules:
                with self.subTest(language=tag, rule=rule):
                    name = f"reloq_{tag}_{rule}"
                    self.assertIn(name, authored)
                    marker = f"/* {name} is implemented in input_rules_{tag}.c. */"
                    units = []
                    for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"):
                        text = path.read_text(encoding="utf-8")
                        if marker in text:
                            units.append((path, text))
                    self.assertEqual(len(units), 1)
                    self.assertEqual(scalar_rules.move(tag, units), units)

    def test_word_record_layouts_match_the_direct_reader(self):
        # The direct reader consumes the first 16-bit field of each word
        # record and the language adapter selects that record's projection.
        for tag in MATH_TAGS:
            with self.subTest(language=tag):
                field = 2 if tag in ("eses61", "esmx61", "ptbr") else 4
                text = (PROVIDER / "lang" / tag / f"delta_link_{tag}.c").read_text(encoding="utf-8")
                names = dict(re.findall(r'static const char (s\d+)\[\] = "([^"]+)";', text))
                table = re.search(r'delta_stmt ' + tag + r'_vstmtbl\[\] = \{(.*?)\n\};', text, re.S)
                self.assertIsNotNone(table)
                rows = re.findall(r'\{\s*(s\d+),\s*f(\d+),\s*fo(\d+),\s*(input_classes|0),', table.group(1))
                self.assertGreater(len(rows), field)
                name, descriptor, offsets, _ = rows[field]
                self.assertEqual(names[name], "word")
                self.assertEqual((int(descriptor), int(offsets)), (field, field))
                locations = re.search(r'static const uint16_t fo' + str(field) + r'\[\] = \{\s*(\d+)', text)
                self.assertIsNotNone(locations)
                self.assertEqual(int(locations.group(1)), 0)
                first = re.search(r'static const delta_fielddesc f' + str(field) +
                    r'\[\] = \{\s*\{\s*(s\d+),\s*s\d+,\s*0,\s*0,\s*0,\s*(-?\d+)', text)
                self.assertIsNotNone(first)
                self.assertEqual((names[first.group(1)], int(first.group(2))), ("name", -4))

                self.assertEqual((names[rows[1][0]], names[rows[7][0]]), ("inp", "syllable"))
                word = text.split(f"static const delta_fielddesc f{field}[] = {{", 1)[1].split("};", 1)[0]
                fields = [names[key] for key in re.findall(r'\{\s*(s\d+),', word)]
                directory = PROVIDER / "lang" / tag
                records = (directory / f"record_rules_{tag}.c").read_text(encoding="utf-8")
                inputs = (directory / f"input_rules_{tag}.c").read_text(encoding="utf-8")
                self.assertIn(f"reloq61_record_unstressed(state,p1,p2,{field},{fields.index('annot')})", records)
                self.assertIn(f"reloq61_input_inside(state,p1,{field})", inputs)
                if tag != "zhcn61":
                    self.assertIn(f"reloq61_record_last_accent(state,{field})", records)

    def test_record_number_and_acoustic_rules_survive_regeneration(self):
        for tag in MATH_TAGS:
            rules = {"space": ("input", 3), "inside_orig_inp_token": ("input", 2),
                     "mark_uppercase": ("input", 3), "in_syllable": ("record", 4),
                     "test_stress_annot": ("record", 3),
                     "addStreamArraySsVal": ("acoustic", 5),
                     "do_fric_amps": ("acoustic", 12)}
            for name, arity in (
                ("size_filter", 3), ("filter_by_range", 3), ("eightkHz_filter", 3),
                ("adjust_AV_for_fem_voice", 1), ("set_word_default_acoustic_vals", 1),
                ("get_formant_voice_vals", 10), ("set_num_formants", 1), ("set_klattparms", 1),
            ):
                rules[name] = ("acoustic", arity)
            if tag != "zhcn61":
                rules["find_most_stressed_syll"] = ("record", 1)
            if tag == "eses61":
                rules["span_ph_L"] = ("acoustic", 1)
                rules["span_ph_L_dur"] = ("acoustic", 1)
            if tag == "dede61":
                rules["add_ger_point_digits"] = ("number", 3)
                rules["convert_ger_double"] = ("number", 3)
                rules["convert_ger_single_digit"] = ("number", 3)
                rules["convert_ger_teens"] = ("number", 3)
                rules["distribute_nucdur"] = ("segment", 1)
                # The timing rule must also run when tracing dispatches the call.
                calls = (PROVIDER / "lang" / tag / f"reloq61_rule_calls_{tag}.h").read_text(encoding="utf-8")
                self.assertNotIn("adjust_connected_number_nucleus", calls)
            if tag in TAGS:
                for rule, arity in (
                    ("addStreamArrayPtVal", 6), ("add_filtered_val", 7), ("doF", 4),
                    ("doAV", 6), ("doAF", 6), ("doFNZ", 6), ("doFNP", 6),
                    ("stretch_focus", 2), ("apply_speed_anno", 3), ("insert_dur", 5),
                ):
                    rules[rule] = ("acoustic", arity)
            if tag in ("eses61", "esmx61", "frca61", "frfr61", "itit61", "ptbr", "zhcn61"):
                rules["set_seg_default_acoustic_vals"] = ("acoustic", 1)
            if tag in ("eses61", "esmx61", "frca61", "frfr61", "itit61", "ptbr", "fifi"):
                rules["modulate_burst"] = ("acoustic", 2)
            module = "acoustic" if tag in TAGS else "segment"
            for rule, arity in (
                ("apply_min_durs", 3), ("setdur", 3), ("distribute_nucdur", 1), ("scale_transdur", 4),
                ("assign_phone_durs", 1), ("assign_cons_durs", 3), ("assign_nuc_durs", 1),
                ("get_pause_trans_dur", 2), ("get_trans_dur", 2),
                ("set_phone_offset_vals", 1), ("set_syll_offset_vals", 1),
                ("insert_syll_level_vals", 1), ("final_voiced_release", 3),
                ("modulate_nas_AV", 1), ("do_pt_voicing", 1), ("modulate_noise", 1),
                ("con_vals", 1), ("nucleus_vals", 1), ("get_nuc_AV", 1),
                ("assign_acoustic_vals", 1), ("insert_acoustic_vals", 1),
            ):
                rules[rule] = (module, arity)
            rules["f0_step"] = ("acoustic", 6)
            if tag not in ("zhcn61", "kokr61", "jajp61"):
                rules["generate_intonation"] = ("acoustic", 1)
                rules["insert_phrase_final_tones"] = ("acoustic", 1)
            if tag != "zhcn61":
                rules["modulate_pwind"] = ("acoustic", 2)
                rules["valid_f0_posn"] = ("acoustic", 3)
            directory = PROVIDER / "lang" / tag
            authored = scalar_rules.authored_names(tag)
            sources = [p.read_text(encoding="utf-8")
                       for p in directory.glob(f"delta_rules_c??_{tag}.c")]
            for rule, (module, count) in rules.items():
                with self.subTest(language=tag, rule=rule):
                    name = f"reloq_{tag}_{rule}"
                    self.assertIn(name, authored)
                    marker = f"/* {name} is implemented in {module}_rules_{tag}.c. */"
                    self.assertEqual(sum(text.count(marker) for text in sources), 1)
                    self.assertFalse(any(f"int32_t {name}(void *state," in text for text in sources))
                    params = ", ".join(f"int32_t p{i}" for i in range(count))
                    source = f"int32_t {name}(void *state, {params})\n{{\n    return 0;\n}}"
                    first = scalar_rules.move(tag, [(rule, source)])
                    self.assertEqual(first, [(rule, marker)])
                    self.assertEqual(scalar_rules.move(tag, first), first)
                    if tag == "zhcn61":
                        taiwan = (directory.parent / "zhtw61").glob("delta_rules_c??_zhtw61.c")
                        self.assertEqual(sum(p.read_text(encoding="utf-8").count(
                            f"return {name}(state,") for p in taiwan), 1)

    def test_intonation_layouts_match_language_fields(self):
        fields = {"origin": "f13", "last_time": "f34", "baseline": "f36",
                  "extent": "f37", "next_time": "f38", "initial_extent": "f43"}
        for tag in MATH_TAGS:
            with self.subTest(language=tag):
                directory = PROVIDER / "lang" / tag
                source = (directory / f"acoustic_rules_{tag}.c").read_text(encoding="utf-8")
                self.assertIn('#include "reloq61_step_bindings.h"', source)
                if tag == "zhcn61":
                    self.assertNotIn("reloq61_contour_bindings.h", source)
                    continue
                self.assertIn('#include "reloq61_contour_bindings.h"', source)
                compiled = (directory / f"delta_rules_c00_{tag}.c").read_text(encoding="utf-8")
                offsets = dict(re.findall(r"#define DG_(w19|w24|w26|w27|w52|w53|c14|[fs]\d+)\s+\(DG_BASE \+\s*(\d+)\)", compiled))
                self.assertEqual(offsets["w24"], "248")
                layout = source.split("contour_layout={", 1)[1].split("}", 1)[0]
                self.assertEqual(dict(re.findall(r"\.(\w+)=(\d+)", layout)),
                                 {name: offsets[field] for name, field in fields.items()})

                if tag in ("kokr61", "jajp61"):
                    self.assertNotIn("reloq61_melody_bindings.h", source)
                    continue
                self.assertIn('#include "reloq61_melody_bindings.h"', source)
                common = dict(w19=160, s4=210, s5=214, s6=218, s7=222, w26=264, w27=272,
                              s13=326, s15=334, s16=338,
                              s17=342, s18=346, s19=350, s20=354, s23=366, s25=374,
                              s26=378, s35=414, w52=648, w53=656)
                self.assertEqual({key: int(offsets[key]) for key in common}, common)
                self.assertEqual(int(offsets["f14"]), int(offsets["f13"]) + 8)
                nucleus = "s272" if tag in ("dede61", "frfr61", "frca61") else "s271"
                inflection = int(offsets["c14"]) + (36 if tag == "ptbr" else 28)
                binding = re.search(r"#define RELOQ61_MELODY_FIELDS (.*)", source)[1]
                self.assertEqual(binding.split(","), [
                    offsets["s90"], offsets["s113"], offsets[nucleus],
                    offsets["f13"], str(inflection)])

    def test_phone_and_synthesis_records_match_all_adapters(self):
        for tag in MATH_TAGS:
            with self.subTest(language=tag):
                directory = PROVIDER / "lang" / tag
                module = "acoustic" if tag in TAGS else "segment"
                adapter = (directory / f"{module}_rules_{tag}.c").read_text(encoding="utf-8")
                unit = (directory / f"delta_rules_c00_{tag}.c").read_text(encoding="utf-8")
                fields = {k: int(v) for k, v in re.findall(
                    r'#define DG_(\w+)\s+\(DG_BASE \+\s*(\d+)\)', unit)}
                for field, cell in (("voice", "c14"), ("phone_begin", "f10"),
                                    ("phone_end", "f11"), ("point_voicing", "f16"),
                                    ("phone_duration", "f20"), ("first_formant", "s46")):
                    self.assertIn(f".{field}={fields[cell]},", adapter)
                for prefix, first, last, offset, stride in (
                    ("w", 24, 27, 248, 8), ("w", 60, 61, 712, 8),
                    ("s", 28, 30, 386, 4), ("s", 46, 72, fields["s46"], 4),
                    ("f", 9, 16, fields["f11"] - 16, 8),
                    ("f", 23, 32, fields["c14"] - 532, 8),
                ):
                    self.assertEqual([fields[f"{prefix}{i}"] for i in range(first, last + 1)],
                                     [offset + i * stride for i in range(last - first + 1)])
                self.assertEqual(fields["s22"], 362)
                self.assertEqual(fields["w63"], 736)
                self.assertIn(f".interval=reloq_call_{tag}_addStreamArraySsVal,", adapter)
                self.assertIn(f".voicing=reloq_call_{tag}_doAV,", adapter)
                self.assertIn(f".frication=reloq_call_{tag}_doAF,", adapter)
                if tag in ("engb61", "enus61"):
                    target = "s322" if tag == "engb61" else "s319"
                    self.assertIn(f".dialect={fields['s318']},.selected_dialect={fields[target]},", adapter)
                else:
                    self.assertNotIn(".selected_dialect=", adapter)

    def test_frication_bands_follow_the_voice_layout(self):
        for tag in MATH_TAGS:
            with self.subTest(language=tag):
                directory = PROVIDER / "lang" / tag
                unit = (directory / f"delta_rules_c00_{tag}.c").read_text(encoding="utf-8")
                fields = dict(re.findall(r'#define DG_s(\d+)\s+\(DG_BASE \+\s*(\d+)\)', unit))
                first = int(fields["67"])
                self.assertEqual([int(fields[str(i)]) for i in range(67, 73)],
                                 list(range(first, first + 24, 4)))
                acoustic = (directory / f"acoustic_rules_{tag}.c").read_text(encoding="utf-8")
                self.assertIn(f"reloq61_frication_bands(state,{first},bands,", acoustic)

    def test_german_number_slots_are_retired(self):
        directory = PROVIDER / "lang" / "dede61"
        symbols = (directory / "delta_rules_dede61.c").read_text(encoding="utf-8")
        offsets = re.findall(r'dede61_evv_authored_data \+ (\d+)', symbols)
        self.assertEqual(offsets[2256:2273], ["0"] * 17)
        for path in directory.glob("delta_rules_c??_dede61.c"):
            used = set(map(int, re.findall(r'delta_sym_ref\[(\d+)\]', path.read_text(encoding="utf-8"))))
            self.assertFalse(used.intersection(range(2256, 2273)), path)

    def test_chinese_token_mode_keeps_its_syllable_rule(self):
        # Unlike the other variants, this mode counts syllables, not words.
        tag = "zhcn61"
        name = f"reloq_{tag}_num_tokens_in_range"
        self.assertNotIn(name, scalar_rules.authored_names(tag))
        matches = []
        for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"):
            match = re.search(r'int32_t ' + name +
                r'\(void \*state, int32_t p0(?:, int32_t p\d+)*\)\n\{.*?\n\}',
                path.read_text(encoding="utf-8"), re.S)
            if match:
                matches.append(match.group(0))
        self.assertEqual(len(matches), 1)
        self.assertIn("reloq_call_zhcn61_num_sylls_in_range", matches[0])

    def test_minimum_rule_is_authored_and_generator_pass_is_idempotent(self):
        for tag, rule in CASES:
            with self.subTest(language=tag, rule=rule):
                name = f"reloq_{tag}_{rule}"
                self.assertIn(name, scalar_rules.authored_names(tag))
                marker = f"/* {name} is implemented in input_rules_{tag}.c. */"
                units = []
                for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"):
                    text = path.read_text(encoding="utf-8")
                    if marker in text:
                        units.append((path, text))
                self.assertEqual(len(units), 1)
                self.assertEqual(scalar_rules.move(tag, units), units)

    def test_decimal_rules_are_shared_and_survive_regeneration(self):
        for tag in MATH_TAGS:
            directory = PROVIDER / "lang" / tag
            authored = scalar_rules.authored_names(tag)
            sources = [p.read_text(encoding="utf-8")
                       for p in directory.glob(f"delta_rules_c??_{tag}.c")]
            for rule in ("modulus", "strip_last_digit", "string_to_number", "string_to_short"):
                with self.subTest(language=tag, rule=rule):
                    name = f"reloq_{tag}_{rule}"
                    self.assertIn(name, authored)
                    marker = f"/* {name} is implemented in decimal_rules_{tag}.c. */"
                    self.assertEqual(sum(text.count(marker) for text in sources), 1)
                    self.assertFalse(any(f"int32_t {name}(void *state," in text for text in sources))
                    params = "int32_t p0, int32_t p1, int32_t p2"
                    if rule != "strip_last_digit":
                        params += ", int32_t p3"
                    source = f"int32_t {name}(void *state, {params})\n{{\n    return 0;\n}}"
                    first = scalar_rules.move(tag, [(rule, source)])
                    self.assertEqual(first, [(rule, marker)])
                    self.assertEqual(scalar_rules.move(tag, first), first)
                    # Taiwan delegates these four calls to the mainland adapter.
                    if tag == "zhcn61":
                        taiwan = (directory.parent / "zhtw61").glob("delta_rules_c??_zhtw61.c")
                        self.assertEqual(sum(p.read_text(encoding="utf-8").count(
                            f"return {name}(state,") for p in taiwan), 1)

    def test_voice_adapters_survive_regeneration(self):
        rules = {f"apply_{control}_val": 1 for control in
                 ("vocal_tract", "head_size", "pitch_baseline", "pitch_fluct",
                  "roughness", "breathiness", "speed", "volume")}
        rules["define_all_params_for_silence"] = 4
        for tag in MATH_TAGS:
            directory = PROVIDER / "lang" / tag
            entries = scalar_rules.authored_names(tag)
            sources = [p.read_text(encoding="utf-8")
                       for p in directory.glob(f"delta_rules_c??_{tag}.c")]
            binding = (directory / f"voice_rules_{tag}.c").read_text(encoding="utf-8")
            self.assertIn(".pitch_field=9" if tag == "ptbr" else ".pitch_field=10", binding)
            word_volume = tag in {"jajp61", "zhcn61", "kokr61"}
            self.assertIn(f".word_volume={int(word_volume)}", binding)
            for rule, arity in rules.items():
                with self.subTest(language=tag, rule=rule):
                    name = f"reloq_{tag}_{rule}"
                    self.assertIn(name, entries)
                    marker = f"/* {name} is implemented in voice_rules_{tag}.c. */"
                    self.assertEqual(sum(text.count(marker) for text in sources), 1)
                    self.assertFalse(any(f"int32_t {name}(void *state," in text for text in sources))
                    params = ", ".join(f"int32_t p{i}" for i in range(arity + 1))
                    source = f"int32_t {name}(void *state, {params})\n{{\n    return 0;\n}}"
                    first = scalar_rules.move(tag, [(rule, source)])
                    self.assertEqual(first, [(rule, marker)])
                    self.assertEqual(scalar_rules.move(tag, first), first)
                    if tag == "zhcn61":
                        forwarded = (directory.parent / "zhtw61").glob("delta_rules_c??_zhtw61.c")
                        self.assertEqual(sum(p.read_text(encoding="utf-8").count(
                            f"return {name}(state,") for p in forwarded), 1)

    def test_boundary_adapters_survive_regeneration(self):
        rules = {"precedes_number": 2, "is_afterslash_char": 2,
                 "merge_adjacent_spaces": 1, "insert_space": 1,
                 "separate_tokens": 1, "copy_token": 4}
        for tag in MATH_TAGS:
            directory = PROVIDER / "lang" / tag
            entries = scalar_rules.authored_names(tag)
            sources = [p.read_text(encoding="utf-8")
                       for p in directory.glob(f"delta_rules_c??_{tag}.c")]
            binding = (directory / f"boundary_rules_{tag}.c").read_text(encoding="utf-8")
            self.assertIn(f".separation_count = {4162 if tag == 'kokr61' else 0}", binding)
            dates = {"is_valid_date": 2} if tag in {"enus61", "engb61"} else {}
            for rule, arity in (rules | dates).items():
                with self.subTest(language=tag, rule=rule):
                    name = f"reloq_{tag}_{rule}"
                    self.assertIn(name, entries)
                    marker = f"/* {name} is implemented in boundary_rules_{tag}.c. */"
                    self.assertEqual(sum(text.count(marker) for text in sources), 1)
                    self.assertFalse(any(f"int32_t {name}(void *state," in text for text in sources))
                    params = ", ".join(f"int32_t p{i}" for i in range(arity + 1))
                    source = f"int32_t {name}(void *state, {params})\n{{\n    return 0;\n}}"
                    first = scalar_rules.move(tag, [(rule, source)])
                    self.assertEqual(first, [(rule, marker)])
                    self.assertEqual(scalar_rules.move(tag, first), first)
                    if tag == "zhcn61":
                        forwarded = (directory.parent / "zhtw61").glob("delta_rules_c??_zhtw61.c")
                        self.assertEqual(sum(p.read_text(encoding="utf-8").count(
                            f"return {name}(state,") for p in forwarded), 1)

    def test_absolute_value_rule_is_authored_and_generator_pass_is_idempotent(self):
        for tag in MATH_TAGS:
            with self.subTest(language=tag):
                name = f"reloq_{tag}_absval"
                self.assertIn(name, scalar_rules.authored_names(tag))
                marker = f"/* {name} is implemented in math_rules_{tag}.c. */"
                units = []
                for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"):
                    text = path.read_text(encoding="utf-8")
                    if marker in text:
                        units.append((path, text))
                self.assertEqual(len(units), 1)
                self.assertEqual(scalar_rules.move(tag, units), units)


if __name__ == "__main__":
    unittest.main()
