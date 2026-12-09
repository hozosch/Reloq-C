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
                rows = re.findall(r'\{\s*(s\d+),\s*f(\d+),\s*fo(\d+),\s*pt(\d+),', table.group(1))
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
