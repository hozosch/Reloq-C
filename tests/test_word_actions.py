"""Check native word selectors, their compound boundaries and release bindings."""
import argparse
import ctypes
import importlib.util
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

from test_reloq_indexed_dict_tables import accepted_search, read_actions
from test_reloq_spelling_actions import ROOT, PROVIDER, alphabet

sys.path.insert(0, str(ROOT / "tools"))
from audit_issue81_payloads import arrays
from generate_word_actions import OUTPUT, families


def compile_lookup(folder):
    source = folder / "test.c"
    lib = folder / "words.so"
    source.write_text("""
#include "reloq61_word_actions.h"
int lookup(int lang, int slot, const char *key) {
    uint8_t split = 255;
    int action = word_action(lang, slot, key, &split);
    return action + 65536 * split;
}
""", encoding="ascii")
    subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-Werror", "-std=c11",
                    "-fPIC", "-shared", "-I" + str(ROOT / PROVIDER / "src"),
                    "-I" + str(ROOT / "include"), str(source), "-o", str(lib)], check=True)
    lookup = ctypes.CDLL(str(lib)).lookup
    lookup.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_char_p]
    lookup.restype = ctypes.c_int
    return lookup


def check(source, images, tmp):
    spec = importlib.util.spec_from_file_location("sets", ROOT / PROVIDER / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    lookup = compile_lookup(tmp)
    total = distinct = probes = splits = 0
    for tag, lang in (("enus61", 0x10000), ("engb61", 0x10001), ("kokr61", 0xa0000)):
        korean = tag == "kokr61"
        slots = sets.KOREAN_WORD_ACTIONS if korean else sets.ENGLISH_WORD_ACTIONS
        planned = families("korean" if korean else "english")
        path = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        glyphs = alphabet((ROOT / path).with_name(f"delta_link_{tag}.c"))
        original, candidate = sets.model_from_c(source / path), sets.model_from_c(ROOT / path)
        for data in (original, candidate):
            if sets.native_sets(sets.native_actions(data, tag), tag) != candidate:
                raise AssertionError((tag, "unstable regeneration"))
        for slot in range(-1, 32):
            if slot not in slots and any(lookup(lang, slot, s) for s in (b"air", b"Jan", b"ta", b"1")):
                raise AssertionError((tag, slot, "incorrect binding"))
        offsets = sorted({at for _, _, at in original["acts"]["at"]} | {len(original["acts"]["store"])})
        for slot, buf, idx, base, keys in read_actions(source / path):
            if slot not in slots:
                continue
            if (candidate["acts"]["at"][slot] != (slot, "vacant", 0) or
                    any(candidate["act_table"][40 * slot:40 * (slot + 1)])):
                raise AssertionError((tag, slot, "old action still bound"))
            block = buf[idx:min(at for at in offsets if at > idx)]
            if len(block) >= 64:
                for file, binary in [(path, candidate["acts"]["store"]), *images]:
                    if block in binary:
                        raise AssertionError((file, tag, slot, "old block found"))
            answers = {}
            for key in keys:
                if not all(len(glyphs[x]) == 1 and glyphs.count(glyphs[x]) == 1 for x in key):
                    raise AssertionError((tag, slot, "ambiguous key", key))
                letters = b"".join(glyphs[x] for x in key)
                # Repeated keys use the answer reached by the original search.
                pos = base + accepted_search(buf, idx, base, len(keys), key)
                if pos < base:
                    raise AssertionError((tag, slot, letters))
                left, right, action = struct.unpack_from("<BBH", buf, pos)
                if right != 255 or (left != 255 and not (slot == 6 and not korean)):
                    raise AssertionError((tag, slot, "unsupported endpoint"))
                split = 0 if left == 255 else left
                answers[letters] = action + 65536 * split
                total += 1
                splits += bool(split)
            if set(answers) != set(planned[slot]):
                raise AssertionError((tag, slot, "word inventory changed"))
            distinct += len(answers)
            cases = {b"", b" ", b"?", b"0", b"X" * 255}
            for term in answers:
                cases.update((term, term[:-1], term[1:], term.upper(), term.lower(),
                              term + b"x", term + b"s", b"x" + term, term + b"."))
            for key in cases:
                actual = lookup(lang, slot, key)
                if actual != answers.get(key, 0):
                    raise AssertionError((tag, slot, key, actual, answers.get(key)))
                probes += 1
    if (total, distinct, splits) != (9511, 9484, 562):
        raise AssertionError((total, distinct, splits))
    for language in (0x40000, 0x60000, 0x80000):
        if lookup(language, 22, b"Jan") or lookup(language, 1, b"ta"):
            raise AssertionError("Unexpected dialect")
    for path, binary in images:
        for name, blob in arrays(OUTPUT, "(english|korean)_action_(words|pairs)"):
            if blob not in binary:
                raise AssertionError((path, name, "missing selector data"))
    print(f"Native actions: {total} indexed entries, {distinct} distinct bindings, "
          f"{splits} boundaries and {probes} probes matched 2.7.0")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", type=Path, required=True)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        check(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(directory))
