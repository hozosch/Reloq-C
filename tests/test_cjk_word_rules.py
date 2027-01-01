"""Compare complete Mandarin and Korean spelling spans to a separate release."""
import argparse
import ctypes
import importlib.util
from pathlib import Path
import subprocess
import tempfile

from test_reloq_packed_set_tables import accepted_search, read_sets
from test_reloq_spelling_actions import ROOT, PROVIDER, alphabet


def check(reference, images, tmp):
    spec = importlib.util.spec_from_file_location("sets", ROOT / PROVIDER / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    source, library = tmp / "cjk.c", tmp / "cjk.so"
    source.write_text(
        '#include "reloq61_cjk_words.h"\n'
        'int match(int lang, int slot, const wchar_t *s) {\n'
        '    return cjk_word_request(lang, slot) ? cjk_word_matches(lang, slot, s) : -1;\n'
        '}\n', encoding="ascii")
    subprocess.run(["cc", "-O2", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC",
                    "-shared", f"-I{ROOT / PROVIDER / 'src'}", f"-I{ROOT / 'include'}",
                    str(source), "-o", str(library)], check=True)
    match = ctypes.CDLL(str(library)).match
    match.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    match.restype = ctypes.c_int
    entries = probes = retired = 0
    for tag, dialect in (("zhcn61", 0x60000), ("zhtw61", 0x60001), ("kokr61", 0xa0000)):
        relative = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        old, new = reference / relative, ROOT / relative
        original, current = sets.model_from_c(old), sets.model_from_c(new)
        for model in (original, current):
            if sets.native_sets(sets.native_actions(model, tag), tag) != current:
                raise AssertionError(f"{tag}: regeneration mismatch")
        for path, target in images:
            for block in (original["set_table"], original["sets"]["store"]):
                if block in target:
                    raise AssertionError(f"{tag}: old table in {path}")
        glyphs = alphabet(new.with_name(f"delta_link_{tag}.c"))
        groups = {}
        selected = sets.KOREAN_PARTICLES if tag == "kokr61" else range(7)
        for slot, data, size in read_sets(old):
            if slot not in selected:
                continue
            if (current["sets"]["at"][slot] != (slot, "vacant", 0) or
                    any(current["set_table"][slot*36:(slot+1)*36])):
                raise AssertionError((tag, slot, "unretired slot"))
            keys = {k for k in data[:size].split(b"\0") if k and accepted_search(data, size, k)}
            count = int.from_bytes(original["set_table"][slot*36+12:slot*36+16], "little")
            group = {b"".join(glyphs[x] for x in k).decode("ascii") for k in keys}
            if len(group) != count or any(len(w) > 24 for w in group):
                raise AssertionError((tag, slot, "unexpected accepted set", count, len(group)))
            groups[slot] = group
            entries += count
            retired += 1
        for slot in range(-1, 580):
            if (match(dialect, slot, "") == 0) != (slot in groups) or match(0x40000, slot, "") != -1:
                raise AssertionError((tag, slot, "request binding"))
        words = {"", " ", "ba3", "bao3bao0", "ba3shou0", "é", "a" * 25, "ＡＯＬ"}
        for w in set.union(*groups.values()):
            words.update((w, w.upper(), w.lower(), w.swapcase(), w[1:], w[:-1],
                          w + "x", "x" + w, w + ".", w + " ", w + w))
            words.update(w[:i] + w[i+1:] for i in range(len(w)))
            if tag != "kokr61":
                words.update(w[:i] + str(tone) + w[i+1:] for i, c in enumerate(w)
                             if c.isdigit() for tone in range(6))
        if tag == "kokr61":
            # Cross the observed bases with both licensed and unlicensed endings.
            suffixes = "N nUN UN maN maNUN nam a na nama maNirato paKKe paKKeN paKKenUN ".split()
            suffixes += "macE macEto to tUN tUNci cocha cochato rato khEnyENG ya I wa ka rUL UL".split()
            bases = {w[:-len(end)] for group in groups.values() for w in group
                     for end in suffixes if w.endswith(end)}
            words.update(base + end for base in bases for end in suffixes)
        for slot, group in groups.items():
            for word in words:
                if match(dialect, slot, word) != int(word in group):
                    raise AssertionError((tag, slot, word, word in group))
                probes += 1
    if (retired, entries) != (30, 1183):
        raise AssertionError((retired, entries))
    print(f"CJK spelling: {entries} reference entries, {retired} retired sets, {probes} probes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-cjk-") as directory:
        check(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(directory))
