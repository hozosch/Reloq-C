"""Compare the C character lookups and all Hangul syllables to release 2.7.0."""
import argparse
import ctypes
from pathlib import Path
import re
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CJK = Path("vendor/openevv61/rom/cjk")


def historical(source):
    def pairs(file, table):
        text = (source / CJK / file).read_text(encoding="ascii")
        rows = text.split(table + "[]={", 1)[1].split("};", 1)[0]
        return {int(a): int(b) for a, b in re.findall(r"\{(\d+),(\d+)\}", rows)}
    return (pairs("reloq_cjk_data.inc", "chinese_variants"),
            pairs("reloq_korean_extra.inc", "korean_hanja"))


def check(source, images):
    chinese, korean = historical(source)
    if (len(chinese), len(korean)) != (8739, 4620):
        raise AssertionError("Unexpected release mappings")
    for path in images:
        data = path.read_bytes()
        for old in (chinese, korean):
            block = b"".join(struct.pack("<II", k, v) for k, v in old.items())
            if block in data:
                raise AssertionError(f"Original Han mapping present in {path}")

    with tempfile.TemporaryDirectory() as temp:
        probe = Path(temp) / "probe.c"
        so = Path(temp) / "probe.so"
        probe.write_text("""
#include <stdint.h>
#include <string.h>
#include "reloq_cjk_characters.h"
uint32_t fold(uint32_t c) { return chinese_form(c); }
uint32_t hanja(uint32_t c) { return korean_form(c); }
const char *name(uint32_t c) { return korean_jamo_name(c); }
void syllable(uint32_t i, char *out) {
    strcpy(out, korean_onsets[i/588]);
    strcat(out, korean_vowels[i/28%21]);
    strcat(out, korean_codas[i%28]);
}
""", encoding="ascii")
        subprocess.run(["cc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-shared", "-fPIC", "-I" + str(ROOT / CJK), str(probe), "-o", str(so)],
                       check=True)
        core = ctypes.CDLL(str(so))
        for f in (core.fold, core.hanja, core.name):
            f.argtypes = [ctypes.c_uint32]
            f.restype = ctypes.c_uint32
        core.name.restype = ctypes.c_char_p
        core.syllable.argtypes = [ctypes.c_uint32, ctypes.c_char_p]
        core.syllable.restype = None
        # The reader calls chinese_form only for ideographs. The old
        # punctuation and kana conversions cannot be reached by this path.
        for cp in [*range(65536), 0x10000, 0x14e00, 0x14e01, 0x1fa0d, 0x10ffff]:
            han = 0x3400 <= cp <= 0x9fff or 0xf900 <= cp <= 0xfaff
            if core.fold(cp) != (chinese.get(cp, cp) if han else cp):
                raise AssertionError(("Mandarin", hex(cp)))
            if core.hanja(cp) != korean.get(cp, cp):
                raise AssertionError(("Korean", hex(cp)))
        old = (source / CJK / "reloq_korean_extra.inc").read_text(encoding="ascii")
        names = {int(k): v.encode() for k, v in re.findall(r'\{(\d+),"([^"]*)"\}', old)}
        if set(names) != set(range(0x3131, 0x318f)):
            raise AssertionError("Unexpected jamo range")
        for cp in range(0x3130, 0x3190):
            if core.name(cp) != names.get(cp, b""):
                raise AssertionError(("jamo", hex(cp)))
        old = (source / CJK / "reloq_cjk_data.inc").read_text(encoding="ascii")

        def tokens(name):
            body = old.split("korean_" + name + "[]={", 1)[1].split("};", 1)[0]
            return re.findall('"([^"]*)"', body)

        initials, vowels, finals = map(tokens, ("onsets", "vowels", "codas"))
        buf = ctypes.create_string_buffer(64)
        for i in range(11172):
            core.syllable(i, buf)
            expected = initials[i//588] + vowels[(i//28) % 21] + finals[i%28]
            if buf.value != expected.encode():
                raise AssertionError(("Hangul", hex(i + 0xac00)))
    print("CJK character lookup passed for the BMP, supplementary boundaries, "
          "94 compatibility jamo and all 11172 modern syllables")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", type=Path, required=True)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    check(args.reference_source, args.image)
