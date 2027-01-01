#!/usr/bin/env python3
"""Compare indexed dictionary lookup with 2.4.1 on real language data."""

import ctypes
import re
import struct
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ROOT / "vendor" / "openevv61" / "lang"
NOT_FOUND = -(1 << (ctypes.sizeof(ctypes.c_void_p) * 8 - 1))


def read_actions(path):
    text = path.read_text(encoding="utf-8")

    def array(name):
        match = re.search(rf"static const uint8_t\s+{name}\[\]\s*=\s*\{{(.*?)\}};", text, re.S)
        if not match:
            raise ValueError(f"{path}: missing {name}")
        values = re.sub(r"/\*.*?\*/", "", match[1], flags=re.S)
        return bytes(int(token) for token in re.findall(r"\b\d+\b", values))

    table, store = array("act_table"), array("actent_store")
    match = re.search(r"static const uint8_t \*const actent_all\[\]\s*=\s*\{(.*?)\};", text, re.S)
    if not match:
        raise ValueError(f"{path}: missing action offsets")
    offsets = [int(value) for value in re.findall(r"actent_store\s*\+\s*(\d+)", match[1])]
    if len(table) != 40 * len(offsets):
        raise ValueError(f"{path}: unexpected action table layout")
    for action, offset in enumerate(offsets):
        count = struct.unpack_from("<i", table, action * 40 + 12)[0]
        base = offset + count * 2
        if count < 0 or base > len(store):
            raise ValueError(f"{path}: invalid action {action}")
        entries = []
        for i in range(count):
            entry = base + struct.unpack_from("<h", store, offset + i * 2)[0]
            if not 0 <= entry < len(store):
                raise ValueError(f"{path}: invalid key offset in action {action}")
            end = store.index(b"\0", entry)
            entries.append(store[entry:end])
        yield action, store, offset, base, entries


def accepted_search(store, index, base, count, key):
    """The 2.4.1 binary search, retained only as a regression-test oracle."""
    lower, upper = 0, count - 1
    while upper >= lower:
        middle = (upper + lower) >> 1
        start = base + struct.unpack_from("<h", store, index + middle * 2)[0]
        end = store.index(b"\0", start)
        entry = store[start:end]
        if key < entry:
            upper = middle - 1
        elif key > entry:
            lower = middle + 1
        else:
            # The old routine steps once before searching the terminator;
            # this is observable for an empty key.
            value = store.index(b"\0", start + 1) + 1
            return value - base
    return NOT_FOUND


def main():
    with tempfile.TemporaryDirectory(prefix="reloq-indexed-dict-") as temporary:
        tmp = Path(temporary)
        source, library = tmp / "wrapper.c", tmp / "wrapper.so"
        source.write_text(
            '#include "reloq_indexed_dict.h"\n'
            'ptrdiff_t test_search(const uint8_t *i,const uint8_t *s,size_t n,const uint8_t *k)\n'
            '{ const uint8_t *p=reloq_indexed_dict_find(i,s,n,k); return p ? p-s : PTRDIFF_MIN; }\n',
            encoding="utf-8",
        )
        subprocess.run(
            ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
             "-fPIC", "-shared", f"-I{ROOT / 'include'}", str(source), "-o", str(library)],
            check=True,
        )
        search = ctypes.CDLL(str(library)).test_search
        search.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p]
        search.restype = ctypes.c_ssize_t

        # Spelling, numeric and native word cases have their own exhaustive comparison to 2.7.0.
        # Verify the remaining dictionaries per module to detect a missing
        # action even when another module gained entries.
        inventory = {
            "dede61": 1240, "engb61": 834, "enus61": 44,
            "eses61": 509, "esmx61": 509, "fifi": 349,
            "frca61": 1022, "frfr61": 1509, "itit61": 623,
            "kokr61": 0, "ptbr": 416, "zhcn61": 260, "zhtw61": 260,
        }
        cases = actions = entries_count = 0
        paths = sorted(LANGUAGES.glob("*/delta_sets_*.c"))
        # Japanese has no generic sets or action store since dev27.
        expected = {p.parent.name for p in LANGUAGES.glob("*/delta_lang_*.c")}
        expected -= {"jajp61", "elgr61"}
        if {path.parent.name for path in paths} != expected or set(inventory) != expected:
            raise AssertionError("Unexpected language coverage for provider tables")
        for path in paths:
            before = entries_count
            if "_char_name_actentries" in path.read_text(encoding="utf-8"):
                raise AssertionError(f"Retired spelling dictionary restored in {path}")
            for action, store, index, base, entries in read_actions(path):
                storage = ctypes.create_string_buffer(store + b"\0\0", len(store) + 2)
                address = ctypes.addressof(storage)
                probes = {b"", b"\x01", b"\xff"}
                for key in entries:
                    if not key or len(key) > 254:
                        continue
                    probes.update((key, key[:-1]))
                    if key[-1] < 255:
                        probes.add(key[:-1] + bytes([key[-1] + 1]))
                    if len(key) < 254:
                        probes.add(key + b"\x01")
                for key in probes:
                    expected = accepted_search(store + b"\0\0", index, base, len(entries), key)
                    actual = search(address + index, address + base, len(entries), key)
                    if actual != expected:
                        raise AssertionError(
                            f"{path.parent.name}, action {action}, key {key!r}: "
                            f"accepted={expected}, native={actual}"
                        )
                    cases += 1
                actions += 1
                entries_count += len(entries)
            if entries_count - before != inventory[path.parent.name]:
                raise AssertionError(f"{path}: unexpected dictionary size {entries_count - before}")
        if actions != 157 or cases != 28429:
            raise AssertionError(f"incomplete dictionary corpus {actions}, {cases}")
        print(f"Indexed dictionaries: {cases} probes on {entries_count} entries in "
              f"{actions} actions across {len(paths)} language modules matched 2.4.1")


if __name__ == "__main__":
    main()
