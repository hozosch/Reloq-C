#!/usr/bin/env python3
"""Compare Japanese Latin-word behavior with separately supplied references.

No legacy word-bank keys or pronunciations are read when selecting inputs.
OpenEVV's probe is an optional, separate test oracle: do not bundle its data.
The generated CV strings intentionally exercise unfamiliar word rules and are
not a sample of the frequency or correctness of everyday Japanese speech.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'nvda'), str(ROOT / 'tools')]
from _reloq_eci_direct import DirectEciEngine
from generate_japanese_romaji import custom_words

CMUDICT_SHA256 = '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'
SYLLABLES = tuple(c + v for c in 'bdgkmnprstvf' for v in 'aeiou')
WORDS = ('gaba', 'gebe', 'gibi', 'gobo', 'gubu', 'gabaq', 'gabac', 'gabat',
         'bafada', 'befede', 'bifidi', 'bofodo', 'bufudu', 'zobari', 'zuberin',
         'zoberan', 'zoberin', 'zoberon', 'kigada', 'kigade', 'kigadi', 'kigado',
         'kigadu', 'chama', 'shama', 'thama', 'phama', 'whama', 'tapava',
         'tepeve', 'tipivi', 'topovo', 'tupuvu', 'bategi', 'pategi', 'kategi',
         'gategi', 'dateki', 'sateki', 'bababa', 'babababa', 'bababababa',
         'babababababa', 'moma', 'mama', 'mimi', 'mumu', 'meme', 'momo',
         'frobble', 'fribbel', 'fribble', 'frabble', 'frubbel', 'windows',
         'Windows', 'WINDOWS', 'nvda', 'nVDA', 'NVDA', 'niwatori', 'NIWATORI',
         'konnichiwa', 'KONNICHIWA', 'screenreader', 'screenreaderx', 'computer',
         'computerx')
CONTEXTS = {'alone': ('', ''), 'no': ('', 'の音'), 'wo': ('', 'を使う')}
GROUPS = re.compile(r'`\[[^]]+\]')


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def test_words(cmufile, size):
    if sha(cmufile) != CMUDICT_SHA256:
        raise ValueError('CMUdict snapshot hash does not match')
    english = set()
    for line in cmufile.read_text(encoding='utf-8').splitlines():
        match = re.fullmatch(r'([a-z]{2,})(?:\(\d+\))? +[A-Z0-9 ]+', line)
        if match:
            english.add(match[1])
    custom = set(custom_words())
    if not 1 <= size <= 10000:
        raise ValueError('invalid synthetic sample size')
    rng = random.Random(818121)
    synthetic = set()
    while len(synthetic) < size:
        word = ''.join(rng.choice(SYLLABLES) for _ in range(rng.randrange(2, 5)))
        if word not in english and word not in custom:
            synthetic.add(word)
    return {'examples': list(WORDS), 'synthetic': sorted(synthetic)}


def extract(text):
    return ' '.join(GROUPS.findall(text))


def without_marks(text):
    return re.sub(r'\.[012]', '.', text)


def phonemes(library, texts):
    engine = DirectEciEngine(library.resolve(), dialect=0x80000,
                             encoding='utf8', native_voice=True)
    try:
        return [extract(engine._phonemes_for_probe(text)) for text in texts]
    finally:
        engine.close()


def openevv_phonemes(probe, texts, flags='p'):
    answers = []
    with tempfile.TemporaryDirectory() as d:
        input_file, output_file = Path(d) / 'input.sjis', Path(d) / 'unused.wav'
        for text in texts:
            input_file.write_bytes(text.encode('shift_jis'))
            p = subprocess.run([str(probe.resolve()), '@' + str(input_file),
                                str(output_file), flags], check=True, timeout=15,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            lines = p.stdout.decode('ascii', 'replace').splitlines()
            raw = ' '.join(s[len('speak: phonemes '):] for s in lines
                           if s.startswith('speak: phonemes '))
            if not raw:
                raise ValueError(f'OpenEVV did not return phonemes for {text!r}')
            answers.append(extract(raw))
    return answers


def scores(reference, candidate):
    if len(reference) != len(candidate) or any(not p for p in reference + candidate):
        raise ValueError('Missing or unmatched phoneme output')
    return {'count': len(reference),
            'exact': sum(a == b for a, b in zip(reference, candidate)),
            'without_accent_markers': sum(without_marks(a) == without_marks(b)
                                          for a, b in zip(reference, candidate))}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--baseline', required=True, type=Path, help='ReLoq 2.4.1 ECI core')
    p.add_argument('--candidate', required=True, type=Path, help='candidate ECI core')
    p.add_argument('--cmudict', required=True, type=Path)
    p.add_argument('--openevv-probe', type=Path, help='separately built Japanese probe')
    p.add_argument('--synthetic', type=int, default=600)
    p.add_argument('--openevv-synthetic', type=int, default=40)
    p.add_argument('--report', type=Path)
    args = p.parse_args()
    if args.openevv_synthetic < 0:
        p.error('invalid OpenEVV synthetic sample count')
    groups = test_words(args.cmudict, args.synthetic)
    report = {'sources': {'baseline_sha256': sha(args.baseline),
                          'candidate_sha256': sha(args.candidate),
                          'cmudict_sha256': CMUDICT_SHA256}, 'scores': {}}
    for name, words in groups.items():
        report['scores'][name] = {}
        for context, (prefix, suffix) in CONTEXTS.items():
            texts = [prefix + w + suffix for w in words]
            baseline, candidate = phonemes(args.baseline, texts), phonemes(args.candidate, texts)
            result = scores(baseline, candidate)
            if args.openevv_probe:
                take = len(words) if name == 'examples' else min(args.openevv_synthetic, len(words))
                openevv = openevv_phonemes(args.openevv_probe, texts[:take])
                result['openevv_vs_baseline'] = scores(openevv, baseline[:take])
                result['openevv_vs_candidate'] = scores(openevv, candidate[:take])
            report['scores'][name][context] = result
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
