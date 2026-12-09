#!/usr/bin/env python3
"""Compare three Japanese ECI cores on independent Latin-word samples.

The corpus is selected without using the earlier core's dictionaries or
outputs. The sample is useful for detecting changes, not for estimating
native-speaker correctness or everyday-language frequency.
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from _reloq_eci_direct import DirectEciEngine

CMUDICT_SHA256 = '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'
HIGHLIGHTS = ('windows', 'computer', 'google', 'hello', 'world', 'microsoft',
              'apple', 'python', 'software', 'screen', 'browser', 'android',
              'linux', 'internet', 'english', 'keyboard', 'japan', 'japanese',
              'text', 'speech', 'voice', 'test', 'music', 'karate', 'tokyo',
              'github', 'zoom', 'nvda', 'sushi', 'screenreader', 'niwatori')
SUFFIXES = ('', 'の話です。', 'を使います。')


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def corpus(cmufile, size):
    if sha(cmufile) != CMUDICT_SHA256:
        raise ValueError('CMUdict snapshot hash does not match')
    cmu = set()
    for line in cmufile.read_text(encoding='utf-8').splitlines():
        match = re.fullmatch(r'([a-z]{3,40})(?:\(\d+\))? +[A-Z0-9 ]+', line)
        if match:
            cmu.add(match[1])
    generated = (ROOT / 'src/reloq_japanese_loanwords.inc').read_text(encoding='utf-8')
    covered = set(re.findall(r'^    \{"([a-z]+)", ', generated, re.M))
    if not covered or not covered <= cmu:
        raise ValueError('Invalid generated loanword keys')
    r = random.Random(81)
    general = sorted(cmu)
    targeted = sorted(covered)
    if size < 1 or size > min(len(general), len(targeted)):
        raise ValueError('Sample size outside available source data')
    r.shuffle(general)
    r.shuffle(targeted)
    return {'general': general[:size], 'covered': targeted[:size],
            'highlights': list(HIGHLIGHTS)}


def worker(library, words):
    engine = DirectEciEngine(library.resolve(), dialect=0x80000,
                             encoding='utf8', native_voice=True)
    try:
        for word in words:
            for suffix in SUFFIXES:
                result = engine._phonemes_for_probe(word + suffix)
                yield ' '.join(re.findall(r'`\[[^]]+\]', result))
    finally:
        engine.close()


def accentless(value):
    return re.sub(r'\.[012]', '.', value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cmudict', type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--previous', type=Path)
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--size', type=int, default=800)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        words = json.load(sys.stdin)
        sys.stdout.buffer.write(json.dumps(list(worker(args.worker, words)),
                                           ensure_ascii=False).encode('utf-8'))
        return
    if not all((args.cmudict, args.baseline, args.previous, args.candidate)):
        parser.error('--cmudict, --baseline, --previous and --candidate are required')
    groups = corpus(args.cmudict, args.size)
    words = list(dict.fromkeys(sum(groups.values(), [])))
    snapshots = {}
    for name in ('baseline', 'previous', 'candidate'):
        library = getattr(args, name).resolve()
        raw = subprocess.check_output([sys.executable, __file__, '--worker', str(library)],
                                      input=json.dumps(words).encode('utf-8'))
        phones = json.loads(raw.decode('utf-8'))
        if len(phones) != len(words) * len(SUFFIXES):
            raise ValueError('Unexpected phoneme result count')
        snapshots[name] = {'sha256': sha(library), 'phones': phones}
    indices = {word: i for i, word in enumerate(words)}
    groups_result = {}
    for group, members in groups.items():
        results = {}
        for suffix_index, suffix in enumerate(SUFFIXES):
            counts = {'total': len(members)}
            for name in ('previous', 'candidate'):
                comparisons = [(snapshots['baseline']['phones'][indices[w]*len(SUFFIXES)+suffix_index],
                                snapshots[name]['phones'][indices[w]*len(SUFFIXES)+suffix_index])
                               for w in members]
                counts[name + '_exact'] = sum(a == b for a, b in comparisons)
                counts[name + '_accentless'] = sum(accentless(a) == accentless(b)
                                                   for a, b in comparisons)
            results[suffix or 'isolated'] = counts
        groups_result[group] = results
    details = []
    for word in HIGHLIGHTS:
        i = indices[word] * len(SUFFIXES)
        details.append({'word': word, **{name: snapshots[name]['phones'][i:i+len(SUFFIXES)]
                                        for name in snapshots}})
    report = {'sources': {name: snapshots[name]['sha256'] for name in snapshots},
              'sampling': {'seed': 81, 'per_group': args.size,
                           'cmudict_sha256': CMUDICT_SHA256,
                           'loanwords_sha256': sha(ROOT / 'src/reloq_japanese_loanwords.inc')},
              'results': groups_result, 'highlights': details}
    if args.report:
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf-8')
    print(json.dumps(groups_result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
