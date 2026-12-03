"""Exercise the private diagnostic against the actual NVDA runtime."""
import json
import os
from pathlib import Path
import traceback

import api
import globalPluginHandler
import wx

RESULT = Path(os.environ['RELOQ_SEGMENTATION_PROBE_RESULT'])

class Player:
    def feed(self, data, size=None, onDone=None):
        if callable(size) and onDone is None: onDone = size
        if onDone: onDone()
    def idle(self): pass
    def pause(self, switch): pass
    def stop(self): pass
    def close(self): pass

class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        wx.CallLater(1600, self.setup)
    def fail(self):
        RESULT.write_text(json.dumps({'ok': False, 'error': traceback.format_exc()}), encoding='utf8')
    def setup(self):
        try:
            import nvwave, speech, synthDriverHandler
            import synthDrivers.reloqC as reloq
            from speech.commands import IndexCommand
            nvwave.WavePlayer = lambda *a, **k: Player()
            reloq.SynthDriver._make_player = staticmethod(lambda _rate: Player())
            speech.cancelSpeech()
            if not synthDriverHandler.setSynth('reloqC'): raise RuntimeError('synth selection failed')
            synth = synthDriverHandler.getSynth()
            synth.pauseMode = '1'
            synth.speak([IndexCommand(91), 'Erster Satz. Zweiter Satz.', IndexCommand(92)])
            wx.CallLater(3000, self.check)
        except BaseException: self.fail()
    def check(self):
        try:
            probe = next(p for p in globalPluginHandler.runningPlugins
                         if hasattr(p, 'script_copyPauseDiagnostics'))
            captured = []
            old = api.copyToClip
            try:
                api.copyToClip = lambda text, *a, **k: (captured.append(text) or True)
                probe.script_copyPauseDiagnostics(None)
            finally: api.copyToClip = old
            assert len(captured) == 1
            result = json.loads(captured[0])
            assert result['probe'] == 'reloq-pause-dev2'
            assert 'Erster' not in captured[0] and 'Zweiter' not in captured[0]
            relevant = [job for job in result['jobs'] if any(p.get('periods') == 2 for p in job['parts'])]
            assert len(relevant) == 1 and relevant[0]['pauseMode'] == 1 and relevant[0]['setting'] == '1', result
            RESULT.write_text(json.dumps({'ok': True, 'probe': result}, ensure_ascii=False), encoding='utf8')
        except BaseException: self.fail()
