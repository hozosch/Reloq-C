#!/usr/bin/env python3
"""Compare number grammar requests and retired blocks with a 2.7.0 checkout."""

import argparse
import ctypes
import importlib.util
from pathlib import Path
import subprocess
import tempfile

from test_reloq_indexed_dict_tables import accepted_search, read_actions
from test_reloq_packed_set_tables import read_sets
from test_reloq_spelling_actions import ROOT, PROVIDER, MODULES, alphabet


def compile_rules(tmp, languages):
    ids = ", ".join("RELOQ_ECI_" + lang for lang in languages)
    source, library = tmp / "numerals.c", tmp / "numerals.so"
    source.write_text(
        '#include "reloq61_numerals.h"\n'
        'int match(int i, int action, int slot, const wchar_t *word) {\n'
        f'    static const int ids[] = {{ {ids} }};\n'
        '    if (action) return numeral_action(ids[i], slot, word);\n'
        '    enum numeral_class k = numeral_request(ids[i], slot);\n'
        '    return k == NUM_NONE ? -1 : numeral_word(k, word);\n}\n', encoding="ascii")
    subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-fPIC", "-shared",
                    f"-I{ROOT / PROVIDER / 'src'}", f"-I{ROOT / 'include'}",
                    str(source), "-o", str(library)], check=True)
    match = ctypes.CDLL(str(library)).match
    match.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    match.restype = ctypes.c_int
    return match


def reference_blocks(path, model, tag, sets):
    for slot, data, size in read_sets(path):
        if slot in sets.NUMBER_SETS[tag]:
            block = data[:size]
            yield False, slot, block, dict.fromkeys(block.rstrip(b"\0").split(b"\0"), 1)
    for slot, store, index, base, keys in read_actions(path):
        if slot not in sets.NUMERIC_ACTIONS.get(tag, {}):
            continue
        if model["acts"]["at"][slot][2] != index:
            raise AssertionError((tag, slot, "incorrect index"))
        answers = {}
        stop = base
        for key in keys:
            pos = base + accepted_search(store, index, base, len(keys), key)
            if pos <= base or store[pos:pos+2] != b"\xff\xff":
                raise AssertionError((tag, slot, key, "action changes endpoints"))
            answers[key] = int.from_bytes(store[pos+2:pos+4], "little")
            stop = max(stop, pos + 4)
        yield True, slot, store[index:stop], answers


def check(reference, images, tmp):
    spec = importlib.util.spec_from_file_location("sets", ROOT / PROVIDER / "tools/module/sets.py")
    sets = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(sets)
    modules = dict(MODULES, enus61=["ENGLISH"], engb61=["ENGLISH_BRITAIN"])
    languages = [lang for group in modules.values() for lang in group]
    match = compile_rules(tmp, languages)
    groups = actions = entries = cases = removed = 0
    for tag, aliases in modules.items():
        slots = sets.NUMBER_SETS.get(tag, {})
        for lang in aliases:
            for slot in range(600):
                if (match(languages.index(lang), 0, slot, "") == 0) != (slot in slots):
                    raise AssertionError((lang, slot, "unexpected set binding"))
            for slot in range(32):
                if slot not in sets.NUMERIC_ACTIONS.get(tag, {}):
                    for word in ("1", "€", "uno"):
                        if match(languages.index(lang), 1, slot, word):
                            raise AssertionError((lang, slot, "unexpected action"))
        if not slots:
            continue
        relative = PROVIDER / "lang" / tag / f"delta_sets_{tag}.c"
        old, new = reference / relative, ROOT / relative
        original, candidate = sets.model_from_c(old), sets.model_from_c(new)
        earlier = sets.without_calendar(sets.without_lead(sets.without_characters(original, tag), tag), tag)
        for model in (original, earlier, candidate):
            if sets.native_sets(sets.native_actions(model, tag), tag) != candidate:
                raise AssertionError(f"{tag}: regeneration mismatch")
        # Later conversions can retire unrelated sets in the same module.
        for key in ("sets", "acts"):
            converted = sets.without_numerals(earlier, tag, actions=key == "acts")
            removed += len(earlier[key]["store"]) - len(converted[key]["store"])
        glyphs = alphabet(new.with_name(f"delta_link_{tag}.c"))
        for action, slot, block, keys in reference_blocks(old, original, tag, sets):
            kind = "acts" if action else "sets"
            retired = (candidate["acts"] == dict(at=[], store=b"") if action else
                       candidate["sets"]["at"][slot] == (slot, "vacant", 0))
            if not block or not retired:
                raise AssertionError((tag, slot, "missing reference or unretired slot"))
            for path, data in [(new, candidate[kind]["store"]), *images]:
                if block in data:
                    raise AssertionError(f"Old {kind} block {tag}/{slot} found in {path}")
            actions += int(action)
            groups += int(not action)
            words = {b"".join(glyphs[x] for x in k).decode("cp1252"): v for k, v in keys.items()}
            entries += len(words)
            if tag == "fifi" and slot == 21:
                words["kahdeksan"] = 1
            if tag == "ptbr" and slot == 26:
                words.update(dezoito=1, cinquenta=1)
            probes = {"", " ", "0", "10", "0.5", "00", "1st", "first", "mila", "point",
                      "viisi", "kolmea", "kolmeen", "tuhat", "mille", "quatre", "zwei", "€", "€5"}
            for word in words:
                probes.update((word, word.upper(), word.title(), word[1:], word[:-1],
                               word + "s", word + "a", "x" + word, word + "x", word + "."))
            for lang in aliases:
                for word in probes:
                    got = match(languages.index(lang), action, slot, word)
                    if got != words.get(word, 0):
                        raise AssertionError((lang, kind, slot, word, got, words.get(word, 0)))
                    cases += 1
    if (groups, actions, entries, removed) != (28, 3, 713, 5889):
        raise AssertionError((groups, actions, entries, removed))
    print(f"Numerals: {groups} sets, {actions} actions, {entries} reference entries, "
          f"{cases} decisions, {removed} bytes removed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", required=True, type=Path)
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="reloq-numerals-") as directory:
        check(args.reference_source, [(p, p.read_bytes()) for p in args.image], Path(directory))
