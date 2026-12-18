"""Recheck the ten published files of the 2026-12-18 rebuild of 2.5.0.

Supply .github/release.json from 48bc66295084979a028375eec2deb771cf20a3c3.
Only inspect files that match this manifest. No installer is executed.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from audit_issue81_apple import PACKAGES, read_one, slices
from audit_issue81_releases import digest, images, probes, unpack_sapi


def executables(path):
    if path.suffix == '.exe':
        yield from unpack_sapi(path.read_bytes(), refresh_250=True)
    elif path.suffix in ('.ipa', '.zip'):
        apple = 'ReLoq-C-iOS-unsigned.ipa' if path.suffix == '.ipa' else 'ReLoq-C-macOS.zip'
        members, expected = PACKAGES[apple]
        with ZipFile(path) as archive:
            for member in members:
                for arch, image in slices(read_one(archive, member), expected):
                    yield member + '/' + arch, image
    else:
        yield from images(path)


def inventory(reference, manifest, directory):
    raw = manifest.read_bytes().replace(b'\r\n', b'\n')
    if digest(raw) != '4faa052d1afdd14b71947a07b29f19452950bf5a3e9dd3756fd8c9ae465e8ebf':
        raise ValueError('Expected the published 2.5.0 rebuild manifest')
    release = json.loads(raw)
    unique = {}
    for label, blob in probes(reference / 'vendor/openevv61'):
        unique.setdefault(blob, []).append(label)
    sources = {digest(k): {'labels': v, 'bytes': len(k)} for k, v in unique.items()}
    if digest(json.dumps(sources, sort_keys=True).encode()) != (
            '49fe172120f1ebf0446b7cc6cd3a01f4c6a0f283af8114c1bebc33f26164e620'):
        raise ValueError('Use the exact 2.4.2 release probes')
    files, results = {}, {}
    for name, metadata in release['assets'].items():
        path = directory / name
        if path.stat().st_size != metadata['size'] or digest(path.read_bytes()) != metadata['sha256']:
            raise ValueError('Unexpected package: ' + name)
        for member, image in executables(path):
            identity = digest(image)
            files[name + '/' + member] = identity
            if identity not in results:
                results[identity] = [digest(blob) for blob in unique if blob in image]
    nvda = files['reloq-c-synth-x64-2.5.0.nvda-addon/synthDrivers/reloqC/eci.dll']
    if len(files) != 17 or nvda != files['reloq-c-sapi5-2.5.0-setup.exe/x64/eci.dll']:
        raise ValueError('Unexpected image count or x64 Inno decoding mismatch')
    common = set.intersection(*(set(found) for found in results.values()))
    additional = {image: sorted(set(found) - common) for image, found in results.items()
                  if set(found) - common}
    return dict(build_epoch=release['build_epoch'], manifest_sha256=digest(raw),
                images=files, common_matches=sorted(common), additional_matches=additional)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('packages', type=Path)
    args = parser.parse_args()
    print(json.dumps(inventory(args.reference_source, args.manifest, args.packages), indent=2))
