#!/usr/bin/env python3
"""Compile and check the real language initialization adapters."""

import os
import shlex
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROVIDER = ROOT / "vendor" / "openevv61"
TAGS = ("engb61", "eses61", "esmx61", "fifi", "frca61", "frfr61", "itit61",
        "jajp61", "ptbr", "zhcn61", "kokr61")


def main():
    with tempfile.TemporaryDirectory(prefix="reloq-language-init-") as temporary:
        executable = Path(temporary) / "test-language-init"
        includes = (PROVIDER / "include", PROVIDER / "src", PROVIDER / "src/delta",
                    PROVIDER / "src/port", ROOT / "include")
        adapters = [PROVIDER / "lang" / tag / f"scalar_rules_{tag}.c" for tag in TAGS]
        adapters += [PROVIDER / "lang" / tag / f"token_rules_{tag}.c"
                     for tag in TAGS if tag not in ("fifi", "itit61")]
        flags = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"] if os.environ.get("RELOQ_SANITIZE") else []
        command = shlex.split(os.environ.get("CC", "cc")) + [
            "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-fno-strict-aliasing",
            "-DEVV_ARENA=1", "-DEVV_NO_BYTECODE", *(f"-I{path}" for path in includes),
            *flags, str(ROOT / "tests/test_reloq_language_init.c"),
            *(str(path) for path in adapters), "-o", str(executable),
        ]
        subprocess.run(command, check=True)
        subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    main()
