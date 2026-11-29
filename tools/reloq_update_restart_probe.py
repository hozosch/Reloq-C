"""Temporary offline updater probe, included only in the named test add-on."""
from pathlib import Path
import re
import sys
import types
import zipfile

import globalPluginHandler
import gui
import languageHandler
import wx


def _text(de, en):
    return de if languageHandler.getLanguage().lower().startswith('de') else en


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        self._updates = None
        self._old_check = self._old_download = None
        self._test_check = self._test_download = None
        self._menu = gui.mainFrame.sysTrayIcon.toolsMenu
        self._item = self._menu.Append(wx.ID_ANY, _text(
            'ReLoq-Update-Test vorbereiten', 'Prepare ReLoq update test'))
        gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self._prepare, self._item)

    def _restore(self):
        module = self._updates
        if module is None:
            return
        if module.check is self._test_check:
            module.check = self._old_check
        if module.download is self._test_download:
            module.download = self._old_download
        self._updates = None

    def _prepare(self, event):
        from synthDrivers.reloqC import _reloq_updates
        from gui.settingsDialogs import NVDASettingsDialog
        from globalPlugins.reloqCDictionaries import EloquenceSettingsPanel

        self._restore()
        self._updates = _reloq_updates
        self._old_check, self._old_download = _reloq_updates.check, _reloq_updates.download
        candidate = types.SimpleNamespace(version='2.1.4-dev26', identity='2.1.4-dev26')

        def check(installed, **kwargs):
            return candidate

        def download(update, directory):
            try:
                if update is not candidate:
                    raise ValueError('Unexpected test update')
                root = Path(__file__).resolve().parents[1]
                platform = 'linux-x64' if sys.platform.startswith('linux') else 'x64'
                target = Path(directory) / f'reloq-c-synth-{platform}-2.1.4-dev26.nvda-addon'
                with zipfile.ZipFile(target, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
                    for path in sorted(root.rglob('*')):
                        if not path.is_file() or path.is_symlink() or '__pycache__' in path.parts:
                            continue
                        name = path.relative_to(root).as_posix()
                        if name == 'globalPlugins/reloqUpdateRestartProbe.py' or name.endswith('.pyc'):
                            continue
                        data = path.read_bytes()
                        if name == 'manifest.ini':
                            text = data.decode('utf8')
                            text, count = re.subn(r'(?m)^version[ \t]*=[ \t]*"2\.1\.4-dev25"[ \t]*(?=\r?$)',
                                                  'version = "2.1.4-dev26"', text)
                            if count != 1:
                                raise ValueError('Unexpected installed test version')
                            data = text.encode('utf8')
                        archive.writestr(name, data)
                return target
            finally:
                # The real updater is active again as soon as the local test
                # package has been made, even if installation is cancelled.
                self._restore()

        self._test_check, self._test_download = check, download
        _reloq_updates.check, _reloq_updates.download = check, download
        gui.messageBox(_text(
            'Der lokale Update-Test ist vorbereitet. In den gleich geöffneten Eloquence-Einstellungen '
            'wähle „Nach Add-on-Updates suchen“ und danach „Update herunterladen und installieren“. '
            'Der Test nutzt eine lokale Kopie und veröffentlicht nichts. Nach erfolgreichem Update '
            'und Neustart verschwindet dieser Test-Menüpunkt wieder.',
            'The local update test is ready. In the Eloquence settings, choose “Check for add-on updates” '
            'and then “Download and install update”. The test uses a local copy and publishes nothing. '
            'After the update and restart this temporary test menu item disappears.'),
            _text('ReLoq-Update-Test', 'ReLoq update test'), wx.OK | wx.ICON_INFORMATION,
            parent=gui.mainFrame)
        wx.CallAfter(gui.mainFrame.popupSettingsDialog, NVDASettingsDialog, EloquenceSettingsPanel)

    def terminate(self):
        self._restore()
        try:
            gui.mainFrame.sysTrayIcon.Unbind(wx.EVT_MENU, source=self._item)
            self._menu.Remove(self._item)
        finally:
            super().terminate()
