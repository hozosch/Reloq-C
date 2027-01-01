"""Verify the spelling and dialect boundaries of the English phrase rules."""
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
    source, library = tmp / "phrase.c", tmp / "phrase.so"
    source.write_text(
        '#include "reloq61_english_phrase.h"\n'
        'int match(int lang, int slot, const wchar_t *word) {\n'
        '    int k = english_phrase_request(lang, slot);\n'
        '    return k ? english_phrase_matches(k, word) : -1;\n'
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
        earlier = sets.without_word_blocks(earlier, tag, sets.ENGLISH_STRESS_SETS[tag])
        for model in (earlier, candidate):
            if sets.native_sets(model, tag) != candidate:
                raise AssertionError(f"{tag}: regeneration mismatch")
        converted = sets.without_word_blocks(earlier, tag, sets.ENGLISH_PHRASE_SETS)
        removed += len(earlier["sets"]["store"]) - len(converted["sets"]["store"])
        glyphs = alphabet(new.with_name(f"delta_link_{tag}.c"))
        groups = {}
        for slot, data, size in read_sets(old):
            if slot not in sets.ENGLISH_PHRASE_SETS:
                continue
            block = data[:size]
            if not block or candidate["sets"] != dict(at=[], store=b""):
                raise AssertionError((tag, slot, "unretired slot"))
            for path, target in [(new, candidate["sets"]["store"]), *images]:
                if block in target:
                    raise AssertionError(f"Old phrase group {tag}/{slot} in {path}")
            groups[slot] = {b"".join(glyphs[x] for x in k).decode("ascii")
                            for k in block.rstrip(b"\0").split(b"\0")}
            entries += len(groups[slot])
        words = {"", " ", "can’t", "tryed", "stoped", "runing", "liveing", "felled",
                 "buyed", "gived", "goen", "acrossed", "récorder", "a" * 50}
        for group in groups.values():
            for word in group:
                words.update((word, word.upper(), word.title(), word[1:], word[:-1],
                              "x" + word, word + "x", word + ".", word + " "))
                words.update(word + suffix for suffix in ("s", "ed", "ing", "'s", "'t"))
        for slot in range(600):
            if (match(dialect, slot, "") == 0) != (slot in groups) or match(0x40000, slot, "") != -1:
                raise AssertionError((tag, slot, "request binding"))
        for slot, group in groups.items():
            for word in words:
                if match(dialect, slot, word) != int(word in group):
                    raise AssertionError((tag, slot, word, word in group))
                probes += 1
    if (entries, removed) != (1050, 6944):
        raise AssertionError((entries, removed))
    print(f"English phrase: {entries} reference entries, {probes} probes, {removed} bytes removed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-phrase-") as directory:
        check(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(directory))
