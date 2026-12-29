"""Check exact 2.7.0 Japanese phrase blocks in native PE and ELF binaries.

The word class inventory still contains lexical records. Checking for the
complete class block only verifies removal of the old contiguous layout.
"""
import argparse
from pathlib import Path
from check_legacy_japanese_numbers_absent import present

BLOCKS = (
    ('outgoing dependencies', '000000000000805500000000', 276,
     'd358fa7239eb9f98c7fd4ad6bf786552a485c30068da95e65c2d7ab13510ef35'),
    ('word classes', '0000200000082000', 720,
     '8e1c71453af5e4ccffe1f31d0c5e707c2f192ecd67a87476bd43c3ee19a569fd'),
    ('connection scores', '09090909090909090909090cffffffff', 448,
     '53d13361fa7018027e999c01dc24ae82a30abc546960371e602e61fc83288a26'),
    ('compound links', '0000000000000000000000000000000000000000000000000000c0c0c0c0c030030303c0', 115,
     'b11914ccbf4ce45461dd12d072ab67b5de95488b4776cc9bc785590550f9b452'),
    ('function word links', '00010000010000000101010101000100', 115,
     '858a7e4fcfe584a73a04e4486f0415153c1575171a1a41120e4f42047e78fc07'),
    ('phrase break preferences', '0101030507050505', 32,
     '9101ed885bfca359a09cdeab4a610f043b26c407b5386cbadce703c472210e2f'),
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
    if errors:
        raise SystemExit(f'Unexpected Japanese phrase blocks in {args.library}: {errors}')
    print(f'{len(BLOCKS)} Japanese phrase fingerprints verified in {args.library}')
