"""Check the Apple language choices against the shared NVDA catalogue."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from _reloq_languages import LANGUAGES, LANGUAGE_ALIASES


class AppleCatalogTest(unittest.TestCase):
    def test_published_dialects(self):
        source = (ROOT / 'apple/Shared/ReLoqCatalog.swift').read_text(encoding='utf-8')
        entries = re.findall(r'\.init\(\s*dialect:\s*(0x[\da-fA-F_]+),\s*locale:\s*"([^"]+)"', source)
        dialects = {int(code, 16): tag for code, tag in entries}
        self.assertEqual(len(entries), len(dialects), 'Duplicate Apple dialect')
        self.assertEqual(len(set(dialects.values())), len(entries), 'Duplicate Apple locale')
        # Interface translations do not imply a released speech engine.
        for tag in dialects.values():
            self.assertNotIn(tag.lower().split('-')[0], ('fa', 'fas', 'per'))
        expected = {key: lang.locale.replace('_', '-') for key, lang in LANGUAGES.items()}
        self.assertEqual(expected[0x60000], 'zh-CN')
        self.assertEqual(LANGUAGE_ALIASES[0x60001], 0x60000)
        expected[0x60001] = 'zh-TW'
        self.assertEqual(dialects, expected)


if __name__ == '__main__':
    unittest.main()
