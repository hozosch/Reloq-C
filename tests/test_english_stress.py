"""Verify the spelling and dialect boundaries of the English stress rules."""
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
    source, library = tmp / "stress.c", tmp / "stress.so"
    source.write_text(
        '#include "reloq61_english_stress.h"\n'
        'int match(int lang, int slot, const wchar_t *word) {\n'
        '    enum english_stress k = english_stress_request(lang, slot);\n'
        '    return k == EN_STRESS_NONE ? -1 : english_stress_matches(lang, k, word);\n'
        '}\n', encoding="ascii")
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                    f"-I{ROOT / PROVIDER / 'src'}", f"-I{ROOT / 'include'}",
                    str(source), "-o", str(library)], check=True)
    match = ctypes.CDLL(str(library)).match
    match.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    match.restype = ctypes.c_int
    entries = probes = removed = 0
    for tag, dialect in (("enus61", 0x10000), ("engb61", 0x10001)):
        relative = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        old, new = reference / relative, ROOT / relative
        original, candidate = sets.model_from_c(old), sets.model_from_c(new)
        earlier = sets.without_numerals(sets.without_calendar(sets.without_lead(
            sets.native_actions(original, tag), tag), tag), tag)
        for model in (earlier, candidate):
            if sets.native_sets(model, tag) != candidate:
                raise AssertionError(f"{tag}: regeneration mismatch")
        stress = sets.without_word_blocks(earlier, tag, sets.ENGLISH_STRESS_SETS[tag])
        removed += len(earlier["sets"]["store"]) - len(stress["sets"]["store"])
        glyphs = alphabet(new.with_name(f"delta_link_{tag}.c"))
        groups = {}
        for slot, data, size in read_sets(old):
            if slot not in sets.ENGLISH_STRESS_SETS[tag]:
                continue
            block = data[:size]
            if not block or candidate["sets"]["at"][slot] != (slot, "vacant", 0):
                raise AssertionError((tag, slot, "unretired slot"))
            for path, target in [(new, candidate["sets"]["store"]), *images]:
                if block in target:
                    raise AssertionError(f"Old stress group {tag}/{slot} in {path}")
            groups[slot] = {b"".join(glyphs[x] for x in k).decode("ascii")
                            for k in block.rstrip(b"\0").split(b"\0")}
            entries += len(groups[slot])
        words = {"", " ", "con", "trans", "re", "porter", "exporter", "process", "récorder"}
        for group in groups.values():
            for word in group:
                words.update((word, word.upper(), word.title(), word[1:], word[:-1],
                              word + "s", word + "ed", "x" + word, word + ".", word + " "))
        for slot in range(600):
            if (match(dialect, slot, "") == 0) != (slot in groups) or match(0x40000, slot, "") != -1:
                raise AssertionError((tag, slot, "request binding"))
        for slot, group in groups.items():
            for word in words:
                if match(dialect, slot, word) != int(word in group):
                    raise AssertionError((tag, slot, word, word in group))
                probes += 1
    if (entries, removed) != (171, 1472):
        raise AssertionError((entries, removed))
    print(f"English stress: {entries} reference entries, {probes} probes, {removed} bytes removed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-stress-") as directory:
        check(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(directory))
