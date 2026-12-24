"""Look for exact reference blocks in the built speech engine.

Include unused string suffixes in the scan. One currency block also
followed the NUL terminator of a Japanese telephone delimiter.
"""
import argparse
from pathlib import Path
from check_legacy_japanese_numbers_absent import present

BLOCKS = (
    ('user dictionary defaults', '6075690000000000', 16,
     '5f23c2abf6dbe4a71986f9a453736e2a3ec0cda758d3b101a66b0d70c58d9c3c'),
    ('geminating stems', '8fe30089ba008ea1', 1140,
     '4a1350a938400b4250236da63ca6d159970e3ec0940da17106c755d17e683234'),
    ('currency labels', '815c00008341838b', 65,
     'd93f0de267a6e564c8570588d3fb2c710c811c07e10d2edfee7ebfd34105ade4'),
    ('annotation pairs', '6b610000006b6900', 1631,
     '27087cdba84326fde7fa4af82b94b5ad437a85269a5a9e3d243436f28d3047d9'),
)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('library', type=Path)
    parser.add_argument('--expect-present', action='store_true')
    args = parser.parse_args()
    image = args.library.read_bytes()
    if not image.startswith((b'MZ', b'\x7fELF')):
        raise ValueError('Expected a PE or ELF native library')
    errors = [name for name, *probe in BLOCKS
              if present(image, *probe) != args.expect_present]
    # Some builds omit the ESPR path at link time. Its table must
    # never be present in new binaries, even if a port keeps that path.
    if not args.expect_present and present(
            image, '2000006b00006b79', 135,
            '23b22434ad744d813791b9936cad6da7b2c2a9989daf7366c9a209972c011efe'):
        errors.append('prosody labels')
    if errors:
        raise SystemExit(f'Unexpected Japanese data in {args.library} for {errors}')
    print(f'Japanese reader and word checks passed for {args.library}')
