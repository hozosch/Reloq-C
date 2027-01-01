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
    # Folded characters and Hangul are checked by test_cjk_characters.py.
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
    return w->category + 256 * w->kind;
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
        counts = [0, 0, 0]
        for key, (tag, reading) in expected.items():
            code = core.lookup(key.encode(), buf)
            if code < 0 or code % 256 != tag or buf.value != reading.encode():
                raise AssertionError((key, tag, reading, code, buf.value))
            counts[code // 256] += 1
            if core.lookup((key + "#").encode(), buf) != -1:
                raise AssertionError(("prefix", key))
        if counts != [93792, 7368, 442]:
            raise AssertionError(counts)
        print(f"Mandarin C lookup: {counts[0]} default, {counts[1]} selected, {counts[2]} literal, "
              f"{len(expected)} negative probes, all categories and tones match")


def check_sources():
    readings = model.Readings(model.primary())
    counts = dict.fromkeys(["default", "direct", "variant", "neutral", "literal"], 0)
    for line in model.LEXICON.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            continue
        key, tag, *choice = line.split("\t")
        field = choice[0] if choice else ""
        readings.decode(key, field)
        if not field:
            kind = "default"
        elif field.startswith("!"):
            kind = "literal"
        elif "~" in field:
            kind = "neutral"
        elif "^" in field:
            kind = "variant"
        else:
            kind = "direct"
        counts[kind] += 1
    if list(counts.values()) != [93792, 6945, 8, 415, 442]:
        raise AssertionError(counts)
    for key, field, expected in (("你们", "", ["ni3", "men0"]),
                                 ("足迹", "2=ji4", ["zu2", "ji4"]),
                                 ("一丘之貉", "1=yi4 4=he2", ["yi4", "qiu1", "zhi1", "he2"]),
                                 ("万象包罗", "4=luo2", ["wan4", "xiang4", "bao1", "luo2"])):
        if readings.decode(key, field) != expected:
            raise AssertionError((key, field))
    # A literal cannot conceal a supported choice. A direct reading
    # cannot be recorded as variant-derived or as an unsupported tone.
    for field in ("!yin2hang2", "2^hang2", "2~hang2", "2=ma1", "3=hang2",
                  "0=hang2", "2=hang2 2=hang2", "2=xing2"):
        try:
            readings.decode("银行", field)
        except ValueError:
            continue
        raise AssertionError(("accepted invalid pronunciation", field))
    print("Mandarin sources", counts)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--reference-source", type=Path, required=True)
    args.add_argument("--image", type=Path, action="append", default=[])
    options = args.parse_args()
    check_sources()
    check(options.reference_source, options.image)
