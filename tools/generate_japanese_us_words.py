#!/usr/bin/env python3
"""Generate Japanese English-word admission keys from the pinned CMUdict.

Usage: generate_japanese_us_words.py /path/to/cmudict.dict [--check]
Only alphabetic headwords are retained; pronunciations are supplied at runtime
by ReLoq's US analyzer. See NOTICE for the CMUdict attribution and license.
"""
import argparse
import hashlib
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CMU_SHA256 = '81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22'
OUTPUT = ROOT / 'src/reloq_japanese_us_words.inc'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cmudict', type=Path)
    p.add_argument('--check', action='store_true')
    args = p.parse_args()
    raw = args.cmudict.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CMU_SHA256:
        raise ValueError('CMUdict input is not the documented revision')
    words = set()
    for line in raw.decode('utf-8').splitlines():
        match = re.fullmatch(r'([a-z]{2,})(?:\(\d+\))? +[A-Z0-9 ]+', line)
        if match:
            words.add(match.group(1))
    content = ('/* English spelling keys generated from CMUdict; see NOTICE. */\n'
               'static const char *const japanese_english_words[] = {\n' +
               ''.join(f'    "{word}",\n' for word in sorted(words)) + '};\n')
    if args.check:
        if OUTPUT.read_text(encoding='ascii') != content:
            raise SystemExit('Japanese US word data needs regeneration')
        print(f'{len(words)} Japanese US word admission keys match')
    else:
        OUTPUT.write_text(content, encoding='ascii')
        print(f'Generated {len(words)} Japanese US word admission keys')


if __name__ == '__main__':
    main()
