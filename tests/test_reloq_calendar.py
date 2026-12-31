#!/usr/bin/env python3
"""Check calendar spelling, binding, regeneration and removal in packaged cores."""

import argparse
import ctypes
import importlib.util
from pathlib import Path
import subprocess
import tempfile

from test_reloq_packed_set_tables import read_sets
from test_reloq_spelling_actions import ROOT, PROVIDER, MODULES, alphabet


def check(reference, images, tmp):
    spec = importlib.util.spec_from_file_location("sets", ROOT / PROVIDER / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    modules = dict(MODULES, enus61=["ENGLISH"], engb61=["ENGLISH_BRITAIN"])
    languages = [lang for group in modules.values() for lang in group]
    ids = ", ".join("RELOQ_ECI_" + lang for lang in languages)
    source, library = tmp / "calendar.c", tmp / "calendar.so"
    source.write_text(
        '#include "reloq61_calendar.h"\n'
        'int match(int i, int slot, const wchar_t *word) {\n'
        f'    static const int ids[] = {{ {ids} }};\n'
        '    enum calendar_class k = calendar_request(ids[i], slot);\n'
        '    return k == CAL_NONE ? -1 : calendar_word(k, word);\n}\n', encoding="ascii")
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                    f"-I{ROOT / PROVIDER / 'src'}", f"-I{ROOT / 'include'}",
                    str(source), "-o", str(library)], check=True)
    match = ctypes.CDLL(str(library)).match
    match.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    match.restype = ctypes.c_int
    total = removed = probes = 0
    for tag, aliases in modules.items():
        slots = sets.CALENDAR_SLOTS.get(tag, ())
        for alias in aliases:
            for slot in range(600):
                if (match(languages.index(alias), slot, "") == 0) != (slot in slots):
                    raise AssertionError(f"Unexpected binding for {alias} slot {slot}")
        if not slots:
            continue
        relative = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        old, new = reference / relative, ROOT / relative
        original, candidate = sets.model_from_c(old), sets.model_from_c(new)
        before = sets.without_lead(sets.native_actions(original, tag), tag)
        if sets.native_sets(before, tag) != candidate or sets.native_sets(candidate, tag) != candidate:
            raise AssertionError(f"{tag}: regeneration mismatch")
        removed += len(before["sets"]["store"]) - len(sets.without_calendar(before, tag)["sets"]["store"])
        letters = alphabet(new.with_name(f"delta_link_{tag}.c"))
        for slot, data, size in read_sets(old):
            if slot not in slots:
                continue
            block = data[:size]
            if not block or candidate["sets"]["at"][slot] != (slot, "vacant", 0):
                raise AssertionError((tag, slot, "bad reference or unretired slot"))
            for path, image in [(new, candidate["sets"]["store"]), *images]:
                if block in image:
                    raise AssertionError(f"Old set {tag}/{slot} found in {path}")
            words = {b"".join(letters[c] for c in key).decode("cp1252")
                     for key in block.rstrip(b"\0").split(b"\0")}
            total += len(words)
            if tag in ("frfr61", "frca61") and slot == 59:
                words.add("septembre")
            if tag == "fifi" and slot == 97:
                words.add("toukokuuta")
            tests = {"", "mar", "Mai", "ma", "may", "Sep", "sept", "Sept", "Mar.", "Juni", "hier"}
            for word in words:
                tests.update((word, word.lower(), word.title(), word.upper(), word + "s",
                              word + ".", "x" + word, word[:-1], word[:3], word[:4]))
            for lang in aliases:
                for word in tests:
                    got = match(languages.index(lang), slot, word)
                    if got != int(word in words):
                        raise AssertionError((tag, slot, word, got))
                    probes += 1
    if total != 348 or removed != 2517:
        raise AssertionError((total, removed))
    print(f"Calendar: {total} old entries, {probes} probes, {removed} bytes removed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-calendar-") as directory:
        check(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(directory))
