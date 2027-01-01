"""Check the real Mandarin C lookup and all accepted 2.7.0 lexical readings."""
import argparse
import ctypes
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import generate_mandarin_readings as model


def check(source, images):
    old = (source / model.WORDS).read_text(encoding="ascii")
    new = (ROOT / model.WORDS).read_text(encoding="ascii")
    if old[old.index(model.TAIL):] != new[new.index(model.TAIL):]:
        raise AssertionError("Unrelated variant or Hangul tables changed")
    old_pool = bytes(map(int, old.split("chinese_strings[]={", 1)[1].split("};", 1)[0].strip().rstrip(",").split(",")))
    for image in images:
        if old_pool in image.read_bytes():
            raise AssertionError(f"Original combined pool present in {image}")
    expected = {}
    for key, tag, reading in model.reference(source):
        # The old binary search returns the first matching row.
        expected.setdefault(key, (tag, reading))
    with tempfile.TemporaryDirectory() as folder:
        src, lib = Path(folder) / "mandarin.c", Path(folder) / "mandarin.so"
        src.write_text("""
#include <stdint.h>
#include "reloq_cjk_data.inc"
#include "reloq_mandarin_reading.h"
size_t entries(void) { return sizeof chinese_words / sizeof chinese_words[0]; }
int lookup(const char *text, char *out) {
    const struct chinese_word *w = find_word(text);
    if (!w) return -1;
    char scratch[MANDARIN_READING_SIZE];
    const char *s = mandarin_reading(w, scratch);
    if (!s || strlen(s) >= MANDARIN_READING_SIZE) return -2;
    strcpy(out, s);
    return w->category + (w->reading ? 256 : 0);
}
""", encoding="ascii")
        subprocess.run(["cc", "-O2", "-std=c11", "-fPIC", "-shared", "-Wall", "-Wextra",
                        "-Wno-unused-const-variable", "-Werror", "-I" + str(ROOT / model.CJK),
                        str(src), "-o", str(lib)], check=True)
        core = ctypes.CDLL(str(lib))
        core.entries.restype = ctypes.c_size_t
        if core.entries() != len(expected):
            raise AssertionError("Changed spelling coverage")
        buf = ctypes.create_string_buffer(57)
        core.lookup.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        core.lookup.restype = ctypes.c_int
        regular = 0
        for key, (tag, reading) in expected.items():
            code = core.lookup(key.encode(), buf)
            if code < 0 or code % 256 != tag or buf.value != reading.encode():
                raise AssertionError((key, tag, reading, code, buf.value))
            regular += int(code < 256)
            if core.lookup((key + "#").encode(), buf) != -1:
                raise AssertionError(("prefix", key))
        if (len(expected), regular) != (101602, 91973):
            raise AssertionError((len(expected), regular))
        print(f"Mandarin C lookup: {regular} composed, {len(expected)-regular} exceptional, "
              f"{len(expected)} negative probes, all categories and tones match")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--reference-source", type=Path, required=True)
    args.add_argument("--image", type=Path, action="append", default=[])
    options = args.parse_args()
    check(options.reference_source, options.image)
