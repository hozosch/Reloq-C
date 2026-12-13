#!/usr/bin/env python3
"""Exercise the curated comparison's source filtering and match accounting."""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from audit_independent_curated_kana import fold_foreign_yoon, load_rows, source_pairs


class CuratedSourcesTest(unittest.TestCase):
    def test_jtca_filters_and_retains_multiple_readings(self):
        rows = [('Party', 'パーティー'), ('party', 'パーティ'), ('NVDA', 'エヌブイディーエー'),
                ('not a word', 'ワード'), ('valid', 'not kana'), (None, 'カナ')]
        self.assertEqual(source_pairs(rows, 'jtca'), {'party': {'パーティー', 'パーティ'}})

    def test_jmdict_uses_review_and_excludes_wasei(self):
        rows = [(1, 'party', 'celebration', None, 'パーティ'),
                (1, None, 'computer', None, 'コンピュータ'),
                (0, None, 'rejected', None, 'リジェクト'),
                (1, None, 'wasei', 'yes', 'ワセイ'),
                (1, None, 'BAD', None, 'ビーエーディー'),
                (1, None, 'bad kana', None, 'カナ')]
        self.assertEqual(source_pairs(rows, 'jmdict'),
                         {'party': {'パーティ'}, 'computer': {'コンピュータ'}})

    def test_checked_sql_only_reads_the_requested_table(self):
        data = (b'BEGIN TRANSACTION;\n'
                b'INSERT INTO "other" VALUES (123);\n'
                b'INSERT INTO "katakana_guide" VALUES (\'party\',\''
                + 'パーティー'.encode('utf8') + b'\');\nCOMMIT;\n')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'source.sql'
            path.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            self.assertEqual(load_rows(path, 'katakana_guide', digest), [('party', 'パーティー')])
            with self.assertRaises(ValueError):
                load_rows(path, 'katakana_guide', '0' * 64)
            with self.assertRaises(ValueError):
                load_rows(path, 'other', digest)

    def test_yoon_folding_does_not_remove_length(self):
        self.assertEqual(fold_foreign_yoon('ウィウェウォ'), 'ウイウエウオ')
        self.assertNotEqual(fold_foreign_yoon('パーティー'), fold_foreign_yoon('パーティ'))


if __name__ == '__main__':
    unittest.main()
