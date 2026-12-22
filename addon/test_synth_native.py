"""Packaged NVDA speech preprocessing -> real driver -> real ECI -> player.

NVDA's pinned speech/symbol code is executed, not imitated. Only UI services,
the audio device and the speech queue scheduler are replaced. PCM stays in
RAM. On Windows --library is packaged into the test add-on and loaded from
that extraction; Linux uses the same packaged Python code with a native .so.
"""
import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
import threading
import time
import traceback
import types
import unicodedata
import zipfile
from unittest import mock

from nvda_speech_test_api import speech_api
from build_synth import linux_platform
from test_synth import main as contract_test


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--addon", type=Path, help="Test this exact existing package without rebuilding its translations")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--spelling-only", action="store_true", help="Run the NVDA Unicode-spelling checks only")
    parser.add_argument("--earcons-source", type=Path, help="Test interoperability with the actual Earcons and Speech Rules source")
    parser.add_argument("--earcons-only", action="store_true", help="Only run Earcons interoperability checks")
    args = parser.parse_args()
    library = args.library.resolve()
    loader = ctypes.WinDLL if sys.platform == "win32" else ctypes.CDLL
    report = {"library": str(library), "checks": 0, "startup": []}
    if args.addon:
        with zipfile.ZipFile(args.addon) as package:
            report["source_commit"] = json.loads(package.read("doc/source.json"))["source_commit"]
        report["addon_sha256"] = hashlib.sha256(args.addon.read_bytes()).hexdigest()

    def inspect(module):
        native = sys.modules[module.__name__ + "._reloq_eci_direct"]
        commands = sys.modules["speech.commands"]
        done, first = threading.Event(), threading.Event()
        errors, players, engines, received, first_times = [], [], [], [], []
        spoken_engines = []
        submitted_times, native_times, native_pcm_times = [], [], []

        class NativeEngine(native.DirectEciEngine):
            def __init__(self, path, **kwargs):
                # WinDLL is patched by the external-service fixture. Use the
                # loader captured before that patch and the extracted DLL.
                actual = path if sys.platform == "win32" else library
                if sys.platform == "win32":
                    assert Path(actual).read_bytes() == library.read_bytes(), "packaged DLL differs from the requested test DLL"
                super().__init__(actual, _loader=loader, **kwargs)
                engines.append(self)
                self.calls = []

            def speak(self, parts, on_pcm, on_index):
                spoken_engines.append(self)
                native_times.append(time.perf_counter())
                have_pcm = False
                def pcm(data):
                    nonlocal have_pcm
                    if data and not have_pcm:
                        native_pcm_times.append(time.perf_counter())
                        have_pcm = True
                    on_pcm(data)
                settings = {str(p): self._dll.eciGetParam(self._handle, p)
                            for p in (native.SAMPLE_RATE, native.HIGH_RATE_PROFILE, native.PROCESS_TAGS, native.ORIGINAL_ACOUSTIC_CLOCK,
                                      native.GERMAN_GLIDE_OPENING, native.GERMAN_GLIDE_BACKNESS,
                                      native.GERMAN_GLIDE_SOFTNESS)}
                self.calls.append((parts, settings))
                try:
                    return super().speak(parts, pcm, on_index)
                except BaseException as error:
                    # An interrupted job can be stale by the time its error
                    # reaches NVDA. Keep the originating exception visible
                    # when a native call leaves the handle busy.
                    if self._native_busy_diagnostic() == '1':
                        print('ORIGINAL NATIVE BUSY FAILURE:', repr(error), flush=True)
                        traceback.print_exc()
                    raise

        class Player:
            def __init__(self, hz):
                self.hz, self.buffers, self.closed = hz, [], False
                players.append(self)

            def feed(self, pcm, onDone=None):
                assert not self.closed and len(pcm) % 2 == 0
                if not first.is_set():
                    first_times.append(time.perf_counter())
                    first.set()
                self.buffers.append(pcm)
                if onDone:
                    onDone()

            def idle(self): pass
            def pause(self, state): pass
            def stop(self): pass
            def close(self): self.closed = True

        class Driver(module.SynthDriver):
            @staticmethod
            def _make_player(hz): return Player(hz)
            def _on_done(self, job): done.set()
            def _on_error(self, error): errors.append(error); done.set()

        old_factory = module.DirectEciEngine
        module.DirectEciEngine = NativeEngine
        driver = Driver()
        with mock.patch.object(sys.modules["synthDriverHandler"], "getSynth", return_value=driver):
            api = speech_api(driver, lambda sequence: (submitted_times.append(time.perf_counter()),
                received.append(sequence), driver.speak(sequence)))

            def run(sequence, *, first_only=False, level=0, speaker=None, allow_empty=False):
                done.clear(); first.clear(); first_times.clear()
                submitted_times.clear(); native_times.clear(); native_pcm_times.clear()
                start = time.perf_counter()
                before = {id(p): len(p.buffers) for p in players}
                (speaker or api.speak)(sequence, symbolLevel=level)
                if first_only:
                    assert first.wait(20), (sequence[:1], errors)
                    elapsed = (first_times[0] - start) * 1000
                    timings = dict(first_audio_ms=round(elapsed, 3),
                        nvda_processing_ms=round((submitted_times[0]-start)*1000, 3),
                        worker_wait_ms=round((native_times[0]-submitted_times[0])*1000, 3),
                        native_first_pcm_ms=round((native_pcm_times[0]-native_times[0])*1000, 3))
                    driver.cancel()
                    return timings
                assert done.wait(30), errors
                if errors:
                    raise errors[-1]
                pcm = b"".join(block for player in players
                    for block in player.buffers[before.get(id(player), 0):])
                assert pcm or allow_empty, "no real PCM reached WavePlayer"
                return pcm

            try:
                driver.sampleRate = "3"
                driver.voiceTags = False
                driver.language = "de_DE"
                speech_config = sys.modules['config'].conf['speech']
                try:
                    spelling_config = speech_config[driver.name]
                except KeyError:
                    speech_config[driver.name] = {}
                    spelling_config = speech_config[driver.name]
                for key, value in dict(useSpellingFunctionality=True, capPitchChange=0,
                        sayCapForCapitals=False, beepForCapitals=False).items():
                    spelling_config[key] = value
                speech_dictionary = api.speak.__globals__['speechDictHandler']
                with mock.patch.dict(sys.modules, {'speechDictHandler': speech_dictionary,
                                                   'characterProcessing': api.symbols}):
                    if args.earcons_source:
                        from test_earcons_interop import check_earcons
                        report['checks'] += check_earcons(module, api, driver, run, args.earcons_source)
                        if args.earcons_only:
                            print('NVDA Earcons interoperability passed:', report['checks'], 'checks')
                            return
                    # Only text that survives NVDA preprocessing is counted.
                    # Compare direct driver input, then exercise the real symbol
                    # processor with a custom spoken replacement.
                    def raw(text):
                        return run([text], speaker=lambda seq, **kw: driver.speak(seq))
                    # The next utterance must use the live value before any
                    # profile save. Reset and Cancel must restore exact PCM.
                    original = raw("Eins, zwei.")
                    defaults = driver.default_pauses()
                    driver.pauseMode = "3"
                    comma = list(defaults)
                    comma[4] = 0
                    driver.configure_pauses(comma, preview=True)
                    short = raw("Eins, zwei.")
                    comma[4] = 1000
                    driver.configure_pauses(comma, preview=True)
                    long_pause = raw("Eins, zwei.")
                    assert len(short) < len(original) < len(long_pause)
                    driver.discard_pause_preview()
                    assert raw("Eins, zwei.") == original
                    driver.configure_pauses(comma)
                    driver.configure_pauses(defaults, reset=True, preview=True)
                    assert raw("Eins, zwei.") == original
                    driver.discard_pause_preview()
                    assert raw("Eins, zwei.") == long_pause
                    driver.configure_pauses(defaults, reset=True)
                    driver.pauseMode = "0"
                    report["checks"] += 4
                    value, digits = raw("12345"), raw("1 2 3 4 5")
                    assert value != digits
                    amount = raw("12.345,67 €")
                    automatic = raw("Bestellnummer 1 2 3 4 5")
                    driver.numberMode = "1"
                    assert raw("12345") == digits and raw("12.345,67 €") == amount
                    driver.digitThreshold = 6
                    assert raw("12345") == value
                    driver.numberMode = "2"
                    assert raw("Bestellnummer 12345") == automatic
                    driver.numberMode = "0"
                    driver.digitThreshold = 5
                    original_sentence = raw("Hallo!!! Welt.")
                    emoji_before = raw("😀😀")
                    driver.smartSymbols = True
                    assert raw(",,") == raw("2 Komma")
                    assert raw("Hallo!!! Welt.") == original_sentence
                    assert raw("😀😀") == emoji_before
                    driver.smartEmoji = True
                    for emoji in ("😀", "☕", "👍🏾", "👩‍💻", "❤️", "🇩🇪"):
                        assert raw(emoji * 2) == raw("2 " + emoji), emoji
                    process_symbols = api.symbols.processSpeechSymbols
                    with mock.patch.object(api.symbols, "processSpeechSymbols",
                            side_effect=lambda locale, text, level: "Mein Zeichen" if text == ",,"
                            else process_symbols(locale, text, level)):
                        assert run([",,"], level=300) == run(["Mein Zeichen"], level=300)
                    driver.smartEmoji = False
                    driver.smartSymbols = False
                    report["checks"] += 10
                    # Real NVDA symbol processing may insert the spoken word
                    # "Fragezeichen" after the subject in an inverted question.
                    for level in (0, 300):
                        for actual, expected in (
                            ('Ihr wachst.', 'Ihr wackst.'),
                            ('Wenn ihr wachst, freut mich das.', 'Wenn ihr wackst, freut mich das.'),
                            ('Wachst ihr?', 'Wackst ihr?'),
                            ('Wenn „ihr wachst“ so steht.', 'Wenn „ihr wackst“ so steht.'),
                            ('The context “ihr wachst” is distinguished from “du wachst”.',
                             'The context “ihr wackst” is distinguished from “du wachst”.'),
                            ('Vor (ihr wachst).', 'Vor (ihr wackst).'),
                        ):
                            assert run([actual], level=level) == run([expected], level=level), (actual, level)
                            report['checks'] += 1
                    # A plain one-character utterance has no spelling or
                    # normalization command. It must still use the same
                    # native name as an explicit protected character.
                    char_mode = sys.modules['speech.commands'].CharacterModeCommand
                    index = sys.modules['speech.commands'].IndexCommand
                    direct = module._parts([index(71), '⚭', index(72)])
                    assert next(part for part in direct if isinstance(part, module.EciText)).character_mode
                    guarded = module._parts([module.SegmentationGuard(True), '⚭', module.SegmentationGuard(False)])
                    assert not next(part for part in guarded if isinstance(part, module.EciText)).character_mode
                    for locale in (entry.locale for entry in driver._languages.values()):
                        driver.language = locale
                        for char in ('⚭', 'Ж', '≪', '«', '»', '€', '×', '→', '∑', '\u00a0', '\u200b',
                                     '@', '+', '?', 'a', '1', ' ', '\t', '\n', '\r', '\x7f'):
                            expected = run([char_mode(True), module.NativeDictionaryWord(char), char_mode(False)])
                            for enabled in (False, True):
                                spelling_config['useSpellingFunctionality'] = enabled
                                actual = run([index(71), char, index(72)])
                                assert actual == expected, (locale, char, enabled)
                                report['checks'] += 1
                    # If NVDA leaves a raw Unicode symbol in running text,
                    # an index does not turn that fragment into an isolated
                    # character. Emoji retain the existing CLDR handling.
                    original_symbols = api.symbols.processSpeechSymbols
                    with mock.patch.object(api.symbols, 'processSpeechSymbols',
                                           side_effect=lambda locale, text, level: text):
                        for locale in ('de_DE', 'en_US'):
                            driver.language = locale
                            reference = run(['Hallo ', index(73), ' ', index(74), ' Welt'])
                            for char in ('⚭',):
                                assert run(['Hallo ', index(73), char, index(74), ' Welt']) == reference, (locale, char)
                                report['checks'] += 1
                            # Foreign Greek letters are spoken by their
                            # alphabet names even in ordinary running text.
                            assert run(['Hallo ', index(73), 'α', index(74), ' Welt']) != reference, locale
                            report['checks'] += 1
                            for char in ('@', '+', '?'):
                                # A text fragment between indexes is still
                                # part of the sentence, not a character job.
                                expected = run(['Hallo ' + char + ' Welt'])
                                assert run(['Hallo ', index(73), char, index(74), ' Welt']) == expected, (locale, char)
                                report['checks'] += 1
                            assert run(['Hallo ', index(73), '🙂', index(74), ' Welt']) != reference
                            report['checks'] += 1
                    driver.language = 'de_DE'
                    for use_spelling in (True, False):
                        spelling_config['useSpellingFunctionality'] = use_spelling
                        for char, name in (('∰', 'Volumenintegral'), ('⌘', 'Sehenswürdigkeitszeichen'),
                                           ('⚭', 'Ehezeichen'), ('⊖', 'eingekreistes Minuszeichen'),
                                           ('≪', 'sehr viel kleiner als')):
                            sequence = list(api.getSpellingSpeech(char, locale='de_DE', endsUtterance=False))
                            actual = run(sequence)
                            submitted = received[-1]
                            nvda_name = api.symbols.processSpeechSymbol('de_DE', char)
                            expected = run([name if nvda_name == char else nvda_name])
                            assert actual == expected, (use_spelling, char, name, sequence, submitted,
                                                        len(actual), len(expected))
                            report['checks'] += 1
                    # Personal speech dictionaries retain priority over the
                    # synth's fallback name when spelling mode is disabled.
                    spelling_config['useSpellingFunctionality'] = False
                    unknown = next(char for char in ('∰', '⌘', '⚭', '⊖', '≪')
                                   if api.symbols.processSpeechSymbol('de_DE', char) == char)
                    original_process = speech_dictionary.processText
                    speech_dictionary.processText = lambda text: 'Benutzerwort' if text == unknown else text
                    try:
                        sequence = list(api.getSpellingSpeech(unknown, locale='de_DE', endsUtterance=False))
                        actual = run(sequence)
                        submitted = received[-1]
                        expected = run(['Benutzerwort'])
                        assert actual == expected, (sequence, submitted, len(actual), len(expected))
                        assert run([unknown]) == expected, 'plain isolated character bypassed a personal dictionary'
                    finally:
                        speech_dictionary.processText = original_process
                    report['checks'] += 1
                    # An explicit dictionary deletion also has priority;
                    # it must not be mistaken for symbol-level suppression.
                    speech_dictionary.processText = lambda text: '' if text == unknown else text
                    try:
                        for enabled in (True, False):
                            spelling_config['useSpellingFunctionality'] = enabled
                            sequence = list(api.getSpellingSpeech(unknown, locale='de_DE', endsUtterance=False))
                            prepared = driver._prepare_speech_sequence(sequence)
                            driver._protect_before_speech(prepared, symbolLevel=0)
                            assert unknown in prepared
                            assert not any(type(part).__name__ == 'NativeDictionaryWord' and part.text == unknown
                                           for part in prepared)
                            plain = driver._prepare_speech_sequence([unknown])
                            driver._protect_before_speech(plain, symbolLevel=0)
                            assert unknown in plain
                            assert not any(type(part).__name__ == 'NativeDictionaryWord' and part.text == unknown
                                           for part in plain)
                            report['checks'] += 1
                    finally:
                        speech_dictionary.processText = original_process
                    original_imported = driver._imported_dictionaries
                    class ImportedSymbolDictionary:
                        records = (object(),)
                        def matches(self, text, language, voice):
                            return text == unknown and language == 0x40000
                        def process(self, text, language, voice):
                            return 'Benutzerwort' if self.matches(text, language, voice) else text
                    driver._imported_dictionaries = ImportedSymbolDictionary()
                    try:
                        sequence = list(api.getSpellingSpeech(unknown, locale='de_DE', endsUtterance=False))
                        assert run(sequence) == run(['Benutzerwort'])
                        assert run([unknown]) == run(['Benutzerwort'])
                    finally:
                        driver._imported_dictionaries = original_imported
                    report['checks'] += 1
                    # The same symbol should keep its name across the two
                    # NVDA spelling settings for other installed languages.
                    for locale in ('en_US', 'es_ES', 'fr_FR'):
                        driver.language = locale
                        for char in ('∰', '⚭', '⊖', '≪', '\u2067'):
                            for level in (0, 300):
                                spelling_config['useSpellingFunctionality'] = True
                                expected = run(list(api.getSpellingSpeech(char, locale=locale,
                                                                         endsUtterance=False)), level=level)
                                spelling_config['useSpellingFunctionality'] = False
                                actual = run(list(api.getSpellingSpeech(char, locale=locale,
                                                                       endsUtterance=False)), level=level)
                                assert actual == expected, (locale, char, level)
                                report['checks'] += 1
                    # Unicode letters are not all punctuation or symbols.
                    # A non-ASCII scalar in NVDA's explicit spelling path
                    # must reach the same native name in every voice, even
                    # when synthesizer spelling functionality is disabled.
                    for locale in (entry.locale for entry in driver._languages.values()):
                        driver.language = locale
                        for char in ('Ж', 'א', 'ꜩ', '⚭'):
                            spelling_config['useSpellingFunctionality'] = True
                            expected = run(list(api.getSpellingSpeech(char, locale=locale, endsUtterance=False)))
                            spelling_config['useSpellingFunctionality'] = False
                            actual = run(list(api.getSpellingSpeech(char, locale=locale, endsUtterance=False)))
                            assert actual == expected, (locale, char)
                            report['checks'] += 1
                    # NVDA still runs symbol processing in character mode.
                    # Simulate a raw symbol which its current level suppresses.
                    driver.language = 'de_DE'
                    spelling_config['useSpellingFunctionality'] = True
                    expected = run(list(api.getSpellingSpeech(unknown, locale='de_DE', endsUtterance=False)))
                    original_symbols = api.symbols.processSpeechSymbols
                    def hide_unknown(locale, text, level):
                        return '' if text == unknown else original_symbols(locale, text, level)
                    with mock.patch.object(api.symbols, 'processSpeechSymbols', side_effect=hide_unknown):
                        for enabled in (True, False):
                            spelling_config['useSpellingFunctionality'] = enabled
                            actual = run(list(api.getSpellingSpeech(unknown, locale='de_DE', endsUtterance=False)))
                            assert actual == expected, (enabled, unknown)
                            report['checks'] += 1
                    driver.language = 'de_DE'
                spelling_config['useSpellingFunctionality'] = True
                if args.spelling_only:
                    print('NVDA Unicode spelling passed:', report['checks'], 'checks')
                    return
                driver.voiceTags = True
                cases = {
                    "de_DE": ("Das ist eine ", "Nachricht", " mit einem Test."),
                    "en_US": ("This is a ", "message", " for the test."),
                    "es_ES": ("Esta es una ", "semana", " para recordar."),
                    "fr_FR": ("Ceci est une ", "maison", " pour le test."),
                }
                for locale, (prefix, word, suffix) in cases.items():
                    driver.language = locale
                    driver.voice = "1"
                    driver.pitch = 65
                    driver.rate = 50
                    driver.volume = 100
                    baseline = run([prefix + word + suffix])
                    # Demonstrate the actual upstream failure independently
                    # of our protection: a backtick never reaches the driver.
                    for level in (0, 200, 300):
                        assert "`" not in api.processText(locale, prefix + "`vv30" + word + suffix, level)
                        for tag in ("`vv30", "`vb80", "`vs40", "`vwpm150", "`vf10", "`vh60", "`vy20", "`vr10"):
                            changed = run([prefix + tag + word + suffix], level=level)
                            cut = len(word) // 2
                            interior = run([prefix + word[:cut] + tag + word[cut:] + suffix], level=level)
                            assert changed == interior, (locale, tag, "interior word split by NVDA")
                            assert changed != baseline, (locale, tag, "control lost")
                            report["checks"] += 2
                    # Real NVDA commands also survive without enabling ECI
                    # text tags, and must not leak into subsequent jobs.
                    driver.voiceTags = False
                    for command in (commands.RateCommand(multiplier=.6), commands.VolumeCommand(multiplier=.4)):
                        altered = run([prefix, command, word, type(command)(), suffix])
                        assert altered != baseline, (locale, repr(command), engines[-1].calls[-1], received[-1])
                        assert run([prefix + word + suffix]) == baseline, (locale, "prosody leaked")
                        report["checks"] += 2
                    driver.voiceTags = True
                # Preserve actual Eloquence spelling of all-capital words,
                # while still segmenting ones it normally pronounces whole.
                driver.language = "en_US"
                driver.voiceTags = False
                driver._wordSegmentation = False
                ordinary_caps = run(["CGROUP"])
                segmented_word = run(["T M P files"])
                driver._wordSegmentation = True
                with mock.patch.dict(sys.modules, {"speechDictHandler": types.SimpleNamespace(dictionaries={})}):
                    assert run(["CGROUP"]) == ordinary_caps, "native uppercase spelling changed"
                    assert run(["TMPFILES"]) == segmented_word, "pronounceable uppercase was not segmented"
                    for compound in ("swapfile", "framebuffer", "keyframe", "blackboard"):
                        separated = driver._segment_text(compound, driver._languages[driver._selectedLanguage],
                                                         driver._wordseg_keys, True, False)
                        assert separated != compound
                        driver._wordSegmentation = False
                        original = run([compound])
                        separate_words = run([separated])
                        driver._wordSegmentation = True
                        connected = run([compound])
                        assert connected != separate_words, compound
                        if compound in ("swapfile", "framebuffer"):
                            assert connected != original, compound
                    report["checks"] += 2
                driver._wordSegmentation = False
                # NVDA processes each string fragment separately. Exercise the
                # real pinned symbol processor and stock builtin rules around
                # protected acronyms, with both normalization modes. A missing
                # space or sentence-ending dot changes the actual native PCM.
                stock = [types.SimpleNamespace(pattern=p, compiled=re.compile(p),
                         replacement=' ', type=1, caseSensitive=True) for p in (
                             r'(?=[A-Z])(?<=[a-z])', r'(?=[A-Z][a-z])(?<=[A-Z])',
                             r'(?=\d)(?<=[^\W\d])')]
                dictionaries = {'builtin': stock, 'default': []}
                handler = types.SimpleNamespace(dictionaries=dictionaries)
                def dictionary(text):
                    for entry in dictionaries['default']:
                        text = entry.compiled.sub(entry.replacement, text)
                    for entry in dictionaries['builtin']:
                        text = entry.compiled.sub(entry.replacement, text)
                    return text
                handler.processText = dictionary
                original_handler = api.speak.__globals__['speechDictHandler']
                original_normalization = sys.modules['config'].conf['speech']['unicodeNormalization']
                fixtures = (
                    ('PACs and PDFs', 'packs and P D Effs'),
                    ('my PACs. Next', 'my packs. Next'),
                    ('PACs, PDFs and URLs', 'packs, P D Effs and U R Els'),
                )
                try:
                    with mock.patch.dict(sys.modules, {'speechDictHandler': handler,
                            'characterProcessing': api.symbols,
                            'textUtils': types.SimpleNamespace(unicodeNormalize=lambda s: unicodedata.normalize('NFKC', s))}):
                        api.speak.__globals__['speechDictHandler'] = handler
                        for locale in ('en_US', 'en_GB'):
                            driver.language = locale
                            for word_seg, camel in ((False,False),(True,False),(False,True),(True,True)):
                                driver._wordSegmentation, driver._camelCase = word_seg, camel
                                for normalize in (False, True):
                                    sys.modules['config'].conf['speech']['unicodeNormalization'] = normalize
                                    for level in (0, 100, 200, 300):
                                        for source, target in fixtures:
                                            actual = run([source], level=level)
                                            assert actual == run([target], level=level), (locale, word_seg, camel, normalize, level, source)
                                            dictionaries['builtin'] = []
                                            try:
                                                assert actual == run([source], level=level), (locale, word_seg, camel, normalize, level, source, 'builtin')
                                            finally:
                                                dictionaries['builtin'] = stock
                                            report['checks'] += 1
                        # A personal NVDA entry for the complete mixed-case
                        # word wins by default, but not when the new option
                        # gives the CamelCase boundary priority.
                        driver.language = 'en_US'
                        driver._wordSegmentation, driver._camelCase = False, True
                        driver._camelDictionaryPriority = False
                        baseline = run(['decTalk'])
                        entry = types.SimpleNamespace(pattern='decTalk', compiled=re.compile('decTalk'),
                            replacement='banana', type=0, caseSensitive=True)
                        dictionaries['default'] = [entry]
                        assert run(['decTalk']) == baseline, 'NVDA entry overrode CamelCase'
                        driver._camelDictionaryPriority = True
                        assert run(['decTalk']) == run(['banana']), 'NVDA entry did not retain priority'
                        driver._camelCase = False
                        driver._camelDictionaryPriority = False
                        assert run(['decTalk']) == run(['banana']), 'disabled CamelCase changed NVDA entry'
                        dictionaries['default'] = []
                        class ImportedCamel:
                            records = (object(),)
                            def matches(self, text, *_args): return 'decTalk' in text
                            def process(self, text, *_args): return text.replace('decTalk', 'banana')
                        previous_imported = driver._imported_dictionaries
                        try:
                            driver._imported_dictionaries = ImportedCamel()
                            driver._camelCase = True
                            driver._camelDictionaryPriority = False
                            assert run(['decTalk']) == baseline, 'imported NVDA entry overrode CamelCase'
                            driver._camelDictionaryPriority = True
                            assert run(['decTalk']) == run(['banana']), 'imported NVDA entry lost priority'
                        finally:
                            driver._imported_dictionaries = previous_imported
                        driver._camelDictionaryPriority = True
                        report['checks'] += 5
                finally:
                    api.speak.__globals__['speechDictHandler'] = original_handler
                    sys.modules['config'].conf['speech']['unicodeNormalization'] = original_normalization
                    driver.language = 'en_US'
                    driver._wordSegmentation = driver._camelCase = False
                    driver._camelDictionaryPriority = True
                # Exercise commas after real abbreviations through NVDA's
                # symbol processor and the native abbreviation switch.
                for enabled in (True, False):
                    driver.abbreviationDictionary = enabled
                    phrase = "Mr., Ms., and MRS. Johnson are there."
                    joined = "Mr. Ms. and MRS. Johnson are there."
                    assert api.processText("en_US", phrase, 0).count(",") >= 2
                    if enabled:
                        assert len(run([phrase])) > len(run([joined])) + 2000, (enabled, phrase)
                    report["checks"] += 1
                driver.abbreviationDictionary = True
                # Exercise full quoted examples through NVDA's actual symbol
                # processor as well as the packaged native engine. At level
                # 200 NVDA announces the quotation marks; both versions keep
                # those announcements and differ only in the abbreviation.
                for locale in ('en_US', 'en_GB'):
                    driver.language = locale
                    for level in (0, 100, 200, 300):
                        for opening, closing in (('"', '"'), ('„', '“')):
                            for source, target in (
                                ('connect to WI-FI now', 'connect to Wi-Fi now'),
                                ('the TX card', 'the T X card'),
                                ('SD card', 'S D card'),
                                ('It has 120 Cal. per serving', 'It has 120 calories per serving'),
                                ('5 in. of rain', '5 inches of rain'),
                                ('5 ft. tall', '5 feet tall'),
                                ('Ft. Worth', 'Fort Worth'),
                                ('a song ft. Drake', 'a song featuring Drake'),
                                ('approx. 4', 'approximately 4'),
                                ('CO2 levels', 'C O 2 levels'),
                                ('insert a microSD card', 'insert a micro S D card'),
                            ):
                                actual, expected = opening + source + closing, opening + target + closing
                                if level == 300 or (level == 200 and source == 'connect to WI-FI now'):
                                    # At these symbol levels NVDA announces
                                    # punctuation before text reaches the core.
                                    # Compare with the same unquoted expression
                                    # and the quotation marks' spoken names.
                                    left = api.processText(locale, opening, level).strip()
                                    right = api.processText(locale, closing, level).strip()
                                    expected = f'{left} {source} {right}'
                                assert run([actual], level=level) == run([expected], level=level), (locale, level, actual)
                                report['checks'] += 1
                        if level in (0, 100):
                            for source, target in (('"120 Cal."', '"120 calories."'),
                                                   ('"5 in."', '"5 inches."')):
                                assert run([source], level=level) == run([target], level=level), (locale, level, source)
                                report['checks'] += 1
                        elif level == 200:
                            for source, target in (('"120 Cal."', '"120 calories."'),
                                                   ('"5 in."', '"5 inches."')):
                                assert run([source], level=level) == run([target], level=level), (locale, level, source)
                                report['checks'] += 1
                        assert run(['"Austin, TX"'], level=level) == run(['"Austin, Texas"'], level=level), (locale, level, 'quoted address')
                        report['checks'] += 1
                for locale, examples in (
                    ('fr_FR', (('M. Émile arrive', 'Monsieur Émile arrive'),
                               ('env. 4 jours', 'environ 4 jours'))),
                    ('es_ES', (('aprox. 4 días', 'aproximadamente 4 días'),)),
                ):
                    driver.language = locale
                    for level in (0, 100, 200):
                        for source, target in examples:
                            actual, expected = '"' + source + '"', '"' + target + '"'
                            assert run([actual], level=level) == run([expected], level=level), (locale, level, actual)
                            report['checks'] += 1
                # Wait until the shipped community volumes really reach the
                # native engine. Earlier tests could run before the async
                # dictionary setup completed and miss its 'approx' Root entry.
                ready, completed = threading.Event(), []
                driver.configure_dictionaries([], True,
                    lambda error, details: (completed.append((error, details)), ready.set()))
                assert ready.wait(20) and completed and completed[0][0] is None, completed
                driver.language = 'en_US'
                driver.abbreviationDictionary = True
                for level in (0, 100, 200):
                    for source, target in (('approx. 4', 'approximately 4'),
                                           ('"approx. 4"', '"approximately 4"'),
                                           ('„approx. 4“', '„approximately 4“')):
                        assert run([source], level=level) == run([target], level=level), (level, source, 'community dictionary enabled')
                        report['checks'] += 1
                driver.abbreviationDictionary = False
                for source, target in (('approx. 4', 'approximately 4'),
                                       ('Ft. Worth', 'Fort Worth')):
                    assert run([source]) != run([target]), (source, 'abbreviation dictionary disabled')
                    report['checks'] += 1
                driver.abbreviationDictionary = True
                addresses = ('Boston, MA 02108', 'Sioux City, IA 51101', 'Sacramento, CA 95814',
                             '"Boston, MA 02108"', '"Boston, MA"')
                with_community = {(level, text): run([text], level=level)
                                  for level in (0, 100, 200) for text in addresses}
                # NVDA sometimes removes the opening mark and preserves the
                # closing one. Exercise its real processor, not just ECI input.
                for locale in ('en_US', 'en_GB'):
                    driver.language = locale
                    for level in (0, 100, 200, 300):
                        for opening, closing in (('"', '"'), ('„', '“'), ('“', '”'),
                                                 ("'", "'"), ('‘', '’'), ('‚', '‘'), ('«', '»')):
                            for source, target in (('Boston, MA', 'Boston, Massachusetts'),
                                                   ('Sacramento, CA', 'Sacramento, California')):
                                actual, expected = opening + source + closing, opening + target + closing
                                processed = api.processText(locale, expected, level).rstrip()
                                if closing in ("'", '‘', '’') and processed.endswith(closing):
                                    # NVDA left a raw quote which the native
                                    # parser would otherwise treat as a possessive.
                                    expected = opening + target
                                assert run([actual], level=level) == run([expected], level=level), (locale, level, actual, 'community quoted address')
                                report['checks'] += 1
                driver.language = 'en_US'
                # Exercise the actual example block, including NVDA text
                # fragments and an index at the state boundary.
                prefix = 'Austin, TX 78701\nBoston, MA\n"Austin, TX 78701"\n'
                for level in (0, 100, 200, 300):
                    for actual, expected in (
                        ([prefix + '„Boston, MA“'], [prefix + '„Boston, Massachusetts“']),
                        (['„Boston, ', commands.IndexCommand(42), 'MA“'],
                         ['„Boston, ', commands.IndexCommand(42), 'Massachusetts“']),
                    ):
                        assert run(actual, level=level) == run(expected, level=level), (level, actual, 'NVDA example block')
                        report['checks'] += 1
                ready, completed = threading.Event(), []
                driver.configure_dictionaries([], False,
                    lambda error, details: (completed.append((error, details)), ready.set()))
                assert ready.wait(20) and completed and completed[0][0] is None, completed
                for (level, text), audio in with_community.items():
                    assert audio == run([text], level=level), (level, text, 'community address and ZIP')
                    report['checks'] += 1
                for level in (0, 100, 200):
                    assert run(['"Boston, MA"'], level=level) == run(['"Boston, Massachusetts"'], level=level)
                    report['checks'] += 1
                source_class = sys.modules[module.__name__ + '._reloq_dictionary_manager'].DictionarySource
                with tempfile.TemporaryDirectory() as folder:
                    own = Path(folder) / 'personal-state.dic'
                    # The exact community value is still an explicit personal
                    # selection and must retain its priority in an address.
                    own.write_bytes(b'MA\tem ay\n')
                    ready, completed = threading.Event(), []
                    driver.configure_dictionaries([source_class(str(own), 0x10000, 0)], True,
                        lambda error, details: (completed.append((error, details)), ready.set()))
                    assert ready.wait(20) and completed and completed[0][0] is None, completed
                    assert run(['Boston, MA 02108']) != with_community[(0, 'Boston, MA 02108')]
                    assert run(['"Boston, MA"']) != with_community[(0, '"Boston, MA"')]
                    assert run(['Sacramento, CA 95814']) == with_community[(0, 'Sacramento, CA 95814')]
                    report['checks'] += 3
                    ready, completed = threading.Event(), []
                    driver.configure_dictionaries([], False,
                        lambda error, details: (completed.append((error, details)), ready.set()))
                    assert ready.wait(20) and completed and completed[0][0] is None, completed
                driver.abbreviationDictionary = True
                driver.voiceTags = True
                driver.language = "de_DE"
                driver.voice = "1"
                across_languages = ["`vwpm150 Hallo. ", commands.LangChangeCommand("en_US"), "Hello world."]
                explicit_wpm = ["`vwpm150 Hallo. ", commands.LangChangeCommand("en_US"), "`vwpm150 Hello world."]
                assert run(across_languages) == run(explicit_wpm), "VWPM did not survive NVDA language switching"
                report["checks"] += 1
                driver.voiceTags = False
                driver.configure_rate_wpm(True, 150)
                configured = run(["Hallo Welt."])
                changed = run(["Hallo ", commands.RateCommand(multiplier=2), "Welt.", commands.RateCommand()])
                assert changed != configured and run(["Hallo Welt."]) == configured
                driver.configure_rate_wpm(False, 150)
                driver.voiceTags = True
                assert run(["`vwpm150 Hallo Welt."]) == configured, "NVDA WPM setting differs from native tag"
                driver.configure_rate_wpm(True, 150)
                driver.language = "en_US"
                english_configured = run(["Hello world."])
                driver.configure_rate_wpm(False, 150)
                assert run(["`vwpm150 Hello world."]) == english_configured, "WPM lost on language switch"
                driver.language = "de_DE"
                report["checks"] += 4
                driver.configure_rate_wpm(False, 150)
                driver.voiceTags = False
                driver.language = "en_US"
                driver.rate = 60
                assert not driver.originalAcousticClock
                fine = run(["adictive drums"])
                driver.originalAcousticClock = True
                original = run(["adictive drums"])
                assert len(fine) == len(original) and fine != original, "clock selection did not affect speech"
                assert spoken_engines[-1].calls[-1][1][str(native.ORIGINAL_ACOUSTIC_CLOCK)] == 1
                driver.language = "de_DE"
                assert not driver.originalAcousticClock
                run(["Die Stimme klingt ruhig."])
                assert spoken_engines[-1].calls[-1][1][str(native.ORIGINAL_ACOUSTIC_CLOCK)] == 0
                driver.language = "en_US"
                assert driver.originalAcousticClock
                assert run(["adictive drums"]) == original, "clock setting lost on language change"
                driver.originalAcousticClock = False
                assert run(["adictive drums"]) == fine, "clock setting did not switch back"
                for language, text in (("el_GR", "Αυτή είναι μια δοκιμή."),
                                       ("es_ES", "Esta es una prueba."),
                                       ("ca_ES", "Això és una prova."),
                                       ("en_US", "This is a test."),
                                       ("es_MX", "Esta es una prueba.")):
                    driver.language = language
                    expected = language in ("el_GR", "es_ES", "ca_ES")
                    assert driver.originalAcousticClock == expected
                    automatic = run([text])
                    assert spoken_engines[-1].calls[-1][1][str(native.ORIGINAL_ACOUSTIC_CLOCK)] == expected
                    driver.originalAcousticClock = not expected
                    assert run([text]) != automatic, f"clock comparison had no effect for {language}"
                    driver.originalAcousticClock = expected
                    assert run([text]) == automatic, f"clock choice not restored for {language}"
                driver.language = "en_US"
                before = len(spoken_engines)
                run(["Hello. ", commands.LangChangeCommand("es_ES"), "Esta es una prueba. ",
                     commands.LangChangeCommand(None), "Back in English."])
                routed = spoken_engines[before:]
                assert len(routed) == 3 and routed[0] is routed[2] and routed[0] is not routed[1]
                assert [engine.calls[-1][1][str(native.ORIGINAL_ACOUSTIC_CLOCK)] for engine in routed] == [0, 1, 0]
                driver.language = "es_ES"
                driver.originalAcousticClock = False
                driver.cancel()
                driver.language = "en_US"
                before = len(spoken_engines)
                run(["Hello. ", commands.LangChangeCommand("es_ES"), "Esta es una prueba. ",
                     commands.LangChangeCommand(None), "Back in English."])
                assert [engine.calls[-1][1][str(native.ORIGINAL_ACOUSTIC_CLOCK)] for engine in spoken_engines[before:]] == [0, 0, 0]
                driver.language = "es_ES"
                driver.originalAcousticClock = True
                driver.rate = 50
                driver.language = "de_DE"
                driver.voiceTags = True
                report["checks"] += 25
                # A setting change reaches the live native engine and is
                # retained on a language switch without changing duration.
                driver.language = "en_US"
                pitch_text = "A longer sentence with several words should keep its own melody throughout."
                driver.pitchDeclination = 100
                ordinary = run([pitch_text])
                driver.pitchDeclination = 4
                smoother = run([pitch_text])
                assert ordinary != smoother and len(ordinary) == len(smoother)
                driver.language = "de_DE"
                driver.language = "en_US"
                assert driver.pitchDeclination == 4 and run([pitch_text]) == smoother
                driver.pitchDeclination = 100
                assert run([pitch_text]) == ordinary
                report["checks"] += 4
                # The accepted fixed glide survives switching languages;
                # old NVDA slider settings no longer reach the DLL.
                driver.language = "de_DE"
                driver.voice = "1"
                driver.inflection = 0
                driver.configure_pitch_hertz(True, 151)
                from test_eci_pitch_hz import measure_pitch
                hertz = run(["Hallo."])
                assert abs(measure_pitch(hertz,16000,151)-151)<1
                raised = run([commands.PitchCommand(multiplier=1.2), "Hallo.", commands.PitchCommand()])
                assert raised != hertz and run(["Hallo."]) == hertz
                driver.language = "en_US"
                english_hz = run(["Hello."])
                assert abs(measure_pitch(english_hz,16000,151)-151)<1
                driver.language = "de_DE"
                assert run(["Hallo."]) == hertz
                driver.pitch = 65
                assert not driver._pitchInHertz and run(["Hallo."]) != hertz
                driver.inflection = 30
                report["checks"] += 6
                glide_reference = run(["Homepage"])
                settings = spoken_engines[-1].calls[-1][1]
                assert [settings[str(p)] for p in (native.GERMAN_GLIDE_OPENING,
                        native.GERMAN_GLIDE_BACKNESS, native.GERMAN_GLIDE_SOFTNESS)] == [85, 45, 45]
                driver.language = "en_US"
                run(["Hello."])
                driver.language = "de_DE"
                assert run(["Homepage"]) == glide_reference, "language switch changed the fixed glide"
                report["checks"] += 2
                # The source profile and player clock must agree in the
                # actual packaged driver for every native output rate.
                for code, hz in native.SAMPLE_RATES.items():
                    driver.sampleRate = str(code)
                    run(["This is the sample rate test."])
                    settings = spoken_engines[-1].calls[-1][1]
                    assert settings[str(native.SAMPLE_RATE)] == code and players[-1].hz == hz
                    assert settings[str(native.HIGH_RATE_PROFILE)] == 3
                    assert settings[str(native.PROCESS_TAGS)] == 1
                    report["checks"] += 3
                # The accepted tuning is fixed, independent of old stored
                # choices. Check repeatable output at three actual rates.
                driver.language = "de_DE"
                driver.voice = "1"
                driver.voiceTags = False
                for code, hz in ((3, 16000), (2, 22050), (6, 48000)):
                    driver.sampleRate = str(code)
                    baseline = run(["Oma und Werner hören Musik."])
                    gentle = run(["Oma und Werner hören Musik."])
                    settings = spoken_engines[-1].calls[-1][1]
                    assert settings[str(native.HIGH_RATE_PROFILE)] == 3
                    assert settings[str(native.SAMPLE_RATE)] == code and players[-1].hz == hz
                    assert baseline == gentle
                    report["checks"] += 4
                driver.voiceTags = True
                driver.sampleRate = "3"
                for locale, sentence in (
                    ("de_DE", "Die Stimme liest diesen langen Text und bleibt dabei gut verständlich"),
                    ("en_US", "The voice reads this long text and remains easy to understand"),
                ):
                    driver.language = locale
                    driver.voice = "2"
                    driver.pitch = 50
                    run([sentence + "."])
                    for style in ("sentences", "single"):
                        text = ((sentence + (". " if style == "sentences" else " ")) * 128).rstrip() + "."
                        timings = run([text], first_only=True)
                        report["startup"].append(dict(language=locale, style=style,
                            characters=len(text), **timings))
                        # Wait for cancellation and verify the next job works.
                        run([sentence + "."])
                # Issue #10: rapid navigation through long filenames used
                # to leave the native input queue unusable until NVDA was
                # restarted. Exercise the packaged driver's real queue and
                # speech preprocessing, then require normal speech on the
                # same worker without restarting it.
                filename = ("20171111 - Can_A_Real_Meal_Easy_Bake_Oven_Cook_Raw_Meat_"
                            "Macaroni_Cheese_-_Sloppy_Joe_Dinner.vtt  Extension: vtt, "
                            "Size: 22.0 kB, Attributes: ---A--------, "
                            "Modified: 11/2/2026 6:20:58 PM")
                names = (filename,
                    "20261102 - Ein_verschachtelter_Dateiname_mit_ä_ö_ü_und_Zahlen_"
                    "1234567890_über_mehrere_Wörter_mit_Bindestrich-und_Unterstrich.txt  "
                    "Extension: txt, Size: 22.0 kB, Attributes: ---A--------, Modified: 11/2/2026 6:20:58 PM",
                    "20261031 - Different_long_video_title_part_one_part_two_and_part_three_"
                    "followed_by_more_words_with_a_similar_name_but_a_different_extension.srt  "
                    "Extension: srt, Size: 22.0 kB, Attributes: ---A--------, Modified: 11/2/2026 6:20:58 PM")
                driver.voiceTags = False
                for repetition in range(4):
                    for rate in ("1", "6"):
                        driver.sampleRate = rate
                        for locale in ("de_DE", "en_US"):
                            driver.language = locale
                            recovery = "The following item is readable."
                            reference = run([recovery])
                            for number in range(80):
                                first.clear()
                                # Alternate entries like navigating down and back up.
                                row = (number // 2 + number % 2) % len(names)
                                api.speak([names[row] + " " + str(number)])
                                if number % 11 == 0:
                                    assert first.wait(20), (repetition, rate, locale, number, errors)
                                else:
                                    time.sleep((number % 4) * .004)
                                driver.cancel()
                                if number % 20 == 19:
                                    actual = run([recovery])
                                    assert actual == reference, (repetition, rate, locale, number, 'recovery changed',
                                        {'reference_bytes': len(reference), 'actual_bytes': len(actual),
                                         'reference_sha256': hashlib.sha256(reference).hexdigest(),
                                         'actual_sha256': hashlib.sha256(actual).hexdigest(),
                                         'actual_ends_with_reference': actual.endswith(reference),
                                         'actual_starts_with_reference': actual.startswith(reference),
                                         'reference_starts_with_actual': reference.startswith(actual)})
                                    assert not errors, (repetition, rate, locale, errors)
                            report["checks"] += 84
                # Use the actual settings manager, queue and NVDA symbol
                # processor with a user-selected Root file. A full hyphenated
                # key must survive normal symbol levels and both settings of
                # the independent abbreviation dictionary.
                driver.language = "de_DE"
                driver.voice = "1"
                driver.voiceTags = False
                source_class = sys.modules[module.__name__ + "._reloq_dictionary_manager"].DictionarySource
                with tempfile.TemporaryDirectory() as folder:
                    own = Path(folder) / "mein-woerterbuch.dic"
                    own.write_bytes(b'eti-eloquence\t`[.1kIr.0S@]\n')
                    ready, completed = threading.Event(), []
                    driver.configure_dictionaries([source_class(str(own), 0x40000, 1)], False,
                        lambda error, details: (completed.append((error, details)), ready.set()))
                    assert ready.wait(20) and completed and completed[0][0] is None, completed
                    for enabled in (True, False):
                        driver.abbreviationDictionary = enabled
                        for level in (0, 200):
                            for source, target in (("Das ist ETI-Eloquence.", "Das ist Kirsche."),
                                                   ("„ETI-Eloquence“", "„Kirsche“")):
                                assert run([source], level=level) == run([target], level=level), (enabled, level, source)
                                report["checks"] += 1
                assert not errors
            finally:
                driver.terminate()
                module.DirectEciEngine = old_factory
        print("Packaged driver/native integration:", json.dumps(report, ensure_ascii=False))

    previous_argv = sys.argv
    sys.argv = [sys.argv[0]]
    try:
        contract_test(inspect, dll_path=library,
            inspect_only=True, package_path=args.addon.resolve() if args.addon else None,
            platform="windows" if sys.platform == "win32" else linux_platform())
    finally:
        sys.argv = previous_argv
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
