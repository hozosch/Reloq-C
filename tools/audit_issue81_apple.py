#!/usr/bin/env python3
"""Check ReLoq Apple app and extension binaries against the release probes.

The archive is read in memory without extraction or execution. A byte
match alone does not establish licensing, origin or reachability.
"""
import argparse
from collections import Counter
from io import BytesIO
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from audit_issue81_releases import digest, probes


CPU = {0x1000007: 'x86_64', 0x100000c: 'arm64'}
MAC = 'ReLoq C.app/Contents/'
IOS = 'Payload/ReLoq C.app/'
PACKAGES = {
    'ReLoq-C-macOS.zip': ([MAC + 'MacOS/ReLoq C',
                          MAC + 'PlugIns/ReLoqVoices.appex/Contents/MacOS/ReLoqVoices'], set(CPU)),
    'ReLoq-C-iOS-unsigned.ipa': ([IOS + 'ReLoq C',
                                IOS + 'PlugIns/ReLoqVoices.appex/ReLoqVoices'], {0x100000c}),
}


def slices(data, expected):
    """Read both architectures in a universal Mac binary or one iOS image."""
    if data[:4] == b'\xca\xfe\xba\xbe':
        count, = struct.unpack_from('>I', data, 4)
        if count != len(expected):
            raise ValueError('Unexpected architecture count')
        spans = [struct.unpack_from('>IIIII', data, 8 + 20*i) for i in range(count)]
    else:
        cpu, = struct.unpack_from('<I', data, 4)
        spans = [(cpu, 0, 0, len(data), 0)]
    if {cpu for cpu, *_ in spans} != expected:
        raise ValueError('Unexpected Apple architecture')
    for cpu, _, start, size, _ in spans:
        image = data[start:start+size]
        if len(image) != size or size < 32 or struct.unpack_from('<II', image) != (0xfeedfacf, cpu):
            raise ValueError('Invalid Mach-O slice')
        yield CPU[cpu], image


def read_one(archive, name):
    if archive.namelist().count(name) != 1 or archive.getinfo(name).file_size > 256 * 1024**2:
        raise ValueError('Unexpected archive member ' + name)
    return archive.read(name)


def inventory(reference, package):
    unique = {}
    for label, blob in probes(reference / 'vendor/openevv61'):
        unique.setdefault(blob, []).append(label)
    sources = {digest(k): {'labels': v, 'bytes': len(k)} for k, v in unique.items()}
    if digest(json.dumps(sources, sort_keys=True).encode()) != (
            '49fe172120f1ebf0446b7cc6cd3a01f4c6a0f283af8114c1bebc33f26164e620'):
        raise ValueError('Use the exact 2.4.2 release probes')
    groups = {}
    for blob, labels in unique.items():
        name = labels[0].split('/')[0]
        groups[blob] = name if name in ('japanese', 'chinese', 'xml', 'klatt') else 'language'
    rows = []
    with ZipFile(package) as outer:
        for name, (members, expected) in PACKAGES.items():
            with ZipFile(BytesIO(read_one(outer, name))) as archive:
                for member in members:
                    for arch, image in slices(read_one(archive, member), expected):
                        found = [blob for blob in unique if blob in image]
                        counts = Counter(groups[b] for b in found)
                        rows.append(dict(member=member, architecture=arch, sha256=digest(image),
                                         hits={key: counts[key] for key in sorted(set(groups.values()))},
                                         sequences=sorted(digest(b) for b in found)))
    return dict(archive=digest(package.read_bytes()), totals=Counter(groups.values()), images=rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('package', type=Path)
    options = parser.parse_args()
    print(json.dumps(inventory(options.reference_source, options.package), indent=2))
