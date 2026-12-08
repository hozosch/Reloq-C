"""Temporary offline preview of the update dialog for a developer test build."""
import types

import globalPluginHandler
import gui
import languageHandler
import wx


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        german = languageHandler.getLanguage().lower().startswith('de')
        self._menu = gui.mainFrame.sysTrayIcon.toolsMenu
        self._item = self._menu.Append(wx.ID_ANY,
            'ReLoq-Update-Dialog testen' if german else 'Test ReLoq update dialog')
        self._german = german
        gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self._show, self._item)

    def _show(self, event):
        from globalPlugins.reloqCDictionaries import show_update_dialog
        notes = ('Beispiel für den Änderungsverlauf:\n\n- Verbesserte Aussprache.\n'
                 '- Ein Update-Dialog mit direkt erreichbarem Installationsknopf.\n\n'
                 'Dies ist nur ein lokaler Test.' if self._german else
                 'Example release notes:\n\n- Improved pronunciation.\n'
                 '- An update dialog with a directly accessible install button.\n\n'
                 'This is only a local test.')
        update = types.SimpleNamespace(version='2.4.2', release_notes=notes)
        if show_update_dialog(gui.mainFrame, update, background=True):
            gui.messageBox('Dies war ein Test; es wurde nichts heruntergeladen.' if self._german else
                           'This was a test; nothing was downloaded.',
                           'ReLoq-Update-Test' if self._german else 'ReLoq update test',
                           wx.OK | wx.ICON_INFORMATION, parent=gui.mainFrame)

    def terminate(self):
        try:
            gui.mainFrame.sysTrayIcon.Unbind(wx.EVT_MENU, source=self._item)
            self._menu.Remove(self._item)
        finally:
            super().terminate()
