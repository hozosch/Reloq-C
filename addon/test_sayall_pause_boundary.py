"""Check that only real non-final NVDA reading chunks retain their pauses."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest import mock


class TextInfo:
    def __init__(self, text, start=0, end=0):
        self.document, self.start, self.end = text, start, end
    def copy(self): return TextInfo(self.document, self.start, self.end)
    def collapse(self, end=False): self.start = self.end if end else self.start; self.end = self.start
    def move(self, unit, amount, endPoint=None):
        assert unit == 'character' and amount == 1 and endPoint == 'end'
        if self.end >= len(self.document): return 0
        self.end += 1
        return 1
    def compareEndPoints(self, other, how):
        assert how == 'endToEnd'
        return (self.end > other.end) - (self.end < other.end)
    @property
    def text(self): return self.document[self.start:self.end]


class SayAllPauseBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        speech = types.ModuleType('speech'); speech.__path__ = []
        commands = types.ModuleType('speech.commands')
        commands.SynthCommand = type('SynthCommand', (), {})
        commands.CharacterModeCommand = type('CharacterModeCommand', (commands.SynthCommand,), {})
        sayall = types.ModuleType('speech.sayAll')
        textinfos = types.ModuleType('textInfos'); textinfos.UNIT_CHARACTER = 'character'; textinfos.POSITION_ALL = 'all'
        cls.modules = {'speech': speech, 'speech.commands': commands,
                       'speech.sayAll': sayall, 'textInfos': textinfos}
        cls.sayall = sayall
        with mock.patch.dict(sys.modules, cls.modules):
            spec = importlib.util.spec_from_file_location('pause_speech_tags',
                Path(__file__).parent / 'synth/synthDrivers/reloqC/_speech_tags.py')
            cls.tags = importlib.util.module_from_spec(spec); spec.loader.exec_module(cls.tags)

    def check(self, text, end, *, pending=(), running=True, callback=True):
        reader = TextInfo(text, 0, end)
        handler = types.SimpleNamespace(isRunning=lambda: running,
            _getActiveSayAll=lambda: types.SimpleNamespace(reader=reader),
            speechWithoutPausesInstance=types.SimpleNamespace(_pendingSpeechSequence=list(pending)))
        self.sayall.SayAllHandler = handler
        sequence = [types.SimpleNamespace(_name='say-all:lineReached')] if callback else ['ordinary speech']
        with mock.patch.dict(sys.modules, self.modules):
            result = self.tags.say_all_continues(sequence)
        self.assertEqual((reader.start, reader.end), (0, end), 'the reading cursor must not move')
        return result

    def test_following_sentence_and_paragraph(self):
        self.assertTrue(self.check('Erster Satz. Zweiter Satz.', len('Erster Satz. ')))
        self.assertTrue(self.check('Erster Satz.\r\n\r\nZweiter Satz.', len('Erster Satz.')))

    def test_true_end_and_trailing_whitespace(self):
        self.assertFalse(self.check('Letzter Satz.', len('Letzter Satz.')))
        self.assertFalse(self.check('Letzter Satz.  \r\n', len('Letzter Satz.')))

    def test_pending_text_and_conservative_whitespace_bound(self):
        self.assertTrue(self.check('Satz.', 5, pending=('Späterer Text',)))
        self.assertTrue(self.check('Satz.' + ' ' * 300 + 'Mehr.', 5))

    def test_other_speech_is_unchanged(self):
        self.assertFalse(self.check('Satz. Noch ein Satz.', 6, running=False))
        self.assertFalse(self.check('Satz. Noch ein Satz.', 6, callback=False))

    def test_invalid_text_info_never_interrupts_speech(self):
        self.sayall.SayAllHandler = types.SimpleNamespace(isRunning=lambda: True,
            _getActiveSayAll=lambda: types.SimpleNamespace(reader=object()),
            speechWithoutPausesInstance=types.SimpleNamespace(_pendingSpeechSequence=[]))
        with mock.patch.dict(sys.modules, self.modules):
            self.assertFalse(self.tags.say_all_continues([types.SimpleNamespace(_name='say-all:lineReached')]))

    def test_control_with_repeated_end_marker(self):
        class WanderingTextInfo(TextInfo):
            @property
            def obj(self):
                return types.SimpleNamespace(makeTextInfo=lambda position: WanderingTextInfo(self.document, 0, len(self.document) + 1))
            def copy(self): return WanderingTextInfo(self.document, self.start, self.end)
            def move(self, unit, amount, endPoint=None): self.end += 1; return 1
            @property
            def text(self):
                return self.document[self.start:self.end] if self.start < len(self.document) else '\r'
        reader = WanderingTextInfo('Letzter Satz.', 0, len('Letzter Satz.'))
        self.sayall.SayAllHandler = types.SimpleNamespace(isRunning=lambda: True,
            _getActiveSayAll=lambda: types.SimpleNamespace(reader=reader),
            speechWithoutPausesInstance=types.SimpleNamespace(_pendingSpeechSequence=[]))
        with mock.patch.dict(sys.modules, self.modules):
            self.assertFalse(self.tags.say_all_continues([types.SimpleNamespace(_name='say-all:lineReached')]))


if __name__ == '__main__': unittest.main()
