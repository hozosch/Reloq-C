#!/usr/bin/env python3
"""Compile and run the actual shared character and syllable count rules."""

import os
import shlex
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / "vendor" / "openevv61"
TAGS = ("dede61", "enus61", "engb61", "eses61", "esmx61", "fifi",
        "frca61", "frfr61", "itit61", "jajp61", "ptbr", "zhcn61", "kokr61")


def main():
    with tempfile.TemporaryDirectory(prefix="reloq-projections-") as temporary:
        executable = Path(temporary) / "test-projections"
        provider_object = Path(temporary) / "input-counts.o"
        includes = (PROVIDER / "include", PROVIDER / "src", PROVIDER / "src/delta",
                    PROVIDER / "src/port", ROOT / "include")
        adapters = [PROVIDER / "lang" / tag / f"input_rules_{tag}.c" for tag in TAGS]
        common = shlex.split(os.environ.get("CC", "cc")) + [
            "-std=gnu11", "-O2", "-Wall", "-Wextra", "-fno-strict-aliasing",
            "-ffunction-sections", "-fdata-sections", "-DEVV_ARENA=1", "-DEVV_NO_BYTECODE",
            *(f"-I{path}" for path in includes),
        ]
        # Unused pre-existing provider traversal helpers can emit warnings on
        # older GCC. Match the provider's warning policy for that source only.
        subprocess.run(common + ["-c", str(PROVIDER / "src/reloq61_input_counts.c"),
                                 "-o", str(provider_object)], check=True)
        command = common + [
            "-Werror", str(ROOT / "tests/test_reloq_input_projection.c"),
            *(str(path) for path in adapters), str(provider_object),
            "-Wl,--gc-sections", "-o", str(executable),
        ]
        subprocess.run(command, check=True)
        subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    main()
