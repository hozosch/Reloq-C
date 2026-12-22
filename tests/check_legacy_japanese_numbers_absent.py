"""Check nine exact Japanese number blocks against 2.7.0 in a PE/ELF core.

These are fingerprints only. A negative result says nothing about transformed
data, the remaining grammar, or permission to redistribute.
"""
import argparse
import hashlib
from pathlib import Path

# Label, four-byte locator, size and digest. See audit_issue81_payloads.py
# for a separate inventory including the surviving parts of the grammar.
BLOCKS = (
    ('numread_m_sanTCodes', '30313233', 32,
     'f6c054907a84d63d09845477308b9242f17104bcc9c65f09fec822e8ccb47caf'),
    ('numread_SINDX', '00010307', 20,
     '8c1b1a9457d4307f3fa732397cd36c203cd93c524c192b3b8c51c4656cf2e64b'),
    ('number forms', '30203163', 120,
     '6b3c6f8b48c3278e85acc1780f873850e4dcfc030a985776dd70d55779f9e1a2'),
    ('readings', '02b38400', 360,
     '48b696993baabc7e6af7ff415aa92df453639617dee678b8fd850f9657967114'),
    ('counter lexicon', '01000103', 5808,
     '3344272402233ba0c044fdd244f1977d215444e4a4be4f2dc4fa98bf96d816b1'),
    ('character groups', '815a88ea', 123,
     'cc509ecf5c8766f8be9691fe29b8e5e4c094638df891d1d2592b6113c9a25592'),
    ('kanji', '815a88ea', 41,
     'af1bee4e4b03afb6ae53d9ff8f73979680d8174301d10379ade6b5f1a62426c3'),
    ('counter joins', '3261616e', 2080,
     'db462f23cc207fa0853bc864e426d6428ec73cee9838a0ba1ff0ee30ee75c3a2'),
    ('counter rules', '292d3135', 652,
     '1945a566288008ad547d425e3b38b600c3cf6c5312d2c552699209fa54c80511'),
)


def present(image, locator, size, digest):
    marker = bytes.fromhex(locator)
    pos = image.find(marker)
    while pos >= 0:
        if hashlib.sha256(image[pos:pos+size]).hexdigest() == digest:
            return True
        pos = image.find(marker, pos + 1)
    return False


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
        raise SystemExit(f'Unexpected Japanese number blocks in {args.library}: {errors}')
    print(f'{len(BLOCKS)} Japanese number fingerprints verified in {args.library}')
