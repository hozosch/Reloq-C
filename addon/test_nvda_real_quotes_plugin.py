"""Real-NVDA regression for English quote handling in the actual symbol pipeline."""
import hashlib
import json
import os
from pathlib import Path
import traceback

import globalPluginHandler
import wx

RESULT = Path(os.environ['RELOQ_SEGMENTATION_PROBE_RESULT'])


class Player:
    def __init__(self): self.chunks = []
    def feed(self, data, size=None, onDone=None):
        if callable(size) and onDone is None: onDone = size
        self.chunks.append(bytes(data))
        if onDone: onDone()
    def idle(self): pass
    def sync(self): pass
    def stop(self): pass
    def pause(self, switch): pass
    def close(self): pass


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    def __init__(self):
        super().__init__()
        self.players, self.results, self.case = [], [], 0
        wx.CallLater(1500, self.setup)

    def fail(self):
        if hasattr(self, 'builtin_original'):
            self.builtin[:] = self.builtin_original
        RESULT.write_text(json.dumps({'ok': False, 'error': traceback.format_exc(),
                                      'cases': self.results}, ensure_ascii=False), encoding='utf8')

    def player(self, *_args, **_kwargs):
        item = Player(); self.players.append(item); return item

    def setup(self):
        try:
            import characterProcessing
            import nvwave
            import speech
            import speechDictHandler
            import synthDriverHandler
            import synthDrivers.reloqC as reloq
            self.speech, self.symbols = speech, characterProcessing
            self.builtin = next(d.dictionary for d in speechDictHandler.listAvailableSpeechDictDefinitions()
                                if getattr(d.source, 'value', d.source) == 'builtin')
            self.builtin_original = list(self.builtin)
            if not self.builtin_original:
                raise RuntimeError('NVDA builtin dictionary fixture is empty')
            self.trace, self.errors = [], []
            original = reloq._parts
            def traced(sequence, *args, **kwargs):
                result = original(sequence, *args, **kwargs)
                self.trace.append((repr(sequence), repr(result)))
                return result
            reloq._parts = traced
            nvwave.WavePlayer = self.player
            reloq.SynthDriver._make_player = staticmethod(self.player)
            speech.cancelSpeech()
            if not synthDriverHandler.setSynth('reloqC'):
                raise RuntimeError('could not select ReLoq C')
            self.synth = synthDriverHandler.getSynth()
            self.synth.configure_dictionaries([], False, lambda error, details: wx.CallAfter(self.ready, error))
        except BaseException:
            self.fail()

    def ready(self, error):
        try:
            if error:
                raise RuntimeError(str(error))
            # Compare matched quotes with the same unquoted text. Removing
            # just the closing mark would let a later possessive close it.
            examples = (
                ("UN Sec. Gen. Guterres warns {impunity is contagious} as his term nears its end.", 100),
                ("US states sue OpenAI, Anthropic and Google to stop {ultrahazardous} AI.", 100),
                ("Why is everyone sick? High rates of COVID, flu and a {mystery illness} have been reported.", 100),
                ("{impunity is contagious}", 0),
                ("“{impunity is contagious}”", 100),
                ("It's a {mystery illness} and Charles' car.", 200),
                ("{ultrahazardous} AI", 200),
                ("{illness} and {other symptoms} are gone.", 100),
            )
            pairs = [(text.replace("{", "'").replace("}", "'"),
                      text.replace("{", "").replace("}", ""), level)
                     for text, level in examples]
            pairs.append(("They say ‘it’s contagious’ today.", "They say it’s contagious today.", 100))
            pairs.extend((("Charles' car", "Charles's car", 100),
                          ("charles’ car", "charles’s car", 100),
                          ("The ex-PMs' passports.", "The ex-PMs passports.", 100)))
            self.cases = [(locale, builtin, level, text, ref)
                          for locale in ('en_US', 'en_GB') for builtin in (True, False)
                          for source, reference, level in pairs
                          for text, ref in ((source, False), (reference, True))]
            self.next()
        except BaseException:
            self.fail()

    def next(self):
        try:
            if self.case == len(self.cases):
                self.builtin[:] = self.builtin_original
                if self.errors:
                    raise AssertionError(repr(self.errors))
                RESULT.write_text(json.dumps({'ok': True, 'comparisons': self.case // 2}), encoding='utf8')
                return
            locale, builtin, level, text, reference = self.cases[self.case]
            self.speech.cancelSpeech()
            self.builtin[:] = self.builtin_original if builtin else []
            self.synth.language = locale
            self.synth._wordSegmentation = self.synth._camelCase = False
            self.synth.voiceTags = False
            self.before = {id(player): len(player.chunks) for player in self.players}
            self.trace.clear()
            self.speech.speak([text], symbolLevel=self.symbols.SymbolLevel(level))
            wx.CallLater(1000, self.capture)
        except BaseException:
            self.fail()

    def capture(self):
        try:
            audio = b''.join(chunk for player in self.players
                             for chunk in player.chunks[self.before.get(id(player), 0):])
            if not audio:
                raise RuntimeError('No speech for ' + repr(self.cases[self.case]))
            digest = hashlib.sha256(audio).hexdigest()
            self.results.append((self.cases[self.case], digest, self.trace.copy()))
            if self.cases[self.case][-1] and digest != self.results[-2][1]:
                self.errors.append(self.results[-2:])
            self.case += 1
            self.next()
        except BaseException:
            self.fail()
