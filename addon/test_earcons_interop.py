"""Exercise the actual Earcons preSpeak wrapper against pinned NVDA speech."""
import ast
from pathlib import Path
import sys
import types
from unittest import mock


def check_earcons(module, api, driver, run, source_path):
    source_path = Path(source_path).resolve()
    tree = ast.parse(source_path.read_text(encoding='utf-8'), filename=str(source_path))
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'preSpeak']
    assert len(functions) == 1, 'upstream Earcons preSpeak not found'
    earcons = types.ModuleType(module._EARCONS_ADDON)
    earcons.__file__ = str(source_path)
    enabled = [False]
    earcons.__dict__.update(
        speechCancelledFlag=False,
        isPhoneticPunctuationEnabled=lambda: enabled[0],
        originalSpeechSpeechSpeak=api.speak,
        config=sys.modules['config'],
        getCurrentContext=lambda: ('', '', ''),
        rulesByFrenzy={'text': []}, FrenzyType=types.SimpleNamespace(TEXT='text'),
        postProcessSynchronousCommands=lambda sequence, _level: sequence,
        resetProsodies=lambda sequence: sequence,
        mylog=lambda *_args: None,
    )
    code = ast.fix_missing_locations(ast.Module(body=functions, type_ignores=[]))
    exec(compile(code, str(source_path), 'exec'), earcons.__dict__)
    commands = sys.modules['speech.commands']
    spelling = sys.modules['config'].conf['speech'][driver.name]
    checks = 0
    with mock.patch.dict(sys.modules, {module._EARCONS_ADDON: earcons}):
        for locale in ('de_DE', 'en_US', 'es_ES', 'fr_FR', 'el_GR'):
            driver.language = locale
            quiet = run([module.SegmentationGuard(True), ' ', module.SegmentationGuard(False)], allow_empty=True)
            for state in (False, True):
                enabled[0] = state
                for sequence in ([], [commands.IndexCommand(31)], [commands.IndexCommand(32), commands.IndexCommand(33)]):
                    assert run(sequence, speaker=earcons.preSpeak, allow_empty=True) == quiet, (locale, state, sequence)
                    checks += 1
                for use_spelling in (False, True):
                    spelling['useSpellingFunctionality'] = use_spelling
                    for char in (' ', '\t', '\n', '\x7f', '\u00a0', '\u200b', '@', '⚭', 'a', '1'):
                        expected = run([commands.IndexCommand(41), char, commands.IndexCommand(42)])
                        actual = run([commands.IndexCommand(41), char, commands.IndexCommand(42)], speaker=earcons.preSpeak)
                        assert actual == expected, (locale, state, use_spelling, repr(char), len(actual), len(expected))
                        checks += 1
                    for char in (' ', '⚭'):
                        seq = [commands.CharacterModeCommand(True), char, commands.CharacterModeCommand(False)]
                        assert run(seq, speaker=earcons.preSpeak) == run(seq), (locale, state, use_spelling, repr(char), 'explicit')
                        checks += 1
                        seq = list(api.getSpellingSpeech(char, locale=locale, endsUtterance=False))
                        assert run(seq, speaker=earcons.preSpeak) == run(seq), (locale, state, use_spelling, repr(char), 'NVDA spelling')
                        checks += 1
                    seq = [commands.CharacterModeCommand(True), 'a']
                    assert run(seq, speaker=earcons.preSpeak) == run(seq), (locale, state, use_spelling, 'unclosed spelling')
                    checks += 1
                for text in ('Hallo Welt.', 'Hello world.', 'ma `vbhz180 ma'):
                    assert run([text], speaker=earcons.preSpeak) == run([text]), (locale, state, text)
                    checks += 1
        # Loading the other module alone must not change an ordinary direct
        # single-character request when its wrapper is not in the call stack.
        driver.language = 'de_DE'
        assert run([' ']) == run([commands.CharacterModeCommand(True), module.NativeDictionaryWord(' '), commands.CharacterModeCommand(False)])
        checks += 1
        # Other pre-speech listeners still receive the raw padding string.
        # This is why the upstream add-on adds it in the first place.
        observed = []
        def observe(speechSequence, **_kwargs):
            observed.append(tuple(speechSequence))
        event = sys.modules['speech.extensions'].pre_speech
        event.register(observe)
        try:
            run([], speaker=earcons.preSpeak, allow_empty=True)
            assert observed and any(isinstance(part, str) and part == ' ' for part in observed[-1])
            checks += 1
        finally:
            event.unregister(observe)
        # A text rule can change the upstream source before the padding is
        # added; recognize the transformed character, not the original word.
        rule = types.SimpleNamespace(applicationFilterRegex='', windowTitleRegex='', urlRegex='')
        earcons.rulesByFrenzy['text'] = [rule]
        earcons.processRule = lambda sequence, _rule, _level: ['⚭'] if sequence == ['symbol'] else sequence
        enabled[0] = True
        assert run(['symbol'], speaker=earcons.preSpeak) == run(['⚭'])
        checks += 1
        earcons.rulesByFrenzy['text'] = []
        # A personal replacement of an actual character still wins.
        dictionaries = api.speak.__globals__['speechDictHandler']
        original = dictionaries.processText
        dictionaries.processText = lambda text: 'Benutzerwort' if text == '⚭' else original(text)
        try:
            assert run(['⚭'], speaker=earcons.preSpeak) == run(['Benutzerwort'])
            checks += 1
        finally:
            dictionaries.processText = original
        driver.voiceTags = True
        try:
            tagged = 'ma `vbhz180 ma'
            assert run([tagged], speaker=earcons.preSpeak) == run([tagged])
            checks += 1
        finally:
            driver.voiceTags = False
        # Even if Python cannot read the add-on's source, its unchanged input
        # followed by exactly one extra space gives a safe fallback signal.
        opaque = types.ModuleType(module._EARCONS_ADDON)
        opaque.originalSpeechSpeechSpeak = api.speak
        exec(compile("def preSpeak(speechSequence, symbolLevel=None):\n"
                     "    newSequence = speechSequence + [' ']\n"
                     "    return originalSpeechSpeechSpeak(newSequence, symbolLevel=symbolLevel)\n",
                     '<earcons-no-source>', 'exec'), opaque.__dict__)
        with mock.patch.dict(sys.modules, {module._EARCONS_ADDON: opaque}):
            quiet = run([module.SegmentationGuard(True), ' ', module.SegmentationGuard(False)], allow_empty=True)
            assert run([], speaker=opaque.preSpeak, allow_empty=True) == quiet
            assert run([' '], speaker=opaque.preSpeak) == run([' '])
            checks += 2
        # An opaque wrapper that did not append anything must never cause a
        # genuine standalone space to disappear.
        opaque2 = types.ModuleType(module._EARCONS_ADDON)
        opaque2.originalSpeechSpeechSpeak = api.speak
        exec(compile("def preSpeak(speechSequence, symbolLevel=None):\n"
                     "    newSequence = list(speechSequence)\n"
                     "    return originalSpeechSpeechSpeak(newSequence, symbolLevel=symbolLevel)\n",
                     '<earcons-no-padding>', 'exec'), opaque2.__dict__)
        with mock.patch.dict(sys.modules, {module._EARCONS_ADDON: opaque2}):
            assert run([' '], speaker=opaque2.preSpeak) == run([' '])
            checks += 1
    print('Earcons and isolated characters:', checks, 'actual upstream wrapper and NVDA speech comparisons passed')
    return checks
