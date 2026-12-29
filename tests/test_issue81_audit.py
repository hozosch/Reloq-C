"""Small synthetic controls for the issue 81 package scanners."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import audit_issue81_candidate as candidate
from audit_issue81_settings import audit, check_source, inventory, matches


class AuditTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.image = self.directory / 'core.so'
        self.sample = b'Voice1=synthetic\x00'
        self.key = candidate.digest(self.sample)
        self.blocks = [{'type': 'voice', 'size': len(self.sample), 'sha256': self.key,
                        'adapters': ['example']}]

    def test_settings_checks_exact_groups_anywhere(self):
        self.assertEqual(len(inventory()), 30)
        body = b'\x7fELF!' + self.sample
        self.assertFalse(matches(body[:-1], self.blocks))
        self.assertFalse(matches(body[:-1] + b'X', self.blocks))
        self.image.write_bytes(body)
        with self.assertRaisesRegex(ValueError, 'example'):
            audit(self.image, self.blocks)
        self.assertEqual(audit(self.image, self.blocks, True)['matched']['voice'], 1)
        self.image.write_bytes(b'\x7fELF!')
        with self.assertRaises(ValueError):
            audit(self.image, self.blocks, True)
        audit(self.image, self.blocks)
        self.image.write_bytes(b'')
        with self.assertRaises(ValueError):
            audit(self.image, self.blocks)

    def test_shared_character_limits(self):
        self.image.write_bytes(b'\x7fELF!')
        with patch('audit_issue81_settings.character_action_copies', return_value=3):
            with self.assertRaisesRegex(ValueError, '3 shared character blocks'):
                audit(self.image, self.blocks, max_copies=2)
            self.assertEqual(audit(self.image, self.blocks)['shared_character_action_copies'], 3)

        with patch('audit_issue81_settings.character_action_copies', return_value=1):
            with self.assertRaisesRegex(ValueError, '1 shared character block'):
                audit(self.image, self.blocks, max_copies=0)
        self.assertEqual(audit(self.image, self.blocks, max_copies=0)['shared_character_action_copies'], 0)

    def test_restore_english_actions(self):
        for tag in ('enus61', 'engb61'):
            directory = self.directory / 'vendor/openevv61/lang' / tag
            directory.mkdir(parents=True)
            source = directory / f'delta_sets_{tag}.c'
            source.write_text('static const uint8_t actent_store[] = {1,2,3};')
            check_source(self.directory)
            with patch('audit_issue81_settings.character_action_copies', return_value=1):
                with self.assertRaisesRegex(ValueError, 'Restored character actions'):
                    check_source(self.directory)
            source.unlink()

    def test_restored_sources(self):
        directory = self.directory / 'vendor/openevv61/lang/example'
        directory.mkdir(parents=True)
        for name in ('example.settings', 'eci_ini_example.c'):
            path = directory / name
            path.touch()
            with self.assertRaises(ValueError):
                check_source(self.directory)
            path.unlink()
        check_source(self.directory)

    def test_all_archive_members_and_strict_result(self):
        path = self.directory / 'test.apk'
        catalog = {self.key: {'group': 'example', 'in_all_270_images': True}}
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('lib/one/libreloq_android.so', b'\x7fELF!' + self.sample * 2)
            archive.writestr('lib/two/libreloq_android.so', b'\x7fELF!')
            archive.writestr('README', self.sample)
        with patch.object(candidate, 'probes', return_value=(catalog, {self.key: self.sample})), \
                patch.object(candidate, 'rule_entries', return_value={}), \
                patch.object(sys, 'argv', ['audit', '--require-no-matches', str(path)]), \
                redirect_stdout(io.StringIO()) as out:
            self.assertEqual(candidate.main(), 1)
            first, second = json.loads(out.getvalue())['images']
        self.assertEqual(first['by_group'], {'example': 1})
        self.assertEqual(first['also_in_all_270_images'], 1)
        self.assertFalse(second['matched'])
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr('README', self.sample)
        with self.assertRaisesRegex(ValueError, 'No core'):
            candidate.inspect(path, catalog, {}, [])


if __name__ == '__main__':
    unittest.main()
