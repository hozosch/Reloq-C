"""Check the inputs used by the speech-preservation comparison."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import compare_eci_builds as comparison


class ComparisonInputs(unittest.TestCase):
    def test_every_supported_language_has_a_comparison_text(self):
        self.assertEqual({language.id for language in comparison.COMPARISON_LANGUAGES},
                         set(comparison.TEXTS))
        self.assertIn(0x60001, comparison.TEXTS)
        self.assertTrue(all(comparison.TEXTS.values()))

    def test_dictionary_is_copied_with_provenance_and_without_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, snapshot = root / 'source', root / 'snapshot'
            source.mkdir()
            (source / 'ENUmain.dic').write_bytes(b'word\treading\n')
            (source / '.reloq-context-origin').write_bytes(b'RELOQ-CONTEXT-1\nC=1\n')
            (source / '.cache').mkdir()
            (source / '.cache' / 'old.dic').write_bytes(b'ignored')
            hashes = comparison.freeze_dictionary(source, snapshot)
            (source / 'ENUmain.dic').write_bytes(b'word\tchanged\n')
            self.assertEqual((snapshot / 'ENUmain.dic').read_bytes(), b'word\treading\n')
            self.assertEqual((snapshot / '.reloq-context-origin').read_bytes(),
                             b'RELOQ-CONTEXT-1\nC=1\n')
            self.assertFalse((snapshot / '.cache').exists())
            self.assertEqual(comparison.dictionary_files(snapshot), hashes)

    def test_dictionary_change_during_copy_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source, snapshot = root / 'source', root / 'snapshot'
            source.mkdir()
            original = source / 'ENUmain.dic'
            original.write_bytes(b'word\treading\n')
            copy = comparison.shutil.copyfile

            def change_after_copy(src, dst):
                result = copy(src, dst)
                original.write_bytes(b'word\tchanged\n')
                return result

            with mock.patch.object(comparison.shutil, 'copyfile', side_effect=change_after_copy):
                with self.assertRaisesRegex(ValueError, 'changed while'):
                    comparison.freeze_dictionary(source, snapshot)


if __name__ == '__main__':
    unittest.main()
