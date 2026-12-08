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
        "itit61", "jajp61", "ptbr")


class AuthoredRuleBindings(unittest.TestCase):
    def test_minimum_rule_is_authored_and_generator_pass_is_idempotent(self):
        for tag in TAGS:
            with self.subTest(language=tag):
                name = f"reloq_{tag}_set_min_token_vals"
                self.assertIn(name, scalar_rules.authored_names(tag))
                marker = f"/* {name} is implemented in input_rules_{tag}.c. */"
                units = []
                for path in (PROVIDER / "lang" / tag).glob(f"delta_rules_c??_{tag}.c"):
                    text = path.read_text(encoding="utf-8")
                    if marker in text:
                        units.append((path, text))
                self.assertEqual(len(units), 1)
                self.assertEqual(scalar_rules.move(tag, units), units)


if __name__ == "__main__":
    unittest.main()
