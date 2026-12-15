#!/usr/bin/env python3
"""Check every converter result against observations of the accepted build.

The three reference digests summarize the outputs of the previous mapping;
they do not supply mapping data to the new implementation or generator.
See data/unicode/README.md for the independently sourced mapping data.
"""
import ctypes
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / 'vendor/openevv61'
JAPANESE = PROVIDER / 'rom/jajp'
REFERENCE = {
    'encode': 'cd7f507b3839a69c6ea549be739828cf3b819386387a247a0a9df8dcc0c6f597',
    'pairs': 'e191a81a1342d2ec9d4b12348968b3e31258636d8f6390c7cf9a37c3ca56bbdd',
    'kana': '8bbb9e64b07d49efd8957c95a88500f300f52994bc79dcabb4204d2a56d42989',
}


def check_digest(name, data):
    actual = hashlib.sha256(data).hexdigest()
    if actual != REFERENCE[name]:
        raise SystemExit(f'Japanese {name} behavior changed: {actual}')


def main():
    subprocess.run([sys.executable, '-B', str(ROOT / 'tools/generate_japanese_encoding.py'),
                    '--check'], check=True)
    with tempfile.TemporaryDirectory(prefix='reloq-japanese-test-') as tmp:
        library = Path(tmp) / 'mapping.so'
        subprocess.run(['cc', '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-shared', '-fPIC', '-I' + str(JAPANESE),
                        str(JAPANESE / 'reloq_japanese_encoding.c'), '-o', str(library)],
                       check=True)
        mapping = ctypes.CDLL(str(library))
        encode = mapping.reloq_jp_unicode_to_sjis
        encode.argtypes = [ctypes.c_uint16, ctypes.c_int]
        encode.restype = ctypes.c_uint16
        pair = mapping.reloq_jp_sjis_pair_to_unicode
        pair.argtypes = [ctypes.c_uint8, ctypes.c_uint8]
        pair.restype = ctypes.c_uint16
        kana = mapping.reloq_jp_sjis_kana_to_unicode
        kana.argtypes = [ctypes.c_uint8]
        kana.restype = ctypes.c_uint16

        check_digest('encode', b''.join(struct.pack('<HH', encode(c, 0), encode(c, 1))
                                       for c in range(1, 0x10000)))
        check_digest('pairs', b''.join(struct.pack('<H', pair(lead, trail))
            for lead in (*range(0x81, 0xa0), *range(0xe0, 0xfd))
            for trail in range(256)))
        check_digest('kana', b''.join(struct.pack('<H', kana(byte))
                                     for byte in range(0xa0, 0xe0)))
        print('Japanese mapping: all 146,494 legacy results match')

        includes = [PROVIDER / 'include', PROVIDER / 'src', JAPANESE]
        includes.extend(path for path in (PROVIDER / 'src').rglob('*') if path.is_dir())
        exe = Path(tmp) / 'converter-test'
        flags = ['-std=c11', '-O2', '-Wall', '-Wextra', '-Werror', '-Wno-attributes']
        if os.environ.get('RELOQ_SANITIZE') == '1':
            flags += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
        subprocess.run(['cc', *flags, *('-I' + str(path) for path in includes),
                        str(ROOT / 'tests/test_reloq_japanese_converter.c'),
                        str(JAPANESE / 'unicodeconvt.c'),
                        str(JAPANESE / 'reloq_japanese_encoding.c'), '-o', str(exe)],
                       check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == '__main__':
    main()
