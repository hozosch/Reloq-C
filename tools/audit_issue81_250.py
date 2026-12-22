"""Recheck the ten published files of the 2.5.0 rebuild, 2.5.1, 2.5.2, 2.6.0, 2.6.2 or 2.7.0.

Use .github/release.json from the published commit listed in
docs/ISSUE81-RELEASE-INVENTORY.md. No installer is executed.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from audit_issue81_apple import PACKAGES, read_one, slices
from audit_issue81_releases import digest, images, probes, unpack_sapi


MANIFESTS = {
    '2.7.0': 'f3b43985c8dcd4c55bbdb389052e52d5e96e2549f1cc5f62115302f88295ab21',
    '2.6.2': '63c81bda7a1d2c5bb0e14e6f436c6964379015c43531b6d25fd0e5383c66de09',
    '2.6.0': 'd327bc53b3779b62781031acd604bbc5dbd7033d381b12198bd2b55d3640c519',
    '2.5.2': '36fc891160b97c71428e90483d2720b9a0f6ac1dbd5b0298ab6922fbc26c1b08',
    '2.5.0': '4faa052d1afdd14b71947a07b29f19452950bf5a3e9dd3756fd8c9ae465e8ebf',
    '2.5.1': '42b6e93a6e0e635dbfb817220cc2d94ec5af226c8a0ea7bb8c3f0c349fb91cbe',
}


def executables(path, version):
    if path.suffix == '.exe':
        yield from unpack_sapi(path.read_bytes(), version=version)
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
    release = json.loads(raw)
    version = release['version']
    if digest(raw) != MANIFESTS.get(version):
        raise ValueError('Expected the published 2.5.0 rebuild, 2.5.1, 2.5.2, 2.6.0, 2.6.2 or 2.7.0 manifest')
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
        for member, image in executables(path, version):
            identity = digest(image)
            files[name + '/' + member] = identity
            if identity not in results:
                results[identity] = [digest(blob) for blob in unique if blob in image]
    nvda = files[f'reloq-c-synth-x64-{version}.nvda-addon/synthDrivers/reloqC/eci.dll']
    if len(files) != 17 or nvda != files[f'reloq-c-sapi5-{version}-setup.exe/x64/eci.dll']:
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
