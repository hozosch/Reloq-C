"""Runtime updates, independent source merging, rollback and selection races."""
from pathlib import Path
import json
import os
import shutil
import tempfile
import threading
import time
import unittest
from unittest import mock
from urllib.error import URLError
from _reloq_dictionary_manager import (DictionaryManager, DictionarySource, dictionary_update_counts,
    merge_sources, validate_merged, load_sources)
from test_dictionaries import R, Server


class ManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.cache = self.root / 'cache'
        self.bundle = self.root / 'installed'
        shutil.copytree(R / 'data/community', self.bundle)
        self.deliveries, self.errors = [], []
        self.server = Server()
        self.manager = DictionaryManager(self.bundle, self.cache,
            lambda revision, path: self.deliveries.append((revision, path)), self.errors.append,
            fetch=self.server, watch_interval=0.02)
        self.addCleanup(self.manager.close)

    def wait(self, start):
        ready = threading.Event()
        result = []
        start(lambda error, details: (result.append((error, details)), ready.set()))
        self.assertTrue(ready.wait(10), 'dictionary completion was not delivered')
        return result[0]

    def source(self, name, data, language=0x40000, volume=0):
        path = self.root / name
        path.write_bytes(data)
        return DictionarySource(str(path), language, volume)

    def test_startup_cache_checks_contents_and_reuses_valid_merged_snapshot(self):
        own = self.source('cached.dic', b'Unigram\tFirst\n', 0x10000)
        builds = []
        original = self.manager._build
        def build(*args):
            builds.append(True)
            return original(*args)
        self.manager._build = build
        error, _ = self.wait(lambda done: self.manager.set_sources([own], done))
        self.assertIsNone(error)
        first = self.deliveries[-1][1]
        self.assertEqual(len(builds), 1)
        error, _ = self.wait(self.manager.refresh)
        self.assertIsNone(error)
        self.assertEqual(len(builds), 1, 'unchanged input should reuse its verified snapshot')
        self.assertEqual(self.deliveries[-1][1], first)

        state = self.manager._state(False, [own])
        before = self.manager._startup_signature(None, [own], False, 'community', state)
        timestamp = Path(own.path).stat()
        Path(own.path).write_bytes(b'Unigram\tOther\n')
        os.utime(own.path, ns=(timestamp.st_atime_ns, timestamp.st_mtime_ns))
        after = self.manager._startup_signature(None, [own], False, 'community', state)
        self.assertNotEqual(before, after, 'matching metadata must not hide changed input bytes')
        error, _ = self.wait(self.manager.refresh)
        self.assertIsNone(error)
        self.assertEqual(len(builds), 2)
        self.assertIn(b'Unigram\tOther\n', (self.deliveries[-1][1]/'ENUmain.dic').read_bytes())

        # A forged pointer cannot make an unrelated directory a valid hit.
        record = json.loads((self.cache/'startup.json').read_text(encoding='utf8'))
        record['snapshot'] = '../other'
        (self.cache/'startup.json').write_text(json.dumps(record), encoding='utf8')
        error, _ = self.wait(self.manager.refresh)
        self.assertIsNone(error)
        self.assertEqual(len(builds), 3)

        # Different selections can yield identical bytes and thus share a
        # directory, but their source and conflict counts must stay current.
        duplicate = self.source('duplicate.dic', b'Unigram\tOther\n', 0x10000)
        previous = self.deliveries[-1][1]
        error, details = self.wait(lambda done:self.manager.set_sources([own, duplicate], done))
        self.assertIsNone(error)
        self.assertEqual(self.deliveries[-1][1], previous)
        self.assertEqual((details['own_sources'], details['conflicts']), (2, 1))
        error, details = self.wait(self.manager.refresh)
        self.assertIsNone(error)
        self.assertEqual((details['own_sources'], details['conflicts']), (2, 1))

    def test_invalid_saved_selection_is_not_replaced_with_an_empty_dictionary(self):
        settings = self.root / 'broken-settings.json'
        settings.write_text('{invalid', encoding='utf8')
        delivered, failed, completed = [], threading.Event(), threading.Event()
        manager = DictionaryManager(self.bundle, self.root / 'broken-cache',
            lambda revision, path: delivered.append(path), lambda error: None,
            settings_path=settings, fetch=self.server,
            on_load_error=lambda revision: failed.set())
        try:
            manager.set_enabled(False)
            self.assertTrue(failed.wait(3))
            self.assertEqual(delivered, [], 'a corrupt saved selection must not become an empty selection')
            source = self.source('recovered.dic', b'Unigram\tbanana\n', 0x10000)
            result = []
            manager.configure([source], False,
                lambda error, details: (result.append(error), completed.set()))
            self.assertTrue(completed.wait(3))
            self.assertEqual(result, [None])
            self.assertEqual((delivered[-1]/'ENUmain.dic').read_bytes(), b'Unigram\tbanana\n')
            self.assertEqual(load_sources(self.root / 'broken-cache', settings_path=settings), (source,))
        finally:
            manager.close()

    def test_invalid_settings_shape_does_not_enable_an_empty_selection(self):
        settings = self.root / 'invalid-shape.json'
        settings.write_text('[]', encoding='utf8')
        delivered, failed = [], threading.Event()
        manager = DictionaryManager(self.bundle, self.root / 'shape-cache',
            lambda revision, path: delivered.append(path), lambda error: None,
            settings_path=settings, on_load_error=lambda revision: failed.set())
        try:
            manager.set_enabled(False)
            self.assertTrue(failed.wait(3))
            self.assertEqual(delivered, [])
        finally:
            manager.close()

    def test_merge_native_volumes_precedence_and_unchanged_inputs(self):
        a = self.source('my-unrelated-name.dic', b'Armin\tErster\nOwn\t`[.1a]\n')
        b = self.source('other.dic', b'Armin\tZweiter\nOwn\t`[.1b]')
        root = self.source('roots.dic', b'ownroot\t`[.1r]\n', volume=1)
        english = self.source('english.dic', b'Other\tanother\n', 0x10000)
        before = {s.path: Path(s.path).read_bytes() for s in [a,b,root,english]}
        directory, details = merge_sources(R/'data/community', [a,b,root,english], self.cache)
        rows = dict(line.split(b'\t',1) for line in (directory/'DEUmain.dic').read_bytes().splitlines())
        self.assertEqual(rows[b'Armin'], b'Zweiter')
        self.assertEqual(rows[b'Own'], b'`[.1b]')
        self.assertIn(b'ownroot\t`[.1r]', (directory/'DEURoot.dic').read_bytes())
        self.assertIn(b'Other\tanother', (directory/'ENUmain.dic').read_bytes())
        self.assertEqual(before, {path: Path(path).read_bytes() for path in before})
        self.assertEqual(details['own_sources'],4)
        self.assertGreaterEqual(details['conflicts'],3)
        self.assertEqual(validate_merged(directory)['files'],details['files'])
        self.assertEqual(merge_sources(R/'data/community',[a,b,root,english],self.cache)[0],directory)

    def test_address_context_tracks_personal_keys_even_if_values_match(self):
        plain, _ = merge_sources(R/'data/community', [], self.cache)
        own = self.source('personal-state.dic', b'MA\tem ay\n', 0x10000)
        selected, _ = merge_sources(R/'data/community', [own], self.cache)
        self.assertNotEqual(plain, selected, 'equal dictionaries with different ownership need distinct snapshots')
        self.assertEqual((plain/'.reloq-context-origin').read_bytes(), b'RELOQ-CONTEXT-1\nC=1\n')
        self.assertIn(b'P=ENU:MA\n', (selected/'.reloq-context-origin').read_bytes())
        self.assertEqual(validate_merged(selected)['own_sources'], 1)
        (selected/'.reloq-context-origin').write_bytes(b'changed\n')
        with self.assertRaises(ValueError):
            validate_merged(selected)

    def test_read_only_origin_metadata_does_not_block_community_speech(self):
        community = R/'data/community'
        with mock.patch('_reloq_dictionary_manager._mark_verified_community', side_effect=PermissionError):
            path, details = self.manager._build(community, [], True, 'community')
        self.assertEqual(path, community)
        self.assertEqual(details['own_sources'], 0)

    def test_main_preserves_case_and_root_uses_native_case_identity(self):
        own=self.source('own.dic',b'word\town value\nARMIN\town armin\n')
        directory,_=merge_sources(R/'data/community',[own],self.cache)
        rows=dict(line.split(b'\t',1)for line in (directory/'DEUmain.dic').read_bytes().splitlines())
        self.assertEqual(rows[b'word'],b'own value');self.assertIn(b'Word',rows)
        self.assertEqual(rows[b'ARMIN'],b'own armin');self.assertIn(b'Armin',rows)
        root=self.source('root.dic',b'ELOQUENCE\town root\n',volume=1)
        directory,_=merge_sources(R/'data/community',[root],self.cache)
        rows=dict(line.split(b'\t',1)for line in (directory/'DEURoot.dic').read_bytes().splitlines())
        self.assertEqual(rows[b'ELOQUENCE'],b'own root');self.assertNotIn(b'eloquence',rows)
        en=self.source('english.dic',b'IFA\tletters\nifa\tname\n',0x10000)
        directory,_=merge_sources(None,[en],self.cache)
        rows=dict(line.split(b'\t',1)for line in (directory/'ENUmain.dic').read_bytes().splitlines())
        self.assertEqual(rows,{b'IFA':b'letters',b'ifa':b'name'})

    def test_own_files_work_without_community_and_restore(self):
        own = self.source('unrelated.dic', b'custom\tvalue\n', 0x90000)
        error, details = self.wait(lambda done:self.manager.set_sources([own],done))
        self.assertIsNone(error)
        self.assertFalse(self.server.calls)
        self.assertEqual(load_sources(self.cache),(own,))
        directory=self.deliveries[-1][1]
        self.assertEqual((directory/'FINmain.dic').read_bytes(), b'custom\tvalue\n')
        self.assertFalse((directory/'DEUmain.dic').exists())
        restored=DictionaryManager(R/'data/community',self.cache,lambda r,p:None,self.errors.append)
        self.assertEqual(restored.sources,(own,));restored.close()

    def test_alternative_download_mapping_utf8_and_own_precedence(self):
        from _reloq_dictionaries import ALTERNATIVE_FILES, validate_snapshot
        own=self.source('english-custom.dic',b'cafe\town\n',0x10000)
        self.server.data={'enumain.dic':'cafe\tcommunity\ncafé\tcafé\n'.encode('utf8'),
                          'enuroot.dic':b'root\treading\n',
                          'espmain.dic':b'palabra\tpalabra\n'}
        error,details=self.wait(lambda done:self.manager.configure([own],True,done,repository='alternative'))
        self.assertIsNone(error)
        self.assertEqual(details['dictionary_update'],{'compared':False,'added':4,'total':4,
                                                        'added_files':3,'total_files':3})
        self.assertEqual(details['update_source'],'alternative')
        self.assertEqual(self.manager.repository,'alternative')
        folder=self.deliveries[-1][1]
        self.assertIn(b'cafe\town\n',(folder/'ENUmain.dic').read_bytes())
        self.assertIn('café\tcafé'.encode('cp1252'),(folder/'ENUmain.dic').read_bytes())
        self.assertIn(b'root\treading',(folder/'ENURoot.dic').read_bytes())
        self.assertIn(b'palabra\tpalabra',(folder/'ESPmain.dic').read_bytes())
        self.assertFalse((folder/'DEUmain.dic').exists())
        raw=self.cache/'alternative'/self.server.commit
        self.assertEqual(set(validate_snapshot(raw)['files']),set(ALTERNATIVE_FILES))
        self.assertEqual(json.loads((self.cache/'sources.json').read_text())['repository'],'alternative')
        restored=DictionaryManager(self.bundle,self.cache,lambda r,p:None,self.errors.append)
        self.assertEqual(restored.repository,'alternative');restored.close()
        self.assertTrue(any('Mohamed00/AltIBMTTSDictionaries' in url for url in self.server.calls))

    def test_switching_community_on_fetches_the_selected_source_once(self):
        self.wait(lambda done:self.manager.configure([],False,done))
        self.assertEqual(self.server.calls,[])
        error,details=self.wait(lambda done:self.manager.configure([],True,done))
        self.assertIsNone(error)
        self.assertEqual(details['update_source'],'community')
        self.assertEqual(self.deliveries[-1][1].name,self.server.commit)
        calls=len(self.server.calls);self.assertGreater(calls,0)
        self.wait(lambda done:self.manager.configure([],True,done))
        self.assertEqual(len(self.server.calls),calls)

    def test_failed_first_enable_then_switch_back_downloads_default(self):
        self.wait(lambda done: self.manager.configure([], False, done))
        with mock.patch.object(self.manager, 'fetch', side_effect=URLError('offline')):
            error, _ = self.wait(lambda done: self.manager.configure(
                [], True, done, repository='alternative'))
        self.assertIsNotNone(error)
        self.assertEqual(self.manager.repository, 'community')
        self.assertIsNone(self.deliveries[-1][1])
        error, _ = self.wait(lambda done: self.manager.configure(
            [], True, done, repository='community'))
        self.assertIsNone(error)
        self.assertEqual(self.deliveries[-1][1].name, self.server.commit)
        self.assertEqual(sum(call.endswith('/branches/master') for call in self.server.calls), 1)
        requests = list(self.server.calls)
        self.wait(lambda done: self.manager.configure([], True, done))
        self.assertEqual(self.server.calls, requests)

    def test_alternative_failure_does_not_replace_previous_source(self):
        error,_=self.wait(lambda done:self.manager.configure([],True,done))
        self.assertIsNone(error);before=self.deliveries[-1][1]
        self.server.data={'enumain.dic':b'x\ty\n','enuroot.dic':b'x\ty\n',
                          'espmain.dic':b'x\ty\n'}
        self.server.corrupt='enuroot.dic'
        error,_=self.wait(lambda done:self.manager.configure([],True,done,repository='alternative'))
        self.assertIsNotNone(error);self.assertEqual(self.manager.repository,'community')
        self.assertEqual(self.deliveries[-1][1],before)
        self.assertFalse((self.cache/'alternative'/'current.json').exists())

    def test_manual_update_resolves_master_again_and_preserves_own(self):
        own=self.source('user.dic',b'Own\tvalue\n')
        self.wait(lambda done:self.manager.set_sources([own],done))
        self.manager.set_enabled(True)
        error,details=self.wait(self.manager.refresh)
        self.assertIsNone(error);self.assertEqual(details['community_commit'],'1'*40)
        self.server.commit='2'*40
        self.server.data['DEUmain.dic']+=b'NewWord\tnew value\n'
        error,details=self.wait(self.manager.refresh)
        self.assertIsNone(error);self.assertEqual(details['community_commit'],'2'*40)
        directory=self.deliveries[-1][1]
        self.assertIn(b'NewWord\tnew value',(directory/'DEUmain.dic').read_bytes())
        self.assertIn(b'Own\tvalue',(directory/'DEUmain.dic').read_bytes())
        self.assertEqual(json.loads((self.cache/'current.json').read_text())['commit'],'2'*40)

    def test_update_counts_unique_new_keys_without_subtracting_removed_or_modified(self):
        own=self.source('one.dic', b'Keep\told\nDelete\told\nDuplicate\tfirst\nDuplicate\tsecond\n')
        root=self.source('root.dic', b'READ\told\n',volume=1)
        before,_=merge_sources(None,[own,root],self.cache)
        Path(own.path).write_bytes(b'Keep\tchanged\nDuplicate\tsecond\nAdded\tnew\nAdded\tnewer\n')
        Path(root.path).write_bytes(b'read\tchanged\nNEW\troot\n')
        after,_=merge_sources(None,[own,root],self.cache)
        self.assertEqual(dictionary_update_counts(before,after),
                         {'compared':True,'added':2,'total':5,'added_files':0,'total_files':2})
        self.assertEqual(dictionary_update_counts(None,after),
                         {'compared':False,'added':5,'total':5,'added_files':2,'total_files':2})
        self.assertEqual(dictionary_update_counts(after,after)['added'],0)

    def test_update_counts_new_files_without_subtracting_removed_files(self):
        german=self.source('german.dic',b'Keep\told\n')
        old_english=self.source('old-english.dic',b'Old\treading\n',0x10000)
        french=self.source('french.dic',b'New\treading\n',0x30000)
        before,_=merge_sources(None,[german,old_english],self.cache)
        after,_=merge_sources(None,[german,french],self.cache)
        counts=dictionary_update_counts(before,after)
        self.assertEqual((counts['added'],counts['added_files'],counts['total_files']),(1,1,2))
        self.assertEqual(dictionary_update_counts(after,after)['added_files'],0)

    def test_manual_refresh_reports_source_additions_and_unchanged_revision(self):
        self.wait(lambda done:self.manager.configure([],True,done))
        self.server.commit='2'*40
        self.server.data['DEUmain.dic']+=b'UniqueNewWordHere\treading\nUniqueNewWordHere\tnew reading\n'
        self.server.data['ENUmain.dic']+=b'UniqueEnglishNewWord\treading\n'
        error,details=self.wait(self.manager.refresh)
        self.assertIsNone(error)
        self.assertEqual(details['dictionary_update']['added'],2)
        self.assertTrue(details['dictionary_update']['compared'])
        self.assertEqual(details['update_source'],'community')
        self.assertTrue(details['remote_changed'])
        error,details=self.wait(self.manager.refresh)
        self.assertIsNone(error)
        self.assertEqual(details['dictionary_update']['added'],0)
        self.assertFalse(details['remote_changed'])

    def test_background_update_reports_new_source_once(self):
        notices=[]
        self.manager.on_update=lambda revision,details:notices.append(details)
        self.wait(lambda done:self.manager.configure([],True,done))
        self.server.commit='3'*40
        self.server.data['DEUmain.dic']+=b'BackgroundNewWord\treading\n'
        self.manager.set_enabled(True)
        self.until(lambda: len(notices)==1)
        self.assertEqual(notices[0]['dictionary_update']['added'],1)
        self.assertTrue(notices[0]['remote_changed'])
        self.wait(self.manager.refresh)
        self.assertEqual(len(notices),1)

    def test_reload_changed_local_file_without_network(self):
        own=self.source('user.dic',b'Own\tone\n')
        self.wait(lambda done:self.manager.set_sources([own],done))
        old=self.deliveries[-1][1]
        Path(own.path).write_bytes(b'Own\ttwo\n')
        error,_=self.wait(self.manager.refresh)
        self.assertIsNone(error);self.assertNotEqual(self.deliveries[-1][1],old)
        self.assertEqual((old/'DEUmain.dic').read_bytes(),b'Own\tone\n')
        self.assertEqual((self.deliveries[-1][1]/'DEUmain.dic').read_bytes(),b'Own\ttwo\n')

    def test_installed_files_follow_master_and_keep_editor_changes(self):
        edited = self.bundle / 'DEUmain.dic'
        edited.write_bytes(b'Own\tlocal version\n')
        latest = b'Word\tlatest value\n'
        self.server.data['ENUmain.dic'] = latest
        self.manager.set_enabled(True)
        error, _ = self.wait(self.manager.refresh)
        self.assertIsNone(error)
        self.assertEqual((self.bundle / 'ENUmain.dic').read_bytes(), latest)
        self.assertEqual(edited.read_bytes(), b'Own\tlocal version\n')
        active = self.deliveries[-1][1]
        self.assertEqual((active / 'ENUmain.dic').read_bytes(), latest)
        self.assertEqual((active / 'DEUmain.dic').read_bytes(), edited.read_bytes())

    def test_editor_cannot_change_an_already_delivered_snapshot(self):
        self.wait(lambda done:self.manager.configure([], True, done))
        active = self.deliveries[-1][1]
        self.assertNotEqual(active, self.bundle)
        before = (active / 'DEUmain.dic').read_bytes()
        (self.bundle / 'DEUmain.dic').write_bytes(b'Own\tchanged\n')
        self.until(lambda:self.deliveries[-1][1] != active)
        self.assertEqual((active / 'DEUmain.dic').read_bytes(), before)
        self.assertEqual((self.deliveries[-1][1] / 'DEUmain.dic').read_bytes(), b'Own\tchanged\n')

    def test_source_settings_survive_outside_the_addon_cache(self):
        own = self.source('own.dic', b'Own\tvalue\n')
        legacy = self.root / 'legacy-sources.json'
        legacy.write_text(json.dumps({'version':1,'sources':[own.record()]}))
        settings = self.root / 'reloqCDictionaries.json'
        cache = self.bundle / '.cache'
        manager = DictionaryManager(self.bundle, cache, lambda r,p:None, self.errors.append,
            settings_path=settings, legacy_settings=legacy)
        self.addCleanup(manager.close)
        self.assertEqual(manager.sources, (own,))
        self.assertEqual(load_sources(cache, settings_path=settings), (own,))
        self.assertFalse(cache.exists())
        self.assertTrue(legacy.is_file())

    def test_discover_edit_replace_and_remove_installed_folder_files(self):
        bundle = self.root / 'bundled'
        shutil.copytree(R / 'data/community', bundle)
        self.manager.bundled = bundle
        self.wait(lambda done: self.manager.configure([], True, done))
        self.server.calls.clear()  # Switching on fetches; local edits must not.
        initial = self.deliveries[-1][1]
        self.assertFalse((self.cache / 'dictionaries').exists())
        path = bundle / 'FINmain.dic'
        path.write_bytes(b'Own\tone\n')
        self.until(lambda: self.deliveries[-1][1] != initial)
        first = self.deliveries[-1][1]
        self.assertEqual((first / path.name).read_bytes(), path.read_bytes())
        replacement = path.with_suffix('.new')
        replacement.write_bytes(b'Own\ttwo\n')
        replacement.replace(path)
        self.until(lambda: self.deliveries[-1][1] != first)
        self.assertEqual((self.deliveries[-1][1] / path.name).read_bytes(), b'Own\ttwo\n')
        path.unlink()
        self.until(lambda: self.deliveries[-1][1] != first and
                   not (self.deliveries[-1][1] / path.name).exists())
        self.assertFalse(self.server.calls)
        self.assertFalse(self.errors)

    def test_edit_bundled_volume_with_and_without_verified_cached_update(self):
        bundle = self.root / 'bundled'
        shutil.copytree(R / 'data/community', bundle)
        self.manager.bundled = bundle
        self.wait(lambda done: self.manager.configure([], True, done))
        initial = self.deliveries[-1][1]
        original_root = (bundle / 'DEURoot.dic').read_bytes()
        (bundle / 'DEUmain.dic').write_bytes(b'Own\tlocal version\n')
        self.until(lambda: self.deliveries[-1][1] != initial)
        current = self.deliveries[-1][1]
        self.assertEqual((current / 'DEUmain.dic').read_bytes(), b'Own\tlocal version\n')
        self.assertEqual(sorted((current / 'DEURoot.dic').read_bytes().splitlines()),
                         sorted(original_root.splitlines()))
        self.wait(self.manager.refresh)
        current = self.deliveries[-1][1]
        self.assertEqual((current / 'DEUmain.dic').read_bytes(), b'Own\tlocal version\n')
        self.assertTrue((current / 'ENURoot.dic').is_file())
        second = bundle / 'DEUmain.dic'
        second.write_bytes(b'Own\tnext local version\n')
        self.until(lambda: self.deliveries[-1][1] != current)
        self.assertEqual((self.deliveries[-1][1] / second.name).read_bytes(), b'Own\tnext local version\n')
        self.assertFalse(self.errors)

    def until(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            threading.Event().wait(0.005)
        self.assertTrue(predicate(), 'automatic dictionary reload did not finish')

    def test_live_edits_and_atomic_editor_replacements_without_network(self):
        own = self.source('user.dic', b'Own\tone\n')
        error, _ = self.wait(lambda done: self.manager.configure([own], True, done))
        self.server.calls.clear()  # Switching on fetches; local edits must not.
        self.assertIsNone(error)
        before = self.deliveries[-1][1]
        Path(own.path).write_bytes(b'Own\ttwo\n')
        self.until(lambda: self.deliveries[-1][1] != before)
        second = self.deliveries[-1][1]
        self.assertIn(b'Own\ttwo\n', (second/'DEUmain.dic').read_bytes())
        replacement = self.root/'editor-temporary'
        replacement.write_bytes(b'Own\tnew\n')
        replacement.replace(own.path)
        self.until(lambda: self.deliveries[-1][1] != second)
        self.assertIn(b'Own\tnew\n', (self.deliveries[-1][1]/'DEUmain.dic').read_bytes())
        self.assertIn(b'Own\tone\n', (before/'DEUmain.dic').read_bytes())
        self.assertFalse(self.server.calls)
        self.assertFalse(self.errors)

    def test_live_invalid_or_missing_file_keeps_last_valid_data_and_recovers(self):
        own = self.source('user.dic', b'Own\tone\n')
        self.wait(lambda done: self.manager.set_sources([own], done))
        before = self.deliveries[-1][1]
        Path(own.path).write_bytes(b'Own\tbroken\0\n')
        self.until(lambda: len(self.errors) == 1)
        self.assertEqual(self.deliveries[-1][1], before)
        Path(own.path).unlink()
        self.until(lambda: len(self.errors) == 2)
        self.assertEqual(self.deliveries[-1][1], before)
        Path(own.path).write_bytes(b'Own\tvalid again\n')
        self.until(lambda: self.deliveries[-1][1] != before)
        self.assertEqual((self.deliveries[-1][1]/'DEUmain.dic').read_bytes(), b'Own\tvalid again\n')
        self.assertEqual(self.manager.sources, (own,))
        self.assertEqual(load_sources(self.cache), (own,))

    def test_live_monitor_stops_when_closed_and_waits_for_foreground_refresh(self):
        own = self.source('user.dic', b'Own\tone\n')
        self.wait(lambda done: self.manager.configure([own], True, done))
        self.server.calls.clear()
        self.server.block = threading.Event()
        self.manager.refresh()
        revision = self.manager._revision
        self.until(lambda: bool(self.server.calls))
        Path(own.path).write_bytes(b'Own\ttwo\n')
        self.assertEqual(self.manager._revision, revision)
        self.server.block.set()
        self.until(lambda: self.manager._working_revision is None)
        self.until(lambda: b'Own\ttwo\n' in (self.deliveries[-1][1]/'DEUmain.dic').read_bytes())
        thread = self.manager._watch_thread
        self.manager.close()
        thread.join(2)
        self.assertFalse(thread.is_alive())

    def test_combined_configuration_has_one_revision_and_validates_atomically(self):
        own = self.source('user.dic', b'Own\tone\n')
        revision = self.manager._revision
        error, _ = self.wait(lambda done: self.manager.configure([own], True, done))
        self.assertIsNone(error)
        self.assertEqual(self.manager._revision, revision+1)
        self.assertEqual(load_sources(self.cache), (own,))
        self.assertTrue((self.deliveries[-1][1]/'ENURoot.dic').is_file())
        from _reloq_dictionary_manager import validate_sources
        validate_sources([own])
        bad = self.source('bad.dic', b'Own\tbad\0\n')
        with self.assertRaises(ValueError):
            validate_sources([bad])
        self.assertEqual(self.manager.sources, (own,))

    def test_bad_source_rolls_back_preferences_and_active_data(self):
        own=self.source('user.dic',b'Own\tone\n')
        self.wait(lambda done:self.manager.set_sources([own],done))
        old=self.deliveries[-1][1];settings=(self.cache/'sources.json').read_bytes()
        bad=self.source('bad.dic',b'bad\tzero\0\n')
        error,_=self.wait(lambda done:self.manager.set_sources([bad],done))
        self.assertIsInstance(error,ValueError)
        self.assertEqual(self.manager.sources,(own,));self.assertEqual(self.deliveries[-1][1],old)
        self.assertEqual((self.cache/'sources.json').read_bytes(),settings)

    def test_offline_update_keeps_complete_current_set(self):
        self.manager.set_enabled(True)
        self.wait(self.manager.refresh)
        pointer=(self.cache/'current.json').read_bytes()
        def offline(*args,**kwargs):raise URLError('offline')
        self.manager.fetch=offline
        error,_=self.wait(self.manager.refresh)
        self.assertIsInstance(error,URLError)
        self.assertEqual((self.cache/'current.json').read_bytes(),pointer)
        self.assertTrue(self.deliveries[-1][1].is_dir())

    def test_off_and_close_discard_late_publication(self):
        gate=threading.Event();self.server.block=gate
        self.manager.set_enabled(True)
        self.manager.set_enabled(False)
        self.manager.close();gate.set()
        for thread in threading.enumerate():
            if thread.name=='Eloquence dictionary update':thread.join(10)
        self.assertIsNone(self.deliveries[-1][1])
        self.assertFalse((self.cache/'current.json').exists())

    def test_validation_and_corrupt_preferences(self):
        with self.assertRaises(ValueError):DictionarySource('relative.dic',0x40000,0)
        with self.assertRaises(ValueError):DictionarySource(str(self.root/'x'),0,0)
        with self.assertRaises(ValueError):DictionarySource(str(self.root/'x'),0x40000,3)
        self.cache.mkdir(exist_ok=True);(self.cache/'sources.json').write_text('{bad')
        manager=DictionaryManager(R/'data/community',self.cache,lambda r,p:None,self.errors.append)
        self.assertEqual(manager.sources,());self.assertTrue(self.errors)
        manager.close();self.assertEqual((self.cache/'sources.json').read_text(),'{bad')

if __name__=='__main__':unittest.main()
