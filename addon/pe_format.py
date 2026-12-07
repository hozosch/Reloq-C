"""Checks for the native libraries included with the add-on packages."""
import struct


def assert_x64_pe(dll: bytes) -> None:
    if len(dll) < 0x100 or dll[:2] != b"MZ":
        raise ValueError("eci.dll is not a Windows PE DLL")
    pe_offset = struct.unpack_from("<I", dll, 0x3C)[0]
    if pe_offset + 26 > len(dll) or dll[pe_offset:pe_offset + 4] != bytes((0x50, 0x45, 0, 0)):
        raise ValueError("eci.dll has no valid PE header")
    machine, = struct.unpack_from("<H", dll, pe_offset + 4)
    magic, = struct.unpack_from("<H", dll, pe_offset + 24)
    if machine != 0x8664 or magic != 0x20B:
        raise ValueError("eci.dll must be PE32+ x86-64; ARM64 and 32-bit are not bundled")


# Linux package architecture tag -> ELF e_machine.
ELF_MACHINES = {"x64": 62, "arm64": 183}


def elf_arch(data: bytes) -> str:
    """The Linux package architecture of a 64-bit little-endian ELF file."""
    if len(data) < 64 or data[:4] != b"\x7fELF":
        raise ValueError("not an ELF file")
    if data[4] != 2 or data[5] != 1:
        raise ValueError("must be 64-bit little-endian ELF")
    machine, = struct.unpack_from("<H", data, 18)
    for arch, value in ELF_MACHINES.items():
        if machine == value:
            return arch
    raise ValueError(f"unsupported ELF machine {machine}")


def assert_linux_elf(library: bytes, arch: str) -> None:
    """The Linux package's libreloq_eci.so: a shared object for one architecture."""
    try:
        actual = elf_arch(library)
    except ValueError as error:
        raise ValueError(f"libreloq_eci.so: {error}") from None
    if struct.unpack_from("<H", library, 16)[0] != 3 or actual != arch:
        raise ValueError(f"libreloq_eci.so must be a Linux {arch} shared object")


def assert_x86_64_elf(library: bytes) -> None:
    assert_linux_elf(library, "x64")


def assert_aarch64_elf(library: bytes) -> None:
    assert_linux_elf(library, "arm64")


def glibc_floor(library: bytes) -> tuple[int, ...]:
    """The newest GLIBC symbol version an ELF file names, which a system must provide."""
    import re
    versions = {tuple(int(part) for part in match.split(b"."))
                for match in re.findall(rb"GLIBC_(\d+(?:\.\d+)+)\0", library)}
    return max(versions, default=())
