#!/usr/bin/env python3
"""Collect and verify the 2.4.2 NVDA-only release candidate."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

from package_nvda_hotfix import BASE, TRANSPORT

ROOT = Path(__file__).resolve().parents[1]
VERSION = '2.4.2'
ASSETS = {f'reloq-c-synth-{arch}-{VERSION}.nvda-addon': digest
          for arch, digest in BASE.items()}
ALLOWED_CHANGES = {
    'addon/synth/manifest.ini', 'nvda/_reloq_eci_transport.py',
    'nvda/test_eci_ducking.py', 'nvda/test_eci_player_watchdog.py',
    'addon/test_nvda_ducking_cancel_plugin.py',
    'tools/package_nvda_hotfix.py', 'tools/release_nvda_hotfix.py',
    '.github/workflows/nvda-hotfix-candidate.yml',
    '.github/workflows/nvda-hotfix-publish.yml', 'docs/releases/2.4.2.md',
}
REQUEST_PATH = '.github/nvda-hotfix-release.json'


def git(*args: str) -> str:
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def digest(path: Path) -> str:
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def check_source(revision: str, *, publishing: bool) -> None:
    if git('rev-parse', '--verify', f'{revision}^{{commit}}') != revision:
        raise ValueError('invalid candidate source commit')
    subprocess.run(['git', 'merge-base', '--is-ancestor', 'v2.4.1', revision], cwd=ROOT, check=True)
    changed = set(git('diff', '--name-only', 'v2.4.1', revision).splitlines())
    if not changed <= ALLOWED_CHANGES:
        raise ValueError(f'Unexpected changes from 2.4.1: {sorted(changed - ALLOWED_CHANGES)}')
    current_changes = set(git('diff', '--name-only', revision, 'HEAD').splitlines())
    if current_changes - ({REQUEST_PATH} if publishing else set()):
        raise ValueError('Source changed after the candidate was built')


def check_package(path: Path, revision: str) -> int:
    with zipfile.ZipFile(path) as archive:
        if archive.testzip() is not None:
            raise ValueError(f'Corrupt package: {path.name}')
        if archive.read('manifest.ini') != (ROOT / 'addon/synth/manifest.ini').read_bytes():
            raise ValueError(f'Unexpected add-on manifest: {path.name}')
        if archive.read(TRANSPORT) != (ROOT / 'nvda/_reloq_eci_transport.py').read_bytes():
            raise ValueError(f'Unexpected driver: {path.name}')
        meta = json.loads(archive.read('doc/source.json'))
    if (meta.get('source_commit') != revision or
            meta.get('source_url') != f'https://github.com/hozosch/Reloq-C/tree/{revision}' or
            meta.get('base_package_sha256') != ASSETS[path.name]):
        raise ValueError(f'Unexpected package provenance: {path.name}')
    epoch = meta.get('build_epoch')
    if type(epoch) is not int or not 0 < epoch <= 253402300799:
        raise ValueError(f'Invalid build timestamp: {path.name}')
    return epoch


def collect(source: Path, destination: Path) -> None:
    revision = git('rev-parse', 'HEAD')
    if revision != os.environ['GITHUB_SHA']:
        raise ValueError('Candidate source does not match workflow source')
    check_source(revision, publishing=False)
    if set(p.name for p in source.iterdir()) != set(ASSETS):
        raise ValueError('Expected exactly the three NVDA/Linda add-ons')
    epochs = {check_package(source / name, revision) for name in ASSETS}
    if len(epochs) != 1:
        raise ValueError('Candidate packages have different build timestamps')
    destination.mkdir(parents=True, exist_ok=False)
    result = {'kind': 'nvda-only', 'version': VERSION, 'release_version': VERSION,
              'source_commit': revision, 'run_id': int(os.environ['GITHUB_RUN_ID']),
              'build_epoch': epochs.pop(), 'assets': {}}
    for name in sorted(ASSETS):
        path = source / name
        if path.stat().st_size < 1_000_000:
            raise ValueError(f'Unexpectedly small package: {name}')
        result['assets'][name] = {'size': path.stat().st_size, 'sha256': digest(path)}
        shutil.copyfile(path, destination / name)
    (destination / 'manifest.json').write_text(json.dumps(result, indent=2) + '\n')
    print(f'Collected {len(ASSETS)} verified add-ons from {revision}')


def verify(directory: Path, request: Path) -> None:
    wanted = json.loads(request.read_text())
    actual = json.loads((directory / 'manifest.json').read_text())
    if actual != wanted or actual.get('kind') != 'nvda-only':
        raise ValueError('Candidate and release request differ')
    if actual.get('version') != VERSION or actual.get('release_version') != VERSION:
        raise ValueError('Unexpected release version')
    if type(actual.get('run_id')) is not int or actual['run_id'] <= 0:
        raise ValueError('Invalid candidate workflow run')
    if set(actual.get('assets', {})) != set(ASSETS):
        raise ValueError('Unexpected release assets')
    if set(path.name for path in directory.iterdir()) != {*ASSETS, 'manifest.json'}:
        raise ValueError('Unexpected candidate files')
    check_source(actual['source_commit'], publishing=True)
    for name, metadata in actual['assets'].items():
        path = directory / name
        if path.stat().st_size != metadata['size'] or digest(path) != metadata['sha256']:
            raise ValueError(f'Candidate digest differs: {name}')
        if check_package(path, actual['source_commit']) != actual['build_epoch']:
            raise ValueError(f'Candidate timestamp differs: {name}')
    print(f'Verified {len(ASSETS)} NVDA/Linda add-ons for {VERSION}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('collect', 'verify'))
    parser.add_argument('first', type=Path)
    parser.add_argument('second', type=Path)
    args = parser.parse_args()
    (collect if args.action == 'collect' else verify)(args.first, args.second)


if __name__ == '__main__':
    main()
