#!/usr/bin/env python3
"""Check English regeneration and former lead contexts against a separate checkout."""
import argparse
import ctypes
import importlib.util
from pathlib import Path
import subprocess
import tempfile

from test_reloq_packed_set_tables import read_sets
from test_reloq_spelling_actions import ROOT, PROVIDER, alphabet


def check(reference, images, tmp):
    spec = importlib.util.spec_from_file_location("sets", ROOT / PROVIDER / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    source, library = tmp / "sense.c", tmp / "sense.so"
    source.write_text('#include "reloq61_english_lead.h"\n'
                      'int test_sense(const char *w) { return lead_follower(w); }\n',
                      encoding="ascii")
    src = ROOT / PROVIDER / "src"
    subprocess.run(["cc", "-std=gnu11", "-O2", "-Wall", "-Werror", "-fPIC", "-shared",
                    "-DEVV_ARENA=1", "-DEVV_NO_BYTECODE", f"-I{src}", f"-I{src / 'port'}",
                    f"-I{src / 'delta'}", str(source), "-o", str(library)], check=True)
    sense = ctypes.CDLL(str(library)).test_sense
    sense.argtypes = [ctypes.c_char_p]
    sense.restype = ctypes.c_int
    total = 0
    for tag in ("enus61", "engb61"):
        relative = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        old, new = reference / relative, ROOT / relative
        original, candidate = sets.model_from_c(old), sets.model_from_c(new)
        expected = sets.native_sets(sets.native_actions(original, tag), tag)
        if expected != candidate or sets.native_sets(candidate, tag) != candidate:
            raise AssertionError(f"{tag}: regeneration mismatch")
        if len(original["sets"]["store"]) - len(sets.without_lead(original, tag)["sets"]["store"]) != 768:
            raise AssertionError(f"{tag}: incorrect number of bytes retired")
        glyphs = alphabet(new.with_name(f"delta_link_{tag}.c"))
        for slot, data, size in read_sets(old):
            if slot not in (201, 202):
                continue
            block = data[:size]
            if candidate["sets"]["at"][slot] != (slot, "vacant", 0):
                raise AssertionError(f"{tag}: old set still bound")
            for path, image in [(new, candidate["sets"]["store"]), *images]:
                if block in image:
                    raise AssertionError(f"Old set {tag}/{slot} found in {path}")
            for key in block.rstrip(b"\0").split(b"\0"):
                word = b"".join(glyphs[x] for x in key).decode("cp1252").lower()
                if sense(word.encode("cp1252")) != slot - 200:
                    raise AssertionError((tag, slot, word))
                total += 1
    if total != 202:
        raise AssertionError(f"Expected 202 reference contexts, got {total}")
    print(f"English lead: {total} follower checks passed, both modules regenerate")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-lead-") as directory:
        check(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(directory))
