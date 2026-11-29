"""Check the temporary offline update probe and its cleanup."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
import zipfile


SOURCE = Path(__file__).with_name('reloq_update_restart_probe.py')


class ProbeTest(unittest.TestCase):
    def test_offline_probe_makes_clean_update_then_restores_updater(self):
        for platform in ('win32', 'linux'):
            with self.subTest(platform=platform), tempfile.TemporaryDirectory() as td:
                root = Path(td) / 'reloqC'
                plugins = root / 'globalPlugins'
                plugins.mkdir(parents=True)
                # Test CRLF explicitly on both hosts, as well as the platform's
                # normal line endings in the rest of the installed package.
                (root / 'manifest.ini').write_bytes(b'name = "reloqC"\r\nversion = "2.1.4-dev25"\r\n')
                (root / 'engine.bin').write_bytes(b'unchanged engine')
                (plugins / 'reloqUpdateRestartProbe.py').write_text('temporary helper')
                cache = plugins / '__pycache__'
                cache.mkdir()
                (cache / 'probe.pyc').write_bytes(b'cache')

                class Base:
                    def terminate(self): pass
                class Menu:
                    def __init__(self): self.removed = []
                    def Append(self, ident, label): self.label = label; return object()
                    def Remove(self, item): self.removed.append(item)
                class Tray:
                    def __init__(self): self.toolsMenu = Menu()
                    def Bind(self, *args): pass
                    def Unbind(self, *args, **kwargs): pass
                tray = Tray()
                opened = []
                gui = types.ModuleType('gui')
                gui.mainFrame = types.SimpleNamespace(sysTrayIcon=tray,
                    popupSettingsDialog=lambda *args: opened.append(args))
                gui.messageBox = lambda *args, **kwargs: None
                wx = types.ModuleType('wx')
                wx.ID_ANY, wx.EVT_MENU, wx.OK, wx.ICON_INFORMATION = -1, object(), 1, 2
                wx.CallAfter = lambda f, *args: f(*args)
                settings = types.ModuleType('gui.settingsDialogs')
                settings.NVDASettingsDialog = object
                plugin = types.ModuleType('globalPlugins.reloqCDictionaries')
                plugin.EloquenceSettingsPanel = object
                adapter = types.ModuleType('synthDrivers.reloqC')
                original_check = lambda installed: None
                original_download = lambda update, directory: None
                updates = types.SimpleNamespace(check=original_check, download=original_download)
                adapter._reloq_updates = updates
                host = types.ModuleType('globalPluginHandler'); host.GlobalPlugin = Base
                language = types.ModuleType('languageHandler'); language.getLanguage = lambda: 'de_DE'
                modules = {'globalPluginHandler': host, 'gui': gui, 'gui.settingsDialogs': settings,
                           'wx': wx, 'languageHandler': language,
                           'globalPlugins': types.ModuleType('globalPlugins'),
                           'globalPlugins.reloqCDictionaries': plugin,
                           'synthDrivers': types.ModuleType('synthDrivers'), 'synthDrivers.reloqC': adapter}
                with patch.dict(sys.modules, modules), patch.object(sys, 'platform', platform):
                    spec = importlib.util.spec_from_file_location('reloq_update_restart_probe_test', SOURCE)
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    module.__file__ = str(plugins / 'reloqUpdateRestartProbe.py')
                    instance = module.GlobalPlugin()
                    instance._prepare(None)
                    self.assertEqual(len(opened), 1)
                    update = updates.check('2.1.4-dev25')
                    self.assertEqual(update.version, '2.1.4-dev26')
                    destination = Path(td) / 'download'
                    destination.mkdir()
                    package = updates.download(update, destination)
                    self.assertEqual(updates.check, original_check)
                    self.assertEqual(updates.download, original_download)
                    expected = 'linux-x64' if platform == 'linux' else 'x64'
                    self.assertEqual(package.name, f'reloq-c-synth-{expected}-2.1.4-dev26.nvda-addon')
                    with zipfile.ZipFile(package) as archive:
                        self.assertIsNone(archive.testzip())
                        self.assertIn(b'version = "2.1.4-dev26"', archive.read('manifest.ini'))
                        self.assertEqual(archive.read('engine.bin'), b'unchanged engine')
                        self.assertNotIn('globalPlugins/reloqUpdateRestartProbe.py', archive.namelist())
                        self.assertFalse(any('__pycache__' in name for name in archive.namelist()))
                    instance.terminate()
                    self.assertEqual(tray.toolsMenu.removed, [instance._item])


if __name__ == '__main__':
    unittest.main()
