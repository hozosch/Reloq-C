"""Published update selection, streamed integrity and failed-transfer recovery."""
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import ast
import types
import sys
import weakref
import threading
import zipfile
from unittest.mock import patch
from dataclasses import replace
from _reloq_updates import AutomaticUpdates, check, download, select, Update, version
import _reloq_updates


class Updates(unittest.TestCase):
    def setUp(self):
        self.bytes = b'fixture package\0' * 5000
        self.asset = dict(name='reloq-c-synth-x64-0.2.197.nvda-addon',
            size=len(self.bytes), digest='sha256:' + hashlib.sha256(self.bytes).hexdigest())
        self.asset['browser_download_url'] = 'https://github.com/hozosch/Reloq-C/releases/download/v0.2.197/' + self.asset['name']
        self.feed = [{'assets': [self.asset], 'draft': False}]

    def test_published_versions_and_platform(self):
        data = [{'draft': True, 'assets': [self.asset]}, {'assets': [{**self.asset, 'name': 'other.apk'}]}]
        self.assertIsNone(select(data, '0.2.196'))
        self.assertIsNone(select([], '0.2.196'))
        self.assertIsNone(select(self.feed, '0.2.197'))
        self.assertIsNone(select(self.feed, '0.2.198'))
        self.assertEqual(select(self.feed, '0.2.196').version, '0.2.197')
        self.assertGreater(version('0.2.1000'), version('0.2.999'))
        self.assertEqual(check('0.2.196', fetch=lambda *a, **kw: io.BytesIO(json.dumps(self.feed).encode())),
                         select(self.feed, '0.2.196'))

    def test_windows_and_linux_packages_never_replace_each_other(self):
        linux_name = 'reloq-c-synth-linux-x64-0.2.197.nvda-addon'
        linux = {**self.asset, 'name': linux_name, 'browser_download_url':
                 'https://github.com/hozosch/Reloq-C/releases/download/v0.2.197/' + linux_name}
        feed = [{'assets': [linux, self.asset], 'draft': False}]
        # The test runs from the source tree, which carries no Linux library.
        self.assertEqual(_reloq_updates.installed_platform(), 'x64')
        self.assertEqual(select(feed, '0.2.196').name, self.asset['name'])
        self.assertIsNone(select([{'assets': [linux]}], '0.2.196'))
        with patch.object(_reloq_updates, 'PACKAGE', _reloq_updates.package_pattern('linux-x64')):
            self.assertEqual(select(feed, '0.2.196').name, linux_name)
            self.assertIsNone(select(self.feed, '0.2.196'))
            update = select(feed, '0.2.196')
            with tempfile.TemporaryDirectory() as directory:
                fetch = lambda *a, **kw: io.BytesIO(self.bytes)
                self.assertEqual(download(update, directory, fetch=fetch).name, linux_name)
        arm_name = 'reloq-c-synth-linux-arm64-0.2.197.nvda-addon'
        arm = {**self.asset, 'name': arm_name, 'browser_download_url':
               'https://github.com/hozosch/Reloq-C/releases/download/v0.2.197/' + arm_name}
        feed = [{'assets': [linux, arm, self.asset], 'draft': False}]
        with patch.object(_reloq_updates, 'PACKAGE', _reloq_updates.package_pattern('linux-arm64')):
            self.assertEqual(select(feed, '0.2.196').name, arm_name)
            self.assertIsNone(select([{'assets': [linux, self.asset]}], '0.2.196'))
        with patch.object(_reloq_updates, 'PACKAGE', _reloq_updates.package_pattern('linux-x64')):
            self.assertEqual(select(feed, '0.2.196').name, linux_name)
        with self.assertRaises(ValueError):
            _reloq_updates.package_pattern('arm64')

    def test_linux_architecture_comes_from_the_packaged_library(self):
        header = bytearray(64)
        header[:6] = b'\x7fELF\x02\x01'
        with tempfile.TemporaryDirectory() as directory:
            module = Path(directory) / '_reloq_updates.py'
            library = module.with_name('libreloq_eci.so')
            with patch.object(_reloq_updates, '__file__', str(module)), \
                    patch.object(_reloq_updates.sys, 'platform', 'linux'):
                self.assertEqual(_reloq_updates.installed_platform(), 'x64')
                for machine, expected in ((62, 'linux-x64'), (183, 'linux-arm64')):
                    header[18:20] = machine.to_bytes(2, 'little')
                    library.write_bytes(bytes(header))
                    self.assertEqual(_reloq_updates.installed_platform(), expected)

    def test_development_build_waits_for_matching_stable_release(self):
        def feed(number):
            name = f'reloq-c-synth-x64-{number}.nvda-addon'
            return [{'assets': [{**self.asset, 'name': name, 'browser_download_url':
                f'https://github.com/hozosch/Reloq-C/releases/download/v{number}/{name}'}]}]
        self.assertIsNone(select(feed('1.0.1'), '1.0.2-dev1'))
        self.assertIsNone(select(feed('1.0.2-dev2'), '1.0.2-dev1'))
        self.assertEqual(select(feed('1.0.2'), '1.0.2-dev1').version, '1.0.2')
        self.assertIsNone(select(feed('1.0.2'), '1.0.2'))
        self.assertIsNone(select(feed('1.0.2'), '1.1.0-rc1'))
        self.assertEqual(select(feed('1.1.0'), '1.1.0-rc1').version, '1.1.0')

    def test_release_notes_cover_skipped_versions_and_hide_build_markers(self):
        def release(number, body, **kwargs):
            name = f'reloq-c-synth-x64-{number}.nvda-addon'
            asset = {**self.asset, 'name': name, 'browser_download_url':
                     f'https://github.com/hozosch/Reloq-C/releases/download/v{number}/{name}'}
            return {'assets': [asset], 'body': body, **kwargs}
        feed = [release('0.2.197', '# ReLoq C 0.2.197\r\n\r\nNewest fixes.\r\n<!-- ReLoq-C build:1700000600 -->'),
                release('0.2.196', '# ReLoq C 0.2.196\n\nEarlier changes.'),
                release('0.2.195', 'Already installed.'),
                release('0.2.198', 'Not published.', draft=True)]
        update = select(feed, '0.2.195')
        self.assertEqual(update.version, '0.2.197')
        self.assertIn('Newest fixes.', update.release_notes)
        self.assertIn('Earlier changes.', update.release_notes)
        self.assertNotIn('Already installed.', update.release_notes)
        self.assertNotIn('Not published.', update.release_notes)
        self.assertNotIn('ReLoq-C build:', update.release_notes)
        self.assertLess(update.release_notes.index('Newest fixes.'), update.release_notes.index('Earlier changes.'))
        self.assertEqual(select(feed, '0.2.196').release_notes, 'ReLoq C 0.2.197\n\nNewest fixes.')
        self.assertEqual(select([release('0.2.197', None)], '0.2.196').release_notes, '')
        self.assertEqual(select([release('0.2.197', '<!-- hidden -->')], '0.2.196').release_notes, '')
        with tempfile.TemporaryDirectory() as folder:
            path = download(update, folder, fetch=lambda *a, **kw: io.BytesIO(self.bytes))
            self.assertEqual(path.read_bytes(), self.bytes)

    def test_metadata_rejects_wrong_source_or_missing_integrity(self):
        for values in [dict(digest=None), dict(digest='sha1:' + '0'*40), dict(size=0),
                       dict(size=130*1024*1024), dict(size=True),
                       dict(browser_download_url=self.asset['browser_download_url'].replace('github.com', 'example.net')),
                       dict(browser_download_url=self.asset['browser_download_url'].replace('/hozosch/', '/someone/'))]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                select([{'assets': [{**self.asset, **values}]}], '0.2.196')

    def test_older_version_numbers_with_stable_filename(self):
        name = 'reloq-c-synth-x64-1.0.0.nvda-addon'
        asset = {**self.asset, 'name': name, 'browser_download_url':
                 'https://github.com/hozosch/Reloq-C/releases/download/v1.0/' + name}
        for installed in ('0.2.192', '0.2.204', '0.2.205'):
            self.assertEqual(select([{'assets': [asset]}], installed).version, '1.0.0')
        self.assertIsNone(select([{'assets': [asset]}], '1.0.0'))

    def test_version_ordering_for_stable_filename(self):
        name = 'reloq-c-synth-x64-1.0.1.nvda-addon'
        asset = {**self.asset, 'name': name, 'browser_download_url':
                 'https://github.com/hozosch/Reloq-C/releases/download/v1.0.1/' + name}
        self.assertEqual(select([{'assets': [asset]}], '1.0.0').version, '1.0.1')
        self.assertIsNone(select([{'assets': [asset]}], '1.0.1'))

    def test_132_is_an_update_even_for_legacy_131_without_build_date(self):
        name = 'reloq-c-synth-x64-1.3.2.nvda-addon'
        asset = {**self.asset, 'name': name, 'browser_download_url':
                 'https://github.com/hozosch/Reloq-C/releases/download/v1.3.2/' + name}
        self.assertEqual(select([{'assets': [asset]}], '1.3.1', 0).version, '1.3.2')
        self.assertIsNone(select([{'assets': [asset]}], '1.3.2', 0))

    def test_same_version_requires_a_later_build_marker(self):
        asset = self.asset
        old = {'body': '<!-- ReLoq-C build:1700000000 -->', 'assets': [asset]}
        new = {'body': 'Release notes\n\n<!-- ReLoq-C build:1700000600 -->', 'assets': [asset]}
        self.assertIsNone(select([old], '0.2.197', 1700000000))
        self.assertEqual(select([new], '0.2.197', 1700000000).build_epoch, 1700000600)
        self.assertEqual(select([new, old], '0.2.197', 1699999999).build_epoch, 1700000600)
        self.assertEqual(select([{**new, 'body': new['body'].replace('\n', '\r\n')}],
                                '0.2.197', 1700000000).build_epoch, 1700000600)
        self.assertIsNone(select([new], '0.2.197', 0))
        self.assertIsNone(select([{'body': '', 'assets': [asset]}], '0.2.197', 1700000000))
        duplicate = new['body'] + '\n<!-- ReLoq-C build:1700000700 -->'
        self.assertIsNone(select([{'body': duplicate, 'assets': [asset]}], '0.2.197', 1700000000))
        self.assertIsNone(select([{'body': '<!-- ReLoq-C build:999999999999 -->', 'assets': [asset]}], '0.2.197', 1700000000))
        candidate = select([new], '0.2.197', 1700000000)
        self.assertEqual(candidate.identity, '0.2.197@1700000600')
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(download(candidate, folder, fetch=lambda *a, **kw: io.BytesIO(self.bytes)).read_bytes(), self.bytes)

    def test_installed_build_is_read_from_addon_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            module = root / 'synthDrivers/reloqC/_reloq_updates.py'
            module.parent.mkdir(parents=True)
            (root / 'doc').mkdir()
            metadata = root / 'doc/source.json'
            with patch.object(_reloq_updates, '__file__', str(module)):
                self.assertEqual(_reloq_updates.installed_build_epoch(), 0)
                metadata.write_text(json.dumps({'build_epoch': 1700000000}))
                self.assertEqual(_reloq_updates.installed_build_epoch(), 1700000000)
                metadata.write_text(json.dumps({'build_epoch': True}))
                self.assertEqual(_reloq_updates.installed_build_epoch(), 0)

    def test_streamed_download_then_reject_corrupt_truncated_and_oversized(self):
        update = select(self.feed, '0.2.196')
        with tempfile.TemporaryDirectory() as folder:
            target = download(update, folder, fetch=lambda *a, **kw: io.BytesIO(self.bytes))
            self.assertEqual(target.read_bytes(), self.bytes)
            for data in (self.bytes[:-1], self.bytes+b'x', self.bytes.replace(b'fixture', b'corrupt')):
                with self.subTest(length=len(data)), self.assertRaises(ValueError):
                    download(update, folder, fetch=lambda *a, **kw: io.BytesIO(data))
                self.assertEqual(target.read_bytes(), self.bytes)
                self.assertFalse(Path(str(target)+'.part').exists())
            with self.assertRaises(ValueError):
                download(replace(update, name='../escape.nvda-addon'), folder)

    def test_automatic_check_is_background_stoppable_and_obeys_setting(self):
        arrived = threading.Event()
        calls = []
        enabled = [False]
        candidate = select(self.feed, '0.2.196')
        def fetch(installed):
            calls.append(installed)
            return candidate
        service = AutomaticUpdates('0.2.196', lambda: enabled[0],
                                   lambda value: arrived.set(), fetch=fetch,
                                   startup_delay=0, interval=.02)
        service.start()
        self.assertFalse(arrived.wait(.06))
        self.assertEqual(calls, [])
        enabled[0] = True
        self.assertTrue(arrived.wait(1))
        service.stop()
        service.thread.join(1)
        self.assertFalse(service.thread.is_alive())
        self.assertTrue(calls and all(value == '0.2.196' for value in calls))
        self.assertIsNone(select([{'prerelease': True, 'assets': [self.asset]}], '0.2.196'))

    def test_settings_check_download_and_native_installer_handoff(self):
        source = Path(__file__).resolve().parents[1] / 'addon/synth/globalPlugins/reloqCDictionaries/__init__.py'
        tree = ast.parse(source.read_text())
        panel_code = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'EloquenceSettingsPanel')
        class Control:
            def Enable(self, value): self.enabled = value
            def SetLabel(self, value): self.label = value
        class Thread:
            def __init__(self, *, target, **kw): self.target = target
            def start(self): self.target()
        cases = ((False, False, False, 'success'), (True, False, False, 'success'),
                 (False, True, False, 'success'), (False, False, True, 'success'),
                 (False, False, False, 'cancel'), (False, False, False, 'error'),
                 (False, False, False, 'close_during_install'))
        for wrong_identity, closed, corrupt, outcome in cases:
            with self.subTest(wrong_identity=wrong_identity, closed=closed, corrupt=corrupt, outcome=outcome):
                output = io.BytesIO()
                with zipfile.ZipFile(output, 'w') as archive:
                    archive.writestr('manifest.ini', json.dumps(dict(name='other' if wrong_identity else 'reloqC', version='0.2.197')))
                data = output.getvalue()
                asset = {**self.asset, 'size': len(data), 'digest': 'sha256:' + hashlib.sha256(data).hexdigest()}
                candidate = select([{'assets': [asset]}], '0.2.196')
                paths, installed, prompts, pending = [], [], [], []
                def transfer(update, folder):
                    path = download(update, folder, fetch=lambda *a, **kw: io.BytesIO(data + b'x' if corrupt else data))
                    paths.append(path)
                    return path
                def bundle(path):
                    with zipfile.ZipFile(path) as archive:
                        return types.SimpleNamespace(manifest=json.loads(archive.read('manifest.ini')))
                adapter = types.ModuleType('synthDrivers.reloqC')
                adapter._reloq_updates = types.SimpleNamespace(check=lambda v: candidate, download=transfer)
                install_module = types.ModuleType('gui.addonGui')
                def native_install(parent, path):
                    self.assertTrue(Path(path).is_file())
                    installed.append(path)
                    if outcome == 'error':
                        raise RuntimeError('installation failed')
                    if outcome == 'close_during_install':
                        panel.closing = True
                    return outcome != 'cancel'
                def prompt_restart():
                    # The staged file is no longer needed after installAddon
                    # returns, before the queued native dialog is displayed.
                    self.assertTrue(all(not path.exists() for path in paths))
                    prompts.append('restart')
                def flush():
                    while pending:
                        function, args = pending.pop(0)
                        function(*args)
                install_module.installAddon = native_install
                install_module.promptUserForRestart = prompt_restart
                modules = {'synthDrivers': types.ModuleType('synthDrivers'), 'synthDrivers.reloqC': adapter,
                           'gui': types.ModuleType('gui'), 'gui.addonGui': install_module}
                environment = dict(SettingsPanel=object, _=lambda s: s, weakref=weakref, tempfile=tempfile,
                    threading=types.SimpleNamespace(Thread=Thread), addonHandler=types.SimpleNamespace(AddonBundle=bundle),
                    wx=types.SimpleNamespace(CallAfter=lambda fn, *args: pending.append((fn, args))),
                    ui=types.SimpleNamespace(message=lambda s: None), show_update_dialog=lambda parent, update: False)
                exec(compile(ast.Module(body=[panel_code], type_ignores=[]), str(source), 'exec'), environment)
                panel = environment['EloquenceSettingsPanel']()
                panel.package_update = None; panel.package_pending = False; panel.closing = False
                panel.installed_name = 'reloqC'; panel.installed_version = '0.2.196'
                panel.package_button = Control(); panel.package_status = Control()
                with patch.dict(sys.modules, modules):
                    panel.on_package_update(None)
                    flush()
                    self.assertEqual(panel.package_update, candidate)
                    panel.closing = closed
                    panel.on_package_update(None)
                    flush()
                self.assertEqual(len(installed), 0 if wrong_identity or closed or corrupt else 1)
                expected_prompt = not (wrong_identity or closed or corrupt) and outcome in ('success', 'close_during_install')
                self.assertEqual(len(prompts), int(expected_prompt))
                self.assertTrue(all(not path.exists() for path in paths))

    def test_automatic_offer_checks_consent_and_package_identity(self):
        source = Path(__file__).resolve().parents[1] / 'addon/synth/globalPlugins/reloqCDictionaries/__init__.py'
        tree = ast.parse(source.read_text())
        code = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'GlobalPlugin')
        class Thread:
            def __init__(self, *, target, **kwargs): self.target = target
            def start(self): self.target()
        cases = ((True,False,False,True,'success'), (False,False,False,True,'success'),
                 (True,True,False,True,'success'), (True,False,True,True,'success'),
                 (True,False,False,False,'success'), (True,False,False,True,'cancel'),
                 (True,False,False,True,'error'), (True,False,False,True,'close_during_install'))
        for consent, wrong_identity, corrupt, enabled, outcome in cases:
            with self.subTest(consent=consent, identity=wrong_identity, corrupt=corrupt, enabled=enabled, outcome=outcome):
                output=io.BytesIO()
                with zipfile.ZipFile(output,'w') as archive:
                    archive.writestr('manifest.ini',json.dumps(dict(
                        name='wrong' if wrong_identity else 'reloqC',version='0.2.197')))
                data=output.getvalue()
                asset={**self.asset,'size':len(data),'digest':'sha256:'+hashlib.sha256(data).hexdigest()}
                candidate=select([{'assets':[asset]}],'0.2.196')
                installed=[];messages=[];offers=[];paths=[];prompts=[];pending=[]
                def transfer(update,folder):
                    path=download(update,folder,fetch=lambda *a,**kw:io.BytesIO(data+b'x' if corrupt else data))
                    paths.append(path);return path
                def bundle(path):
                    with zipfile.ZipFile(path) as archive:
                        return types.SimpleNamespace(manifest=json.loads(archive.read('manifest.ini')))
                adapter=types.ModuleType('synthDrivers.reloqC')
                adapter._reloq_updates=types.SimpleNamespace(download=transfer)
                installer=types.ModuleType('gui.addonGui')
                def native_install(parent,path):
                    self.assertTrue(Path(path).is_file())
                    installed.append(path)
                    if outcome == 'error':raise RuntimeError('installation failed')
                    if outcome == 'close_during_install':plugin._closed=True
                    return outcome != 'cancel'
                def prompt_restart():
                    self.assertTrue(all(not path.exists() for path in paths))
                    prompts.append('restart')
                def flush():
                    while pending:
                        function,args=pending.pop(0)
                        function(*args)
                installer.installAddon=native_install
                installer.promptUserForRestart=prompt_restart
                gui=types.ModuleType('gui');gui.mainFrame=object()
                gui.messageBox=lambda message,*a,**kw:messages.append(message) or (1 if consent else 0)
                wx=types.SimpleNamespace(CallAfter=lambda f,*a:pending.append((f,a)),YES=1,YES_NO=2,ICON_QUESTION=4,OK=8,ICON_ERROR=16)
                environment=dict(globalPluginHandler=types.SimpleNamespace(GlobalPlugin=object),_=lambda s:s,
                    wx=wx,gui=gui,config=types.SimpleNamespace(conf={'reloqCUpdates':{'automatic':enabled,'lastOffered':''}}),
                    threading=types.SimpleNamespace(Thread=Thread),tempfile=tempfile,
                    addonHandler=types.SimpleNamespace(AddonBundle=bundle),ui=types.SimpleNamespace(message=lambda s:None),
                    show_update_dialog=lambda parent, update, **kw: offers.append((update,kw)) or consent)
                modules={'synthDrivers':types.ModuleType('synthDrivers'),'synthDrivers.reloqC':adapter,
                         'gui':gui,'gui.addonGui':installer}
                exec(compile(ast.Module(body=[code],type_ignores=[]),str(source),'exec'),environment)
                plugin=environment['GlobalPlugin'].__new__(environment['GlobalPlugin'])
                plugin._closed=False;plugin._offered=set();plugin._addon_name='reloqC'
                with patch.dict(sys.modules,modules):
                    plugin._offer_update(candidate)
                    flush()
                    plugin._offer_update(candidate)
                self.assertEqual(len(installed),1 if consent and not wrong_identity and not corrupt and enabled else 0)
                expected_prompt=consent and not wrong_identity and not corrupt and enabled and outcome in ('success','close_during_install')
                self.assertEqual(len(prompts),int(expected_prompt))
                self.assertTrue(all(not path.exists() for path in paths))
                self.assertEqual(len(offers), int(enabled))
                if enabled:
                    self.assertIs(offers[0][0], candidate)
                    self.assertTrue(offers[0][1]['background'])

    def test_manual_update_dialog_accepts_or_defers_without_extra_click(self):
        source = Path(__file__).resolve().parents[1] / 'addon/synth/globalPlugins/reloqCDictionaries/__init__.py'
        tree = ast.parse(source.read_text())
        panel_code = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == 'EloquenceSettingsPanel')
        class Control:
            def Enable(self, value): self.enabled = value
            def SetLabel(self, value): self.label = value
        class Thread:
            def __init__(self, *, target, **kw): self.target = target
            def start(self): self.target()
        candidate = replace(select(self.feed, '0.2.196'), release_notes='A useful change.')
        for answer, close_during_dialog in ((True, False), (False, False), (True, True)):
            with self.subTest(answer=answer, close=close_during_dialog):
                calls, pending, offers = [], [], []
                def dialog(parent, update):
                    offers.append(update)
                    parent.closing = close_during_dialog
                    return answer
                def transfer(update, folder):
                    calls.append(update)
                    raise ValueError('test download')
                adapter = types.ModuleType('synthDrivers.reloqC')
                adapter._reloq_updates = types.SimpleNamespace(check=lambda v: candidate, download=transfer)
                modules = {'synthDrivers': types.ModuleType('synthDrivers'), 'synthDrivers.reloqC': adapter}
                environment = dict(SettingsPanel=object, _=lambda s: s, weakref=weakref, tempfile=tempfile,
                    threading=types.SimpleNamespace(Thread=Thread), addonHandler=types.SimpleNamespace(),
                    wx=types.SimpleNamespace(CallAfter=lambda fn, *args: pending.append((fn, args))),
                    ui=types.SimpleNamespace(message=lambda s: None), show_update_dialog=dialog)
                exec(compile(ast.Module(body=[panel_code], type_ignores=[]), str(source), 'exec'), environment)
                panel = environment['EloquenceSettingsPanel']()
                panel.package_update = None; panel.package_pending = False; panel.closing = False
                panel.installed_name = 'reloqC'; panel.installed_version = '0.2.196'
                panel.package_button = Control(); panel.package_status = Control()
                with patch.dict(sys.modules, modules):
                    panel.on_package_update(None)
                    while pending:
                        function, args = pending.pop(0)
                        function(*args)
                self.assertEqual(offers, [candidate])
                self.assertEqual(len(calls), int(answer and not close_during_dialog))
                self.assertEqual(panel.package_update, candidate)


if __name__ == '__main__':
    unittest.main()
