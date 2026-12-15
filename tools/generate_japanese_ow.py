"""Generate English OW spelling keys from the pinned CMU Pronouncing Dictionary.

Only the spelling is stored. The Japanese reading and accent are not inputs.
"""
import argparse
from collections import defaultdict
import hashlib
from pathlib import Path
import re

DIGEST = '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'
DEST = Path(__file__).resolve().parents[1] / 'vendor/openevv61/rom/jajp/reloq_english_ow.inc'


def eligible(source):
    readings = defaultdict(list)
    for line in source.splitlines():
        fields = line.partition('#')[0].split()
        if not fields:
            continue
        key = re.sub(r'\(\d+\)$', '', fields[0])
        if not re.fullmatch('[a-z]{2,17}', key):
            continue
        # A single ow, or an ou with no competing written o. A source
        # pronunciation containing AW could refer to a different syllable.
        if key.count('ow') + key.count('ou') != 1:
            continue
        if 'ou' in key and key.count('o') != 1:
            continue
        vowels = [p[:-1] for p in fields[1:] if p[-1].isdigit()]
        readings[key].append(vowels.count('OW') == 1 and 'AW' not in vowels)
    return sorted(word for word, variants in readings.items() if all(variants))


def generate(source):
    keys = eligible(source)
    lines = ['/* CMUdict spelling keys. See NOTICE and tools/generate_japanese_ow.py. */',
             'static const char *const jp_english_ow[] = {']
    for i in range(0, len(keys), 6):
        lines.append('    ' + ', '.join('"' + s + '"' for s in keys[i:i+6]) + ',')
    return '\n'.join(lines + ['};', ''])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw = args.source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise SystemExit('Unexpected CMUdict revision')
    data = generate(raw.decode('utf-8'))
    if args.check:
        if data != DEST.read_text(encoding='ascii'):
            raise SystemExit('English OW keys are stale')
        print('English OW keys match the pinned CMUdict input')
    else:
        DEST.write_text(data, encoding='ascii')


if __name__ == '__main__':
    main()
