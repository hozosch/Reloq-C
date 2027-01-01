"""Check ReLoq character classes, phoneme variants and all native field writes."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REL = Path("vendor/openevv61")
PROVIDER = ROOT / REL
sys.path.insert(0, str(PROVIDER / "tools"))
from evv import sibling

link = sibling("module/link")
features = sibling("module/input_features")


def check(source, tmp, sanitize, images):
    for retired in ("src/delta/delta_tables.c", "tools/engine/runtime-tables.py"):
        assert not (PROVIDER / retired).exists(), retired
    cases = []
    calls = []
    files = []
    legacy = {}
    inputs = phones = fields = 0
    before = after = 0
    for tag in features.LANGUAGES:
        relative = REL / "lang" / tag / (tag + ".statements")
        previous, sizes = link.read_text(source / relative)
        current, current_sizes = link.read_text(ROOT / relative)
        assert current[1]["variants"] is None, tag
        original = previous[1].copy()
        legacy[tag] = original["variants"]
        previous[1]["variants"] = None
        assert previous == current and sizes == current_sizes, tag
        previous[1] = original
        assert b"".join(features.records(tag, current[1])) == legacy[tag], tag
        before += len(legacy[tag])
        after += sum(map(len, features.classes(tag, current[1])))
        output = Path(link.out_path(tag))
        made = tmp / output.name
        link.emit(current, sizes, made, tag)
        assert output.read_bytes() == made.read_bytes(), tag
        assert b"p_vfp" not in made.read_bytes(), tag
        files.append(output)
        calls.append(f"CHECK({tag}, {len(previous)});")
        for stream, entry in enumerate(previous):
            for field in entry["field"]:
                offset, width = field["write"]
                expected = bytearray([0xcc] * entry["length"])
                expected[offset:offset + width] = bytes.fromhex("17 4a b5 e9")[:width]
                cases.append((tag, entry["name"], field["name"], expected))
                fields += 1
            if entry["variants"] is None:
                continue
            width = entry["field"][0]["read"]
            count = len(entry["field"][0]["values"])
            # A few phone tables have a final alignment byte.
            assert len(entry["variants"]) == count * width + (count * width % 2 if stream != 1 else 0)
            for key in range(256 if stream == 1 else count):
                expected = bytearray(entry["fresh"])
                expected[width] = key
                if key < count:
                    start = key * width
                    expected[:width] = entry["variants"][start:start + width]
                    if stream == 1:
                        inputs += 1
                    else:
                        phones += 1
                cases.append((tag, entry["name"], key, expected))

    (tmp / "check_input.inc").write_text("\n".join(calls) + "\n")
    includes = [tmp, PROVIDER / "include", ROOT / "include", PROVIDER / "src"]
    includes.extend(p for p in (PROVIDER / "src").rglob("*") if p.is_dir())
    flags = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-no-pie"] if sanitize else []
    exe = tmp / "probe"
    subprocess.run(["cc", "-std=gnu11", "-O2", "-fno-strict-aliasing", "-DEVV_ARENA=1",
                    "-DEVV_NO_BYTECODE", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
                    *flags, *(f"-I{p}" for p in includes), ROOT / "tests/reloq_input_features.c",
                    PROVIDER / "src/delta/delta.c", PROVIDER / "lang/zhcn61/foreign_bank_zhcn61.c",
                    *files, "-o", exe], check=True)
    data = subprocess.check_output([exe])
    pos = 0
    for tag, stream, key, expected in cases:
        end = pos + len(expected) + 2
        assert data[pos:end] == b"\xcc" + expected + b"\xcc", (tag, stream, key, data[pos:end], expected)
        pos = end
    assert len(data) == pos
    assert (inputs, phones, fields) == (2898, 599, 826)
    for path in images:
        image = path.read_bytes()
        for tag, payload in legacy.items():
            assert payload not in image, (path, tag)
    print(f"{inputs} characters, {phones} phones, {fields} field writes, "
          f"{before} to {after} bytes of input features")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", type=Path, required=True)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--image", type=Path, action="append", default=[])
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        check(args.reference_source.resolve(), Path(directory), args.sanitize, args.image)
