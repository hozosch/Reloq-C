#!/usr/bin/env python3
"""Check independent Unicode/JIS width conversion and actual caller helpers.

The release source is supplied separately and used only as a regression
oracle. It does not generate any of the candidate's code or mapping data.
"""
import argparse
import ctypes
import hashlib
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
REL = Path('vendor/openevv61/rom/jajp/rom_tables_jajp.c')
FIRST, END = 0x9838 + 0x229, 0x9838 + 0x37f
REFERENCE_SHA = '609e3866a24a6f3c26990ad0da95b5b4ae58f972bf06954cec090be3275c5c45'


def analysis_data(path, length):
    text = path.read_text(encoding='utf8')
    match = re.search(r'dictman_tables\[\d+\][^{]*\{(.*?)\};', text, re.S)
    values = bytes(map(int, re.findall(r'\b\d+\b', match[1])))
    if len(values) != length:
        raise ValueError('Unexpected Japanese table layout')
    return values


def sjis(text):
    return int.from_bytes(text.encode('shift_jis'), 'big')


def wide_ascii(byte):
    # Existing input-interface aliases for the public CP932/JIS characters;
    # all other printable ASCII forms follow the Unicode width block.
    aliases = {0x22: 0xfa57, 0x27: 0xfa56, 0x60: 0xfa56,
               0x2d: 0x817c, 0x5c: 0x818f, 0x7e: 0x8150, 0x7f: 0x8140}
    if byte in aliases:
        return aliases[byte]
    return sjis(chr(byte + 0xfee0)) if 0x21 <= byte <= 0x7f else 0


def wide_kana(byte, mark):
    if not 0xa1 <= byte <= 0xdf:
        return 0
    half = chr(0xff61 + byte - 0xa1)
    if byte == 0xde:
        return sjis('゛')
    if byte == 0xdf:
        return sjis('゜')
    if mark in (0xde, 0xdf):
        joined = unicodedata.normalize('NFKC', half + chr(0xff61 + mark - 0xa1))
        if len(joined) == 1:
            try:
                return sjis(joined)
            except UnicodeEncodeError:
                pass  # JIS X 0208 does not contain every Unicode composition.
    return sjis(unicodedata.normalize('NFKC', half))


def run(reference, library, header_root):
    baseline = analysis_data(reference, 61254)
    old = baseline[FIRST:END]
    assert hashlib.sha256(old).hexdigest() == REFERENCE_SHA, 'Unexpected reference width slice'
    candidate = analysis_data(ROOT / REL, 27560)
    # The entire former reading block, including the width slice, is gone.
    kept = (baseline[:0x62d8] + baseline[0x9568:0x9838] +
            baseline[0x9bb8:0xa1b8])
    assert candidate == kept, 'Unexpected analysis data changes'
    dictionary = (ROOT / REL).with_name('rom_dict_jajp.c').read_text(encoding='ascii')
    assert not re.search(r'jajp_s_(?:sz|apsz)(?:Tankan|Normal|Kana|Supp)', dictionary)
    if library:
        image = library.read_bytes()
        for start, stop in ((0x62d8, 0x84d8), (0x84d8, 0x85c8),
                            (0x85c8, 0x9568), (0xa1b8, 0xae90), (0xae90, len(baseline))):
            assert baseline[start:stop] not in image, f'Obsolete dictionary or conversion data at {start:#x}'
        for start, stop in ((0, 88), (88, 244), (244, 548)):
            assert baseline[0x9838+start:0x9838+stop] not in image, 'Legacy reading block'
        assert old not in image, 'Complete extracted width slice still present'
        assert old[190:316] not in image, 'Old 63-entry halfwidth mapping still present'
    provider = ROOT / 'vendor/openevv61'
    jp = provider / 'rom/jajp'
    headers = header_root or provider
    dirs = [jp, headers / 'rom/jajp', headers / 'include', headers / 'src']
    dirs.extend(p for p in (headers / 'src').rglob('*') if p.is_dir())
    with tempfile.TemporaryDirectory(prefix='reloq-jp-width-') as tmp:
        path = Path(tmp) / 'width.so'
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-Wno-attributes', '-ffunction-sections', '-fdata-sections',
                        '-fvisibility=hidden', '-shared', '-fPIC', '-Wl,--gc-sections',
                        *('-I' + str(d) for d in dirs),
                        str(ROOT / 'tests/japanese_width_wrappers.c'),
                        *(str(jp / name) for name in ('jpnutil.c', 'codeconv.c',
                                                     'reloq_japanese_encoding.c')),
                        '-o', str(path)], check=True)
        dll = ctypes.CDLL(str(path))
        def bind(name, args, result):
            f = getattr(dll, name)
            f.argtypes, f.restype = args, result
            return f
        u8, u16 = ctypes.c_uint8, ctypes.c_uint16
        ascii_pair = bind('test_ascii', [u8], u16)
        kana_pair = bind('test_kana', [u8, u8], u16)
        analyzer = bind('test_analyzer', [u8, u8], u16)
        codeset = bind('test_codeset', [u8, u8, ctypes.c_int], ctypes.c_uint32)
        for byte in range(256):
            assert ascii_pair(byte) == wide_ascii(byte), hex(byte)
            for mark in range(256):
                assert kana_pair(byte, mark) == wide_kana(byte, mark), (byte, mark)
        print('Unicode expectations: 256 ASCII and 65,536 halfwidth/mark cases match')
        for byte in range(0x21, 0x80):
            i = (byte - 0x21) * 2
            assert ascii_pair(byte) == int.from_bytes(old[i:i+2], 'big')
        for byte in range(0xa1, 0xe0):
            i = 190 + (byte - 0xa1) * 2
            base = int.from_bytes(old[i:i+2], 'big')
            assert kana_pair(byte, 0) == base
            for mark in (0xde, 0xdf):
                expected = base
                if mark == 0xde:
                    if 0xb6 <= byte <= 0xc4:
                        expected = 0x8300 + old[316 + byte - 0xb6]
                    elif 0xca <= byte <= 0xce:
                        expected = 0x8300 + old[331 + byte - 0xca]
                    elif byte == 0xb3:
                        expected = 0x8300 + old[341]
                elif 0xca <= byte <= 0xce:
                    expected = 0x8300 + old[336 + byte - 0xca]
                assert analyzer(byte, mark) == expected, (byte, mark)
            for mark in range(256):
                expected = wide_kana(byte, mark)
                assert codeset(byte, mark, 5) == expected + (0x10000 if expected != base else 0)
                assert codeset(byte, mark, 4) == base
        print('2.4.2 width slice: 95 ASCII, 63 kana, 126 analyzer voicing cases match')
        print('Codeset converter: 32,256 width and cursor cases match')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference-tables', type=Path, required=True)
    parser.add_argument('--library', type=Path)
    # Optional separate headers for a standalone source-only checkout.
    parser.add_argument('--header-root', type=Path)
    args = parser.parse_args()
    run(args.reference_tables, args.library, args.header_root)


if __name__ == '__main__':
    main()
