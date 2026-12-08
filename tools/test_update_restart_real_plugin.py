"""Exercise ReLoq's updater and NVDA's actual restart dialog in a disposable profile."""
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import traceback
import types
import zipfile

import globalPluginHandler
import wx


RESULT = Path(os.environ['RELOQ_SEGMENTATION_PROBE_RESULT'])
MODE = os.environ.get('RELOQ_UPDATE_RESTART_MODE', 'manual-yes')


class _Control:
    def Enable(self, value):
        self.enabled = value

    def SetLabel(self, value):
        self.label = value


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        self.finished = False
        self.events = []
        self.restart_calls = 0
        self.downloads = []
        wx.CallLater(1500, self.run)

    def fail(self):
        if self.finished:
            return
        self.finished = True
        RESULT.write_text(json.dumps({'ok': False, 'mode': MODE, 'events': self.events,
                                      'error': traceback.format_exc()}), encoding='utf8')

    def _make_bundle(self):
        # This probe runs inside a disposable NVDA configuration. Construct a
        # real update of the installed test add-on without any network access.
        root = Path(__file__).resolve().parents[1]
        self.workspace = tempfile.TemporaryDirectory(prefix='reloq-restart-real-')
        result = Path(self.workspace.name) / 'reloq-local-update.nvda-addon'
        with zipfile.ZipFile(result, 'w', compression=zipfile.ZIP_STORED) as out:
            for path in sorted(root.rglob('*')):
                if not path.is_file() or path.is_symlink() or '__pycache__' in path.parts:
                    continue
                name = path.relative_to(root).as_posix()
                if name == 'globalPlugins/reloqSegmentationProbe.py' or name.endswith('.pyc'):
                    continue
                data = path.read_bytes()
                if name == 'manifest.ini':
                    old = data.decode('utf8')
                    new, count = re.subn(r'(?m)^version[ \t]*=[ \t]*"[^"]+"[ \t]*(?=\r?$)',
                                         'version = "99.0.0"', old)
                    assert count == 1
                    data = new.encode('utf8')
                out.writestr(name, data)
        return result

    def run(self):
        try:
            import addonHandler
            import api
            import config
            import core
            import gui
            from gui import addonGui
            from globalPlugins import reloqCDictionaries
            from synthDrivers.reloqC import _reloq_updates

            self.addonHandler = addonHandler
            self.core, self.gui, self.addonGui = core, gui, addonGui
            self.api, self.reloq_plugin = api, reloqCDictionaries
            self.updates = _reloq_updates
            self.original_check, self.original_download = _reloq_updates.check, _reloq_updates.download
            self.original_restart = core.restart
            core.restart = lambda *args, **kwargs: setattr(self, 'restart_calls', self.restart_calls + 1)
            if MODE != 'helper-manual-yes':
                self.fixture = self._make_bundle()
                self.candidate = types.SimpleNamespace(version='99.0.0', identity='99.0.0',
                                                       release_notes='First change.\nSecond change.')
                _reloq_updates.check = lambda installed: self.candidate
                def download(update, directory):
                    assert update is self.candidate
                    destination = Path(directory) / 'reloq-local-update.nvda-addon'
                    shutil.copyfile(self.fixture, destination)
                    self.downloads.append(destination)
                    return destination
                _reloq_updates.download = download
            self.deadline = time.monotonic() + 45
            self.seen_dialogs = set()
            self.restart_seen = 0
            self.install_started = False
            self.check_started = False
            self.auto_offer_answered = False
            self.notes_focus_requested = False
            self.finish_scheduled = False
            self.pending_install = Path(__file__).resolve().parents[2] / 'reloqC.pendingInstall'
            assert not self.pending_install.exists()
            wx.CallLater(100, self.poll)

            if MODE.startswith('manual'):
                self.frame = wx.Frame(gui.mainFrame, title='ReLoq test settings')
                class Panel(wx.Panel):
                    on_package_update = reloqCDictionaries.EloquenceSettingsPanel.on_package_update
                self.panel = Panel(self.frame)
                self.panel.package_update = None
                self.panel.package_pending = False
                self.panel.closing = False
                self.panel.installed_name = 'reloqC'
                self.panel.installed_version = '2.4.1'
                self.panel.package_button = _Control()
                self.panel.package_status = _Control()
                self.frame.Show()
                self.panel.on_package_update(None)
            elif MODE == 'helper-manual-yes':
                from globalPlugins import reloqUpdateRestartProbe
                from gui.settingsDialogs import NVDASettingsDialog
                self.settings_class = NVDASettingsDialog
                self.panel_class = reloqCDictionaries.EloquenceSettingsPanel
                matches = [plugin for plugin in globalPluginHandler.runningPlugins
                           if isinstance(plugin, reloqUpdateRestartProbe.GlobalPlugin)]
                assert len(matches) == 1, 'Offline update helper did not load'
                matches[0]._prepare(None)
            elif MODE in ('automatic-no', 'automatic-decline'):
                config.conf['reloqCUpdates']['automatic'] = True
                config.conf['reloqCUpdates']['lastOffered'] = ''
                self.plugin = reloqCDictionaries.GlobalPlugin.__new__(reloqCDictionaries.GlobalPlugin)
                self.plugin._closed = False
                self.plugin._offered = set()
                self.plugin._addon_name = 'reloqC'
                self.install_started = True
                self.plugin._offer_update(self.candidate)
            else:
                raise ValueError('Unknown test mode: ' + MODE)
        except BaseException:
            self.fail()

    def poll(self):
        if self.finished:
            return
        try:
            if time.monotonic() > self.deadline:
                raise TimeoutError('Timed out waiting for the real update dialog')
            for window in wx.GetTopLevelWindows():
                if not isinstance(window, wx.Dialog) or not window.IsModal():
                    continue
                key = (window.GetHandle(), type(window), window.GetTitle())
                if key in self.seen_dialogs:
                    continue
                title = window.GetTitle()
                if isinstance(window, self.reloq_plugin.UpdateAvailableDialog):
                    current = wx.Window.FindFocus()
                    current_nvda = self.api.getFocusObject()
                    if not self.notes_focus_requested:
                        if not current or current.GetHandle() != window.install_button.GetHandle():
                            continue
                        if not current_nvda or current_nvda.name != window.install_button.GetLabel():
                            continue
                        assert window.notes.GetWindowStyleFlag() & wx.TE_READONLY
                        assert window.notes.GetName() == 'Release notes'
                        expected = 'No release notes are available.' if MODE == 'helper-manual-yes' else 'First change.\nSecond change.'
                        assert window.notes.GetValue() == expected
                        self.events.append('update-button-focused')
                        self.notes_focus_requested = True
                        window.notes.SetFocus()
                        continue
                    if not current or current.GetHandle() != window.notes.GetHandle():
                        continue
                    if not current_nvda or current_nvda.name != 'Release notes':
                        continue
                    self.events.append('release-notes-focused')
                    self.seen_dialogs.add(key)
                    self.auto_offer_answered = True
                    self.install_started = True
                    decline = MODE in ('manual-decline', 'automatic-decline')
                    window.EndModal(wx.ID_CANCEL if decline else wx.ID_OK)
                    if decline and not self.finish_scheduled:
                        self.finish_scheduled = True
                        wx.CallLater(500, self.finish)
                elif isinstance(window, self.addonGui.ConfirmAddonInstallDialog):
                    self.seen_dialogs.add(key)
                    self.events.append('install-confirmation')
                    window.EndModal(wx.NO if MODE == 'manual-cancel' else wx.YES)
                elif title == 'Restart NVDA':
                    self.seen_dialogs.add(key)
                    self.events.append('restart-question')
                    self.restart_seen += 1
                    assert self.pending_install.is_dir(), 'Update was not staged'
                    if MODE != 'helper-manual-yes':
                        assert self.downloads and all(not p.exists() for p in self.downloads), 'Temporary update was not removed'
                    window.EndModal(wx.ID_YES if MODE in ('manual-yes', 'helper-manual-yes') else wx.ID_NO)
                    if not self.finish_scheduled:
                        self.finish_scheduled = True
                        wx.CallLater(400, self.finish)
                elif title == 'Add-on Installation':
                    self.seen_dialogs.add(key)
                    self.events.append('replace-confirmation')
                    window.EndModal(wx.ID_YES)
                elif MODE == 'helper-manual-yes' and title == 'ReLoq update test':
                    self.seen_dialogs.add(key)
                    self.events.append('offline-helper')
                    window.EndModal(wx.ID_OK)
                elif title == 'Add-on updates':
                    raise AssertionError('Unexpected update error dialog')

            if MODE == 'helper-manual-yes' and not self.check_started:
                for window in wx.GetTopLevelWindows():
                    if (isinstance(window, self.settings_class) and
                            isinstance(window.currentCategory, self.panel_class)):
                        self.panel = window.currentCategory
                        self.check_started = True
                        self.events.append('actual-settings')
                        self.panel.on_package_update(None)
                        break
            if (MODE == 'manual-cancel' and self.install_started and
                    'install-confirmation' in self.events and not self.panel.package_pending and
                    not self.finish_scheduled):
                self.finish_scheduled = True
                wx.CallLater(500, self.finish)
            if not self.finished:
                wx.CallLater(100, self.poll)
        except BaseException:
            self.fail()

    def finish(self):
        try:
            assert 'update-button-focused' in self.events and 'release-notes-focused' in self.events, self.events
            if MODE in ('manual-cancel', 'manual-decline', 'automatic-decline'):
                assert self.restart_seen == 0 and self.restart_calls == 0
                assert not self.pending_install.exists()
                if MODE != 'manual-cancel':
                    assert not self.downloads, 'A declined update was downloaded'
            else:
                assert self.restart_seen == 1, self.events
                assert self.restart_calls == (1 if MODE in ('manual-yes', 'helper-manual-yes') else 0), self.events
                assert self.pending_install.is_dir()
                assert 'install-confirmation' in self.events and 'replace-confirmation' in self.events
                if MODE == 'helper-manual-yes':
                    assert 'offline-helper' in self.events and 'actual-settings' in self.events
                    assert not (self.pending_install / 'globalPlugins/reloqUpdateRestartProbe.py').exists()
            self.updates.check, self.updates.download = self.original_check, self.original_download
            self.core.restart = self.original_restart
            if hasattr(self, 'frame'):
                self.frame.Destroy()
            if hasattr(self, 'workspace'):
                self.workspace.cleanup()
            self.finished = True
            RESULT.write_text(json.dumps({'ok': True, 'mode': MODE, 'events': self.events,
                                          'restart_calls': self.restart_calls}), encoding='utf8')
        except BaseException:
            self.fail()
