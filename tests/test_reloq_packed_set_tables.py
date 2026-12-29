#!/usr/bin/env python3
"""Compare the native set search with the 2.4.1 search on real rule data."""

import ctypes
import re
import struct
import subprocess
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ROOT / "vendor" / "openevv61" / "lang"


def read_sets(path):
    text = path.read_text(encoding="utf-8")

    def array(name):
        match = re.search(
            rf"static const uint8_t\s+{name}\[\]\s*=\s*\{{(.*?)\}};",
            text,
            re.S,
        )
        if not match:
            raise ValueError(f"{path}: missing {name}")
        values = re.sub(r"/\*.*?\*/", "", match[1], flags=re.S)
        return bytes(int(token) for token in re.findall(r"\b\d+\b", values))

    table, store = array("set_table"), array("setent_store")
    match = re.search(
        r"static const uint8_t \*const setent_all\[\]\s*=\s*\{(.*?)\};",
        text,
        re.S,
    )
    if not match:
        raise ValueError(f"{path}: missing set offsets")
    offsets = [int(value) for value in re.findall(r"setent_store\s*\+\s*(\d+)", match[1])]
    if len(table) != 36 * len(offsets):
        raise ValueError(f"{path}: unexpected set table layout")

    for index, offset in enumerate(offsets):
        # setdlookup only searches fields with kind -1, whose initialized
        # width is one byte. E_SETN is the byte span at offset 0x10.
        size = struct.unpack_from("<i", table, index * 36 + 16)[0]
        if size < 0 or offset + size > len(store):
            raise ValueError(f"{path}: invalid span for set {index}")
        # Preserve subsequent bytes: a few real sets have a final entry whose
        # terminator lies beyond the nominal span used for the search.
        yield index, store[offset:] + b"\0\0", size


def accepted_search(store, size, key):
    """The 2.4.1 algorithm, retained only as a regression-test oracle."""
    lower, upper, previous = 0, size - 1, -1
    while upper >= lower:
        middle = (upper + lower) >> 1
        while middle >= 0 and store[middle] != 0:
            middle -= 1
        middle += 1
        if middle == previous:
            return False
        previous = middle
        end = store.index(b"\0", middle)
        entry = store[middle:end]
        if key < entry:
            upper = middle - 1
        elif key == entry:
            return True
        else:
            lower = end + 1
    return False


def main():
    with tempfile.TemporaryDirectory(prefix="reloq-packed-set-") as temporary:
        tmp = Path(temporary)
        source = tmp / "wrapper.c"
        library = tmp / "wrapper.so"
        source.write_text(
            '#include "reloq_packed_set.h"\n'
            'int test_search(const uint8_t *s, size_t n, const uint8_t *k)\n'
            '{ return reloq_packed_set_contains(s, n, k); }\n',
            encoding="utf-8",
        )
        subprocess.run(
            ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
             "-fPIC", "-shared", f"-I{ROOT / 'include'}", str(source), "-o", str(library)],
            check=True,
        )
        search = ctypes.CDLL(str(library)).test_search
        search.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p]
        search.restype = ctypes.c_int

        cases = sets = 0
        paths = sorted(LANGUAGES.glob("*/delta_sets_*.c"))
        # Japanese has no generic sets or action store since dev27.
        expected = {p.parent.name for p in LANGUAGES.glob("*/delta_lang_*.c")}
        expected -= {"jajp61", "elgr61"}
        if {path.parent.name for path in paths} != expected:
            raise AssertionError("Unexpected language coverage for provider tables")
        for path in paths:
            for index, data, size in read_sets(path):
                storage = ctypes.create_string_buffer(data, len(data))
                tokens = [token for token in data[:size].split(b"\0") if token]
                if size and data[size - 1] != 0:
                    last_start = data.rfind(b"\0", 0, size) + 1
                    last_end = data.index(b"\0", size)
                    tokens.append(data[last_start:last_end])
                probes = {b"", b"\x01", b"\xff"}
                for token in tokens:
                    if len(token) > 254:
                        continue
                    probes.update((token, token[:-1]))
                    if token[-1] < 255:
                        probes.add(token[:-1] + bytes([token[-1] + 1]))
                    if len(token) < 254:
                        probes.add(token + b"\x01")
                for key in probes:
                    expected = accepted_search(data, size, key)
                    actual = bool(search(storage, size, key))
                    if actual != expected:
                        raise AssertionError(
                            f"{path.parent.name}, set {index}, span {size}, "
                            f"key {key!r}: accepted={expected}, native={actual}"
                        )
                    cases += 1
                sets += 1
        if len(paths) < 13 or sets < 2000 or cases < 500000:
            raise AssertionError("language corpus unexpectedly incomplete")
        print(f"Packed sets: {cases} probes on {sets} sets in {len(paths)} language modules matched 2.4.1")


if __name__ == "__main__":
    main()
