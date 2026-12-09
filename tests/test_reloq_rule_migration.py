"""Keep the migrated rule bindings stable when generated files are refreshed."""

import importlib.util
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
    def test_input_rules_are_authored_and_generator_pass_is_idempotent(self):
        for tag in TAGS:
            authored = scalar_rules.authored_names(tag)
            for rule in ("count_chars", "count_cumulative_chars", "count_sylls",
                         "count_normalized_inp", "count_unnormalized_inp", "count_input"):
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
