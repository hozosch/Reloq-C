#!/usr/bin/env python3
"""Check ReLoq core images for the settings material present in 2.7.0.

Each module and its two record groups are independent probes. No historical
settings are needed for candidate checks. This only tests exact copies.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
MARKERS = {'module': b'[Languag', 'voice': b'Voice1=', 'phone': b'Phoneme0='}
PATTERNS = {'voice': rb'(?:Voice[0-9]+=[^\x00]*\x00)+',
            'phone': rb'(?:Phoneme[0-9]+=[^\x00]*\x00)+'}
MAGIC = (b'MZ', b'\x7fELF', b'!<arch>\n', b'\xcf\xfa\xed\xfe',
         b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe', b'\xca\xfe\xba\xbf')


def inventory():
    data = json.loads((ROOT / 'tools/issue81_settings.json').read_text(encoding='utf-8'))
    blocks = data['blocks']
    counts = Counter(item['type'] for item in blocks)
    if counts != {'module': 14, 'voice': 3, 'phone': 13}:
        raise ValueError('Incomplete settings inventory')
    if len({item['sha256'] for item in blocks}) != len(blocks):
        raise ValueError('Duplicate fingerprint')
    expected = {tag for item in blocks if item['type'] == 'module' for tag in item['adapters']}
    if sum(item['size'] for item in blocks if item['type'] == 'module') != 32048:
        raise ValueError('Unexpected settings inventory size')
    for kind in MARKERS:
        tags = [tag for item in blocks if item['type'] == kind for tag in item['adapters']]
        if len(tags) != 14 or len(set(tags)) != 14:
            raise ValueError(f'Incomplete {kind} coverage')
        if set(tags) != expected:
            raise ValueError(f'Unexpected {kind} adapters')
    return blocks


def matches(image, blocks):
    found = set()
    for kind, marker in MARKERS.items():
        targets = {b['size']: set() for b in blocks if b['type'] == kind}
        for block in blocks:
            if block['type'] == kind:
                targets[block['size']].add(block['sha256'])
        pos = image.find(marker)
        while pos >= 0:
            for size, digests in targets.items():
                if pos + size <= len(image):
                    digest = hashlib.sha256(image[pos:pos + size]).hexdigest()
                    if digest in digests:
                        found.add(digest)
            pos = image.find(marker, pos + 1)
    return found


def check_source(root=ROOT):
    directory = root / 'vendor/openevv61/lang'
    if not directory.is_dir():
        raise ValueError('Missing language sources')
    obsolete = [str(p) for pattern in ('*/*.settings', '*/eci_ini_*.c')
                for p in directory.glob(pattern)]
    if obsolete:
        raise ValueError(f'Retired source inputs found: {obsolete}')


def check_reference(root, blocks):
    """Use a separate historical checkout only for testing the detector."""
    directory = root / 'vendor/openevv61/lang'
    tags = {tag for item in blocks for tag in item['adapters']}
    for tag in sorted(tags):
        text = (directory / tag / f'eci_ini_{tag}.c').read_text(encoding='utf-8')
        match = re.search(r'const char \w+_eciIni\[(\d+)\] = \{([^}]+)\}', text)
        if not match:
            raise ValueError(f'No reference settings for {tag}')
        image = bytes(int(x) & 255 for x in re.findall(r'-?\d+', match[2]))
        expected = {b['sha256'] for b in blocks if tag in b['adapters']}
        if len(image) != int(match[1]) or matches(image, blocks) != expected:
            raise ValueError(f'Unexpected 2.7.0 settings in {tag}')
        for kind, pattern in PATTERNS.items():
            group, = re.findall(pattern, image)
            digest = hashlib.sha256(group).hexdigest()
            changed = group[:-1] + bytes([group[-1] ^ 1])
            if (digest not in expected or matches(changed, blocks) or
                    matches(b'!' + changed + group, blocks) != {digest}):
                raise ValueError(f'{tag} failed the separate {kind} test')
    print(f'Checked all {len(blocks)} settings fingerprints against {len(tags)} reference modules')


def audit(path, blocks, expect_present=False):
    image = path.read_bytes()
    if not image.startswith(MAGIC):
        raise ValueError(f'Expected an ELF, PE, Mach-O or library archive: {path}')
    found = matches(image, blocks)
    expected = {b['sha256'] for b in blocks} if expect_present else set()
    if found != expected:
        details = [(b['type'], b['adapters']) for b in blocks if b['sha256'] in found ^ expected]
        raise ValueError(f'Unexpected settings result in {path}: {details}')
    return {'file': path.name, 'sha256': hashlib.sha256(image).hexdigest(),
            'matched': {kind: sum(b['sha256'] in found and b['type'] == kind for b in blocks)
                        for kind in MARKERS}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('images', type=Path, nargs='*')
    parser.add_argument('--expect-present', action='store_true', help='require all 2.7.0 matches')
    parser.add_argument('--reference-source', type=Path)
    parser.add_argument('--check-source', action='store_true', help='check the active source tree')
    args = parser.parse_args()
    if not args.images and (args.expect_present or not (args.check_source or args.reference_source)):
        parser.error('Supply native images or a source check')
    blocks = inventory()
    if args.check_source:
        check_source()
    if args.reference_source:
        check_reference(args.reference_source, blocks)
    for path in args.images:
        print(json.dumps(audit(path, blocks, args.expect_present), sort_keys=True))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
