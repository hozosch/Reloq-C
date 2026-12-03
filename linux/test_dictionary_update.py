"""Exercise Speech Dispatcher dictionary updates without a network or user files."""
import importlib.machinery
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from urllib.error import URLError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from test_dictionaries import Server  # noqa: E402

updater = importlib.machinery.SourceFileLoader(
    'reloq_dictionary_updater', str(ROOT / 'linux/reloq-dictionaries-update')).load_module()


class SpeechDispatcherUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.target = self.root / 'dictionaries'
        self.target.mkdir()
        self.bundle = ROOT / 'data/community'
        for name in updater.VOLUMES:
            shutil.copyfile(self.bundle / name, self.target / name)
        self.references = (self.bundle / 'manifest.json', ROOT / 'linux/community-2.3.0.json')
        self.server = Server()
        self.server.data['DEUmain.dic'] += b'\nUpdaterTest\tExample\n'
        self.server.data['ENUmain.dic'] += b'\nUpdaterTest\tExample\n'

    def refresh(self):
        return updater.update(self.target, self.root / 'cache', self.references, fetch=self.server)

    def test_updates_official_files_and_preserves_local_changes(self):
        custom = self.target / 'DEURoot.dic'
        custom.write_bytes(b'local pronunciation\tlocal replacement\n')
        (self.target / 'ENUabbr.dic').unlink()
        result = self.refresh()
        self.assertEqual(result['commit'], self.server.commit)
        self.assertIn('DEUmain.dic', result['updated'])
        self.assertIn('ENUmain.dic', result['updated'])
        self.assertIn('DEURoot.dic', result['preserved'])
        self.assertIn('ENUabbr.dic', result['preserved'])
        self.assertEqual(custom.read_bytes(), b'local pronunciation\tlocal replacement\n')
        self.assertFalse((self.target / 'ENUabbr.dic').exists())
        self.assertEqual((self.target / 'DEUmain.dic').read_bytes(), self.server.data['DEUmain.dic'])
        self.assertEqual(json.loads((self.target / updater.BASELINE).read_text())['commit'], self.server.commit)

        # A later master update recognizes the prior verified snapshot and
        # continues to preserve local edits and deliberate removals.
        self.server.commit = '2' * 40
        self.server.data['DEUmain.dic'] += b'Next\tUpdate\n'
        again = self.refresh()
        self.assertIn('DEUmain.dic', again['updated'])
        self.assertEqual((self.target / 'DEUmain.dic').read_bytes(), self.server.data['DEUmain.dic'])
        self.assertEqual(custom.read_bytes(), b'local pronunciation\tlocal replacement\n')
        self.assertFalse((self.target / 'ENUabbr.dic').exists())

    def test_unavailable_or_corrupt_download_does_not_change_files(self):
        before = {name: (self.target / name).read_bytes() for name in updater.VOLUMES}
        def offline(*_args, **_kwargs):
            raise URLError('offline')
        with self.assertRaises(URLError):
            updater.update(self.target, self.root / 'offline-cache', self.references, fetch=offline)
        self.server.corrupt = 'ENURoot.dic'
        with self.assertRaises(ValueError):
            self.refresh()
        self.assertEqual(before, {name: (self.target / name).read_bytes() for name in updater.VOLUMES})
        self.assertFalse((self.target / updater.BASELINE).exists())

    def test_failed_install_rolls_back_earlier_replacements(self):
        before = {name: (self.target / name).read_bytes() for name in updater.VOLUMES}
        original = updater.os.replace
        failed = False
        def replace(source, target):
            nonlocal failed
            if Path(target).name == 'ENUmain.dic' and not failed:
                failed = True
                raise OSError('simulated installation failure')
            return original(source, target)
        with mock.patch.object(updater.os, 'replace', side_effect=replace):
            with self.assertRaises(OSError):
                self.refresh()
        self.assertTrue(failed)
        self.assertEqual(before, {name: (self.target / name).read_bytes() for name in updater.VOLUMES})
        self.assertFalse((self.target / updater.BASELINE).exists())

    def test_symlinks_and_unknown_data_are_not_overwritten(self):
        outside = self.root / 'my-dictionary.dic'
        outside.write_bytes(b'custom\tdata\n')
        target = self.target / 'DEUmain.dic'
        target.unlink()
        target.symlink_to(outside)
        (self.target / 'ENUmain.dic').write_bytes(b'another local dictionary\n')
        result = self.refresh()
        self.assertTrue(target.is_symlink())
        self.assertEqual(outside.read_bytes(), b'custom\tdata\n')
        self.assertEqual((self.target / 'ENUmain.dic').read_bytes(), b'another local dictionary\n')
        self.assertIn('DEUmain.dic', result['preserved'])
        self.assertIn('ENUmain.dic', result['preserved'])

    def test_empty_new_directory_and_230_upgrade_metadata(self):
        new = self.root / 'new-dictionaries'
        result = updater.update(new, self.root / 'new-cache', self.references, fetch=self.server)
        self.assertEqual(set(result['updated']), set(updater.VOLUMES))
        self.assertEqual((new / 'ENUmain.dic').read_bytes(), self.server.data['ENUmain.dic'])
        legacy = json.loads((ROOT / 'linux/community-2.3.0.json').read_text())
        self.assertEqual(legacy['commit'], '887204c9107adf1b390ac544bd6c0968cdb06175')
        self.assertEqual(set(updater.known_blobs(ROOT / 'linux/community-2.3.0.json')), set(updater.FILES))


if __name__ == '__main__':
    unittest.main()
