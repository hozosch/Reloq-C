"""Compare native build size, unchanged speech and exploratory CPU cost.

PCM is hashed in separate processes. CPU timings alternate both libraries
in one process after warming both engines; they are Linux host observations,
not a Windows/Android device latency guarantee.
"""
from pathlib import Path
from types import SimpleNamespace
import argparse
import hashlib
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from _reloq_eci_direct import (DirectEciEngine, EciIndex, NATIVE_SPEED,
    SAMPLE_RATE, SAMPLE_RATES, GENDER, HEAD_SIZE, BREATHINESS, PAUSE_MODE,
    PHRASE_PREDICTION)
from _reloq_languages import LANGUAGES

TEXTS = {
    0x40000: 'Die Sprachausgabe ist klar. Restaurant, Homepage und Germanistik.',
    0x10000: 'The community uses a computer. How does the voice sound?',
    0x10001: 'The community uses a computer. How does the voice sound?',
    0x20000: 'La comunidad utiliza un teléfono. ¡Buenos días!',
    0x20001: 'La comunidad utiliza un teléfono. ¡Buenos días!',
    0x30000: 'La communauté utilise un téléphone. Bonjour !',
    0x30001: 'La communauté utilise un téléphone. Bonjour !',
    0x50000: 'La comunità usa il telefono. Buongiorno!',
    0x70000: 'A informação está disponível. Olá, São Paulo!',
    0x90000: 'Hyvää päivää! Ääni, yö ja käyttäjät.',
    0x60000: '你好，这是中文。Hello world, OK Ok ok g 503 4004.',
    0x60001: '你好，這是中文。Hello world, OK Ok ok g 503 4004.',
    0x80000: 'こんにちは。Windowsとcomputerを使います。',
    0xa0000: '한국어로 읽습니다. chocolate jam watch Windows.',
    0x120000: 'Καλημέρα σας! clock shop Nevada why computer.',
    0x130000: 'Dotze libros y tretze casas. Chent y casa.',
}

# Taiwan remains a supported ECI dialect even though NVDA presents both
# scripts through its single Chinese voice.
COMPARISON_LANGUAGES = (*LANGUAGES.values(), SimpleNamespace(id=0x60001, locale='zh_TW'))

# Additional accepted contextual cases, kept separate from the timing text.
REGRESSION_TEXTS = {
    0x40000: 'Das Orchester spielt. „Fenster“ und Orchestermusik. Erster Satz. Zweiter Satz.',
    0x10000: '"Boston, MA" and approx. 4. The TX card connects to WI-FI. 5 in. of rain.',
    0x10001: '"Boston, MA" and approx. 4. The TX card connects to WI-FI. 5 in. of rain.',
}

# Shared digit recognition is exercised across every language, including
# leading zeros, signs, separators, mixed tokens and fragmented input.
NUMERIC_TEXTS = (
    '0 1 2 3 4 5 6 7 8 9. 01 007 19 20 99 100 101 1000 2026.',
    '12:45 03/04/2026 3.14 -7 +8 50% 123-456, A1 B2.',
)

# Exercise the active Japanese Unicode-to-Shift-JIS path with kanji, kana,
# Latin, punctuation, full/half-width forms and legacy compatibility aliases.
JAPANESE_ENCODING_TEXTS = (
    '今日は日本語の文章を読みます。明日もお願いします。',
    'ひらがな、カタカナ、漢字を混ぜて読みます。',
    '半角ｶﾀｶﾅと全角カタカナを一緒に読みます。',
    'WindowsとNVDAでcomputerを使います。',
    '価格は１００円、1234円です。１２時３０分。',
    '記号「括弧」、（句読点）。疑問？感嘆！',
    '文字 A\\B と ¥ と 〜 と − と － です。',
    '東京都、大阪府、京都駅、富士山、令和。',
)


def file_hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def dictionary_files(directory):
    # Native dictionary data and provenance markers are top-level files.
    # Do not copy mutable caches below this directory into the comparison.
    return {path.name: file_hash(path) for path in sorted(directory.iterdir())
            if path.is_file()}


def freeze_dictionary(source, destination):
    before = dictionary_files(source)
    if not any(name.lower().endswith('.dic') for name in before):
        raise ValueError('dictionary directory contains no .dic files')
    destination.mkdir()
    for name in before:
        shutil.copyfile(source / name, destination / name)
    if dictionary_files(destination) != before or dictionary_files(source) != before:
        raise ValueError('dictionary changed while the comparison snapshot was made')
    return before


def capture_parts(engine, parts, expected_indices):
    digest = hashlib.sha256()
    samples = 0
    marks = []
    def pcm(data):
        nonlocal samples
        digest.update(data)
        samples += len(data) // 2
    assert engine.speak(parts, pcm,
                        lambda n: marks.append((n, samples)))
    assert samples and [index for index, _ in marks] == expected_indices
    assert marks[-1][1] == samples
    assert all(0 <= before[1] <= after[1] <= samples
               for before, after in zip(marks, marks[1:]))
    return {'samples': samples, 'pcm_sha256': digest.hexdigest(), 'indices': marks}


def capture(engine, text):
    return capture_parts(engine, [text, EciIndex(7)], [7])


def worker(library, dictionary=None):
    speech = []
    for language in COMPARISON_LANGUAGES:
        engine = DirectEciEngine(library, dialect=language.id, encoding='utf8',
                                 native_voice=True)
        try:
            if dictionary is not None:
                engine.set_dictionary_path(dictionary)
            engine.set_parameter(NATIVE_SPEED, 98)
            texts = [('standard', TEXTS[language.id])]
            if language.id == 0x80000:
                # The mixed Latin text may change during Japanese migration;
                # keep a pure-Japanese comparison at all rates and voices.
                texts.append(('pure_japanese', JAPANESE_ENCODING_TEXTS[0]))
            if language.id in REGRESSION_TEXTS:
                texts.append(('context', REGRESSION_TEXTS[language.id]))
            for case, text in texts:
                for rate in SAMPLE_RATES:
                    engine.set_parameter(SAMPLE_RATE, rate)
                    for gender, head, breath in ((0, 50, 0), (1, 29, 60)):
                        for parameter, value in ((GENDER, gender), (HEAD_SIZE, head),
                                                 (BREATHINESS, breath)):
                            engine.set_parameter(parameter, value)
                        result = capture(engine, text)
                        speech.append(dict(language=language.locale, case=case, rate=rate,
                            rate_hz=SAMPLE_RATES[rate], gender=gender, head=head,
                            breath=breath, **result))
            text = TEXTS[language.id]
            cut = len(text) // 2
            for rate in (1, 6):
                engine.set_parameter(SAMPLE_RATE, rate)
                for gender, head, breath in ((0, 50, 0), (1, 29, 60)):
                    for parameter, value in ((GENDER, gender), (HEAD_SIZE, head),
                                             (BREATHINESS, breath)):
                        engine.set_parameter(parameter, value)
                    result = capture_parts(engine, [text[:cut], EciIndex(17),
                        text[cut:], EciIndex(18)], [17, 18])
                    speech.append(dict(language=language.locale, case='fragmented',
                        rate=rate, rate_hz=SAMPLE_RATES[rate], gender=gender,
                        head=head, breath=breath, **result))
            old_voice = [(parameter, engine.get_parameter(parameter))
                         for parameter in (GENDER, HEAD_SIZE, BREATHINESS)]
            try:
                for parameter, value in ((GENDER, 0), (HEAD_SIZE, 50), (BREATHINESS, 0)):
                    engine.set_parameter(parameter, value)
                for rate in (1, 6):
                    engine.set_parameter(SAMPLE_RATE, rate)
                    for number, number_text in enumerate(NUMERIC_TEXTS):
                        result = capture(engine, number_text)
                        speech.append(dict(language=language.locale, case=f'digits_{number}',
                            rate=rate, rate_hz=SAMPLE_RATES[rate], **result))
                result = capture_parts(engine, ['012', EciIndex(27),
                    '345. 6789', EciIndex(28)], [27, 28])
                speech.append(dict(language=language.locale, case='digits_fragmented',
                    rate=6, rate_hz=SAMPLE_RATES[6], **result))
            finally:
                for parameter, value in old_voice:
                    engine.set_parameter(parameter, value)
            if language.id == 0x80000:
                try:
                    for parameter, value in ((GENDER, 0), (HEAD_SIZE, 50), (BREATHINESS, 0)):
                        engine.set_parameter(parameter, value)
                    for rate in (1, 6):
                        engine.set_parameter(SAMPLE_RATE, rate)
                        for number, japanese_text in enumerate(JAPANESE_ENCODING_TEXTS):
                            result = capture(engine, japanese_text)
                            speech.append(dict(language=language.locale,
                                case=f'japanese_encoding_{number}', rate=rate,
                                rate_hz=SAMPLE_RATES[rate], **result))
                finally:
                    for parameter, value in old_voice:
                        engine.set_parameter(parameter, value)
            original_pause = engine.get_parameter(PAUSE_MODE)
            try:
                for rate in (1, 6):
                    engine.set_parameter(SAMPLE_RATE, rate)
                    for pause_mode in (0, 1, 2):
                        engine.set_parameter(PAUSE_MODE, pause_mode)
                        result = capture(engine, REGRESSION_TEXTS.get(language.id, text))
                        speech.append(dict(language=language.locale, case='pause',
                            rate=rate, rate_hz=SAMPLE_RATES[rate], pause_mode=pause_mode,
                            **result))
            finally:
                engine.set_parameter(PAUSE_MODE, original_pause)
            # Long sentences exercise the optional unpunctuated-phrase path,
            # including the language-specific token minimum selection.
            phrase = re.sub(r'[.,!?。！？:;¡¿，、；：]', ' ', text).strip()
            phrase = (phrase + ' ') * 12 + '.'
            original_prediction = engine.get_parameter(PHRASE_PREDICTION)
            try:
                engine.set_parameter(PHRASE_PREDICTION, 1)
                for rate, gender, head, breath, speed in (
                    (1, 0, 50, 0, 50), (1, 1, 29, 60, 98), (6, 0, 50, 0, 98)
                ):
                    for parameter, value in ((SAMPLE_RATE, rate), (GENDER, gender),
                        (HEAD_SIZE, head), (BREATHINESS, breath), (NATIVE_SPEED, speed)):
                        engine.set_parameter(parameter, value)
                    result = capture(engine, phrase)
                    speech.append(dict(language=language.locale, case='long_phrase',
                        rate=rate, rate_hz=SAMPLE_RATES[rate], gender=gender,
                        head=head, breath=breath, speed=speed, **result))
            finally:
                engine.set_parameter(PHRASE_PREDICTION, original_prediction)
                engine.set_parameter(NATIVE_SPEED, 98)
        finally:
            engine.close()
    return dict(version=engine.native_version, bytes=library.stat().st_size,
                sha256=file_hash(library), speech=speech)


def paired_timings(baseline, library, dictionary=None):
    timings = [[], []]
    for language in LANGUAGES.values():
        engines = [DirectEciEngine(path, dialect=language.id, encoding='utf8',
            native_voice=True) for path in (baseline, library)]
        try:
            for engine in engines:
                if dictionary is not None:
                    engine.set_dictionary_path(dictionary)
                engine.set_parameter(NATIVE_SPEED, 98)
            for rate in (1, 6):
                text = TEXTS[language.id]
                for engine in engines:
                    engine.set_parameter(SAMPLE_RATE, rate)
                    for _ in range(3):
                        capture(engine, text)
                elapsed = [[], []]
                # Balanced order limits drift and predecessor/cache effects.
                for repeat in range(12):
                    for index in ((0, 1) if repeat % 2 == 0 else (1, 0)):
                        start = time.process_time_ns()
                        capture(engines[index], text)
                        elapsed[index].append((time.process_time_ns() - start) / 1e6)
                for index in (0, 1):
                    timings[index].append(dict(language=language.locale, rate=rate,
                        median_cpu_ms=statistics.median(elapsed[index]),
                        samples_ms=elapsed[index]))
        finally:
            for engine in engines:
                engine.close()
    return timings


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--library', type=Path, default=ROOT / 'eci/libreloq_eci.so')
    p.add_argument('--baseline', type=Path, required=True)
    p.add_argument('--dictionary', type=Path,
                   help='use the same native dictionary directory for both builds')
    p.add_argument('--output', type=Path)
    p.add_argument('--speech-only', action='store_true',
                   help='compare PCM and indices without CPU timing measurements')
    p.add_argument('--allow-japanese-latin-change', action='store_true',
                   help='report expected changes in the Japanese mixed-Latin cases')
    p.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    a = p.parse_args()
    missing = [language.locale for language in COMPARISON_LANGUAGES
               if language.id not in TEXTS]
    if missing:
        p.error('no comparison text for: ' + ', '.join(missing))
    if a.dictionary is not None and not a.dictionary.is_dir():
        p.error('dictionary directory does not exist')
    if a.worker:
        print(json.dumps(worker(a.library.resolve(),
                                a.dictionary.resolve() if a.dictionary else None)))
        return
    with tempfile.TemporaryDirectory(prefix='reloq-compare-') as temporary:
        source = a.dictionary.resolve() if a.dictionary else None
        dictionary = Path(temporary) / 'dictionary' if source else None
        dictionary_hashes = freeze_dictionary(source, dictionary) if source else None
        builds = []
        for library in (a.baseline, a.library):
            command = [sys.executable, str(Path(__file__).resolve()),
                '--worker', '--baseline', str(a.baseline.resolve()),
                '--library', str(library.resolve())]
            if dictionary:
                command += ['--dictionary', str(dictionary)]
            r = subprocess.run(command, check=True, capture_output=True,
                text=True, timeout=180)
            builds.append(json.loads(r.stdout))
        before_speech, after_speech = (build['speech'] for build in builds)
        assert len(before_speech) == len(after_speech), 'PCM/index case count changed'
        expected_changes = []
        for before, after in zip(before_speech, after_speech):
            if before != after:
                latin_cases = {'standard', 'fragmented', 'pause', 'long_phrase',
                               'japanese_encoding_3'}
                metadata = {k: v for k, v in before.items()
                            if k not in ('samples', 'pcm_sha256', 'indices')}
                after_metadata = {k: v for k, v in after.items()
                                  if k not in ('samples', 'pcm_sha256', 'indices')}
                if (a.allow_japanese_latin_change and metadata == after_metadata and
                    before['language'] == 'ja_JP' and before['case'] in latin_cases):
                    # Pronunciation and timing may change, but source markers
                    # must still be delivered in the same order and quantity.
                    if ([x[0] for x in before['indices']] !=
                        [x[0] for x in after['indices']]):
                        raise AssertionError(f'Japanese source markers changed: {metadata}')
                    expected_changes.append(metadata)
                    continue
                raise AssertionError(f'PCM/index regression: reference={before}, candidate={after}')
        if not a.speech_only:
            for build, timings in zip(builds, paired_timings(a.baseline.resolve(), a.library.resolve(), dictionary)):
                build['timings'] = timings
        if dictionary and dictionary_files(dictionary) != dictionary_hashes:
            raise ValueError('comparison dictionary changed during synthesis')
    report = dict(method=__doc__.strip(), no_audio_files=True,
                  dictionary={'path': str(source), 'files': dictionary_hashes} if source else None,
                  identical_pcm_cases=len(before_speech)-len(expected_changes),
                  changed_japanese_latin_cases=expected_changes,
                  timings_included=not a.speech_only,
                  builds=builds)
    if a.output:
        a.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'builds'}, indent=2))
    for before, after in zip(builds[0].get('timings', ()), builds[1].get('timings', ())):
        print(before['language'], before['rate'],
              round(before['median_cpu_ms'], 3), round(after['median_cpu_ms'], 3))


if __name__ == '__main__':
    main()
