#!/usr/bin/env python3
"""Read-only inventory of selected data in the published 2.4.1/2.4.2 files.

Only the pinned archives are accepted. No installer is executed. All counts
are exact byte matches. They cannot establish provenance or permission.
"""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import re
import tarfile
import zipfile

from audit_issue81_payloads import arrays


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unpack_sapi(archive, *, version='2.4.1'):
    """Read the specific solid LZMA2 stream from a pinned setup.

    Inno stores relative branch operands in a position-adjusted form.
    Undo that file filter within each 64 KiB chunk before comparing data.
    Validate both the stream boundary and the complete x64 library against
    the independently packaged NVDA DLL. No general installer support.
    """
    header = b'zlb\x1a\x1c'
    if archive.count(header) != 1:
        raise ValueError('Unexpected Inno Setup stream')
    offset = archive.index(header) + len(header)
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_RAW,
                                    filters=[{'id': lzma.FILTER_LZMA2, 'dict_size': 1 << 26}])
    if version == '2.7.0':
        size = 111586436
        spans = [('x64', 0, 53609984), ('x86', 54593536, 108150784)]
    elif version == '2.6.2':
        size = 111523083
        spans = [('x64', 0, 53604864), ('x86', 54563328, 108114432)]
    elif version == '2.6.0':
        size = 111490653
        spans = [('x64', 0, 53599744), ('x86', 54547456, 108092416)]
    elif version == '2.5.2':
        size = 109615200
        spans = [('x64', 0, 52675072), ('x86', 53622784, 106243584)]
    elif version == '2.5.1':
        size = 109600736
        spans = [('x64', 0, 52668928), ('x86', 53616640, 106229760)]
    elif version == '2.5.0':
        size = 109587424
        spans = [('x64', 0, 52667392), ('x86', 53609984, 106221568)]
    elif version == '2.4.1':
        size = 110689671
        spans = [('x64', 0, 53210624), ('x86', 54153216, 107331072)]
    else:
        raise ValueError('Unrecognized installer version')
    data = decoder.decompress(archive[offset:], max_length=size+1)
    if len(data) != size or not decoder.eof:
        raise ValueError('Unexpected solid stream size')
    branch = re.compile(b'[\xe8\xe9]')
    for arch, start, stop in spans:
        image = bytearray(data[start:stop])
        if image[:2] != b'MZ' or data[stop:stop+2] != b'MZ':
            raise ValueError('Unexpected DLL boundary')
        for chunk in range(0, len(image), 65536):
            cursor, end = chunk, min(chunk+65536, len(image))
            while cursor < end-4:
                match = branch.search(image, cursor, end-4)
                if match is None:
                    break
                pos = match.end()
                cursor = pos+4
                if image[pos+3] in (0, 255):
                    relative = (int.from_bytes(image[pos:pos+3], 'little') - cursor) & 0xffffff
                    image[pos:pos+3] = relative.to_bytes(3, 'little')
                    if relative & 0x800000:
                        image[pos+3] ^= 255
        yield arch + '/eci.dll', bytes(image)


def images(path):
    if path.suffix == '.exe':
        yield from unpack_sapi(path.read_bytes())
    elif path.suffix == '.gz':
        with tarfile.open(path, 'r:gz') as archive:
            for info in archive:
                if info.isfile() and Path(info.name).name in ('sd_reloq', 'libreloq_eci.so'):
                    yield info.name, archive.extractfile(info).read()
    else:
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                if Path(name).name in ('libreloq_eci.so', 'libreloq_android.so', 'eci.dll'):
                    yield name, archive.read(name)


def probes(provider):
    jp = provider / 'rom/jajp'
    table = dict(arrays(jp / 'rom_tables_jajp.c', 'dictman_tables'))['dictman_tables']
    if len(table) != 61254:
        raise ValueError('Use the unmodified v2.4.2 reference checkout')
    yield 'japanese/dictman', table
    yield 'japanese/english_spelling', table[0xae90:]
    for group, source, pattern in (
            ('chinese', 'rom/cjk/reloq_cjk_data.inc', 'chinese_strings'),
            ('xml', 'src/eci/ssml/eci_xmltok_tables.c', r'yy_\w+'),
            ('klatt', 'src/klatt/klatt_tables.c', r'klatt_\w+')):
        for name, blob in arrays(provider / source, pattern):
            yield group + '/' + name, blob
    for source in sorted((provider / 'lang').glob('*/delta_sets_*.c')):
        for name, blob in arrays(source, 'set_table|act_table|setent_store|actent_store'):
            if len(blob) >= 64:
                yield source.parent.name + '/' + name, blob


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-source', type=Path, required=True)
    parser.add_argument('packages', type=Path)
    args = parser.parse_args()
    pinned = json.loads(Path(__file__).with_name('issue81_release_sha256.json').read_text())
    unique = {}
    for label, blob in probes(args.reference_source / 'vendor/openevv61'):
        unique.setdefault(blob, []).append(label)
    sources = {digest(k): {'labels': v, 'bytes': len(k)} for k, v in unique.items()}
    # Pin the complete source probe set, including labels and lengths.
    if digest(json.dumps(sources, sort_keys=True).encode()) != (
            '49fe172120f1ebf0446b7cc6cd3a01f4c6a0f283af8114c1bebc33f26164e620'):
        raise ValueError('Unexpected source data. Use the unmodified v2.4.2 reference checkout')
    files, results = {}, {}
    for name, expected in pinned.items():
        path = args.packages / name
        if digest(path.read_bytes()) != expected:
            raise ValueError(f'Archive digest mismatch for {name}')
        for member, image in images(path):
            identity = digest(image)
            files[name + '/' + member] = identity
            if identity not in results:
                results[identity] = [digest(k) for k in unique if k in image]
    nvda = files['reloq-c-synth-x64-2.4.2.nvda-addon/synthDrivers/reloqC/eci.dll']
    if len(files) != 11 or nvda != files['reloq-c-sapi5-2.4.1-setup.exe/x64/eci.dll']:
        raise ValueError('Unexpected payload inventory or x64 Inno decoding mismatch')
    common = set.intersection(*(set(found) for found in results.values()))
    additional = {image: sorted(set(found) - common) for image, found in results.items()
                  if set(found) - common}
    print(json.dumps({'probes': sources, 'images': files, 'common_matches': sorted(common),
                      'additional_matches': additional}, indent=2))


if __name__ == '__main__':
    main()
