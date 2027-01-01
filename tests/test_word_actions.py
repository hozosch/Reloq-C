"""Check native word selectors, their compound boundaries and release bindings."""
import argparse
import ctypes
import importlib.util
from pathlib import Path
import struct
from collections import defaultdict
import subprocess
import sys
import tempfile

from test_reloq_indexed_dict_tables import accepted_search, read_actions
from test_reloq_spelling_actions import ROOT, PROVIDER, alphabet

sys.path.insert(0, str(ROOT / "tools"))
from audit_issue81_payloads import arrays
from generate_word_actions import OUTPUT, SLOTS, families


# Reference adapters and all public dialects using them. Keep this explicit
# so a binding to the wrong shared or regional source cannot pass unnoticed.
MODULES = {
    "enus61": ((0x10000,), ("english", "american")),
    "engb61": ((0x10001,), ("english", "british")),
    "kokr61": ((0xa0000,), ("korean",)),
    "dede61": ((0x40000,), ("german",)),
    "eses61": ((0x20000, 0x120000, 0x130000, 0x140000), ("spanish",)),
    "esmx61": ((0x20001,), ("spanish",)),
    "frfr61": ((0x30000,), ("french", "france")),
    "frca61": ((0x30001,), ("french", "quebec")),
    "itit61": ((0x50000,), ("italian",)),
    "zhcn61": ((0x60000,), ("mandarin",)),
    "zhtw61": ((0x60001,), ("mandarin",)),
    "ptbr": ((0x70000,), ("portuguese",)),
    "fifi": ((0x90000,), ("finnish",)),
}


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
    all_keys = defaultdict(set)
    sources = {lang: families(lang) for lang in SLOTS}
    expected = {}
    for tag, (aliases, names) in MODULES.items():
        planned = {}
        for name in names:
            for slot, group in enumerate(sources[name]):
                if group:
                    if slot in planned:
                        raise AssertionError((tag, slot, "overlapping bindings"))
                    planned[slot] = group
        reference_slots = {}
        expected[tag] = reference_slots
        path = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        glyphs = alphabet((ROOT / path).with_name(f"delta_link_{tag}.c"))
        original, candidate = sets.model_from_c(source / path), sets.model_from_c(ROOT / path)
        for data in (original, candidate):
            if sets.native_sets(sets.native_actions(data, tag), tag) != candidate:
                raise AssertionError((tag, "unstable regeneration"))
        if candidate["acts"] != dict(at=[], store=b"") or candidate["act_table"]:
            raise AssertionError((tag, "legacy word store still present"))
        spelling = sets.CHARACTER_ACTIONS[tag][1]
        numbers = sets.NUMERIC_ACTIONS.get(tag, {})
        offsets = sorted({at for _, _, at in original["acts"]["at"]} | {len(original["acts"]["store"])})
        for slot, buf, idx, base, keys in read_actions(source / path):
            if slot == spelling or slot in numbers:
                continue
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
                if right != 255 or (left != 255 and not 0 < left < len(letters)):
                    raise AssertionError((tag, slot, "unsupported endpoint"))
                split = 0 if left == 255 else left
                answers[letters] = action + 65536 * split
                total += 1
                splits += bool(split)
            reference_slots[slot] = answers
            all_keys[slot].update(answers)
            if set(answers) != set(planned[slot]):
                raise AssertionError((tag, slot, "word inventory changed"))
            distinct += len(answers)
        if set(reference_slots) != set(planned):
            raise AssertionError((tag, "unexpected word families"))
    if (total, distinct, splits) != (17086, 17045, 982):
        raise AssertionError((total, distinct, splits))

    # Include every other dialect's keys as negative controls. Check the
    # marker as well as the chosen branch on hits and on misses.
    for tag, (aliases, _) in MODULES.items():
        for slot in range(-1, 32):
            answers = expected[tag].get(slot, {})
            cases = {b"", b" ", b"?", b"0", b"X" * 255} | all_keys[slot]
            for term in answers:
                cases.update((term[:-1], term[1:], term.upper(), term.lower(),
                              term + b"x", term + b"s", b"x" + term, term + b"."))
            for lang in aliases:
                for key in cases:
                    actual = lookup(lang, slot, key)
                    if actual != answers.get(key, 0):
                        raise AssertionError((tag, lang, slot, key, actual, answers.get(key)))
                    probes += 1
    for slot, keys in all_keys.items():
        if any(lookup(0x80000, slot, key) for key in keys):
            raise AssertionError(("unexpected Japanese binding", slot))
    selectors = dict(arrays(OUTPUT, r"[a-z]+_action_(words|pairs)"))
    if set(selectors) != {lang + "_action_" + kind for lang in SLOTS for kind in ("words", "pairs")}:
        raise AssertionError("Missing or unexpected word sources")
    for path, binary in images:
        for name, blob in selectors.items():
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
