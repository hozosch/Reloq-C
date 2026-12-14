#!/usr/bin/env python3
"""Package the NVDA-only 2.4.2 hotfix over verified 2.4.1 add-ons.

The engine, translations and unrelated entries remain byte-identical to the
tested 2.4.1 add-ons. One verified community dictionary snapshot is shared
by every package.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'nvda'))
from _reloq_dictionaries import FILES, REPOSITORY, validate_snapshot

BASE = {
    'x64': '8be69c4b46485bfc2d51a2c773ef6959698165abea3853c2e8acf7cd3e0862f9',
    'linux-x64': 'dc4d0a931d2e4eaddffc39c10ac1d4b7fa4a4c59f028d8541bc7d0c90c600b2c',
    'linux-arm64': 'e2308ab57465138851a3119a882d3e140d387c6ef241cdd06d0198e2274474a7',
}
TRANSPORT = 'synthDrivers/reloqC/_reloq_eci_transport.py'
DICTIONARY = 'synthDrivers/reloqC/communityDictionaries/'
REPLACED = {'manifest.ini', TRANSPORT, 'doc/source.json',
            'doc/licenses/Dictionaries-CC0.txt',
            *(DICTIONARY + name for name in (*FILES, 'manifest.json'))}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> bytes:
    return subprocess.check_output(['git', *args], cwd=ROOT)


def package(baseline: Path, destination: Path, dictionary_dir: Path, platforms=None) -> None:
    changed = git('status', '--porcelain', '--',
                  'nvda/_reloq_eci_transport.py', 'addon/synth/manifest.ini')
    if changed:
        raise ValueError('Commit the transport and manifest before packaging')
    revision = git('rev-parse', 'HEAD').decode().strip()
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('Invalid source revision')
    manifest = (ROOT / 'addon/synth/manifest.ini').read_bytes()
    found = re.findall(rb'^version\s*=\s*"(2\.4\.2(?:-(?:dev|rc)\d+)?)"\s*$', manifest, re.M)
    if len(found) != 1:
        raise ValueError('Expected exactly one 2.4.2 add-on version')
    version = found[0].decode('ascii')
    source = (ROOT / 'nvda/_reloq_eci_transport.py').read_bytes()
    dictionary = validate_snapshot(dictionary_dir)
    if dictionary['repository'].lower() != REPOSITORY.lower():
        raise ValueError('Expected the verified community dictionary source')
    dictionary_entries = {DICTIONARY + name: (dictionary_dir / name).read_bytes()
                          for name in (*FILES, 'manifest.json')}
    dictionary_entries['doc/licenses/Dictionaries-CC0.txt'] = (dictionary_dir / 'LICENSE.md').read_bytes()
    old_source = git('show', 'v2.4.1:nvda/_reloq_eci_transport.py')
    old_manifest = git('show', 'v2.4.1:addon/synth/manifest.ini')
    destination.mkdir(parents=True, exist_ok=True)
    stamp = int(time.time())
    for platform in platforms or BASE:
        expected = BASE[platform]
        old = baseline / f'reloq-c-synth-{platform}-2.4.1.nvda-addon'
        new = destination / f'reloq-c-synth-{platform}-{version}.nvda-addon'
        if sha256(old) != expected:
            raise ValueError(f'2.4.1 package SHA-256 mismatch: {old}')
        with zipfile.ZipFile(old) as original:
            entries = original.infolist()
            names = [entry.filename for entry in entries]
            if len(names) != len(set(names)) or not REPLACED.issubset(names):
                raise ValueError('Duplicate or missing package entries')
            if original.read(TRANSPORT) != old_source or original.read('manifest.ini') != old_manifest:
                raise ValueError('Published add-on does not match the v2.4.1 source')
            base_meta = json.loads(original.read('doc/source.json'))
            if stamp <= base_meta['build_epoch']:
                raise ValueError('Build clock must be newer than the 2.4.1 package')
            meta = {'source_commit': revision,
                    'source_url': f'https://github.com/hozosch/Reloq-C/tree/{revision}',
                    'build': 'NVDA driver hotfix over verified 2.4.1 release add-on',
                    'build_epoch': stamp,
                    'base_source_commit': base_meta['source_commit'],
                    'base_package_sha256': expected,
                    'dictionary_commit': dictionary['commit']}
            replacements = {'manifest.ini': manifest, TRANSPORT: source,
                            'doc/source.json': (json.dumps(meta, indent=2) + '\n').encode()}
            replacements.update(dictionary_entries)
            zip_command = shutil.which('zip')
            if zip_command:
                # Update only changed entries. In particular, keep the
                # already compressed 2.4.1 engine instead of recompressing
                # the large native binary for each platform.
                with tempfile.TemporaryDirectory(prefix='reloq-hotfix-') as temporary:
                    stage = Path(temporary)
                    for name, data in replacements.items():
                        target = stage / name
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(data)
                    shutil.copyfile(old, new)
                    subprocess.run([zip_command, '-q', '-X', str(new.resolve()), *sorted(replacements)],
                                   cwd=stage, check=True)
            else:
                # A cross-platform fallback when Info-ZIP is unavailable.
                with zipfile.ZipFile(new, 'w') as result:
                    result.comment = original.comment
                    for entry in entries:
                        data = replacements[entry.filename] if entry.filename in replacements else original.read(entry)
                        result.writestr(copy.copy(entry), data)
            with zipfile.ZipFile(new) as result:
                if result.testzip() is not None or result.namelist() != names:
                    raise ValueError(f'Invalid resulting add-on: {new}')
                for entry in entries:
                    expected_data = replacements[entry.filename] if entry.filename in replacements else original.read(entry)
                    if result.read(entry.filename) != expected_data:
                        raise ValueError(f'Unexpected package change: {entry.filename}')
        print(f'{new.name}: {sha256(new)}; unchanged entries verified')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--dictionary', type=Path, default=ROOT / 'data/community')
    parser.add_argument('--platform', choices=tuple(BASE), action='append')
    args = parser.parse_args()
    package(args.baseline, args.destination, args.dictionary, args.platform)


if __name__ == '__main__':
    main()
