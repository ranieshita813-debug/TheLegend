import struct

import pytest

from sc2elf.elf import elf_arch, verify_elf
from sc2elf.errors import Sc2ElfError

LOAD_BASE = 0x400000


def make_elf(payload: bytes, machine: int = 0x3E) -> bytes:
    """Build a minimal ELF64 with one PT_LOAD segment whose entry is the payload."""
    phoff = 64
    header_size = 64 + 56
    filesz = header_size + len(payload)
    entry = LOAD_BASE + header_size
    ident = b"\x7fELF" + bytes([2, 1, 1]) + bytes(9)
    header = ident + struct.pack(
        "<HHIQQQIHHHHHH", 2, machine, 1, entry, phoff, 0, 0, 64, 56, 1, 64, 0, 0
    )
    phdr = struct.pack("<IIQQQQQQ", 1, 5, 0, LOAD_BASE, LOAD_BASE, filesz, filesz, 0x1000)
    return header + phdr + payload


def test_arch_detection(tmp_path):
    x86 = tmp_path / "x86"
    x86.write_bytes(make_elf(b"\x90", machine=0x3E))
    arm = tmp_path / "arm"
    arm.write_bytes(make_elf(b"\x90", machine=0xB7))
    text = tmp_path / "text"
    text.write_text("not an elf")
    assert elf_arch(str(x86)) == "x86_64"
    assert elf_arch(str(arm)) == "aarch64"
    assert elf_arch(str(text)) is None


def test_verify_accepts_matching_payload(tmp_path):
    payload = b"\x90\x90\xc3"
    path = tmp_path / "ok"
    path.write_bytes(make_elf(payload))
    check = verify_elf(str(path), "x86_64", payload)
    assert check.entry == LOAD_BASE + 120
    assert check.payload_offset == 120


def test_verify_rejects_wrong_payload(tmp_path):
    path = tmp_path / "bad"
    path.write_bytes(make_elf(b"\x90\x90\xc3"))
    with pytest.raises(Sc2ElfError, match="does not begin"):
        verify_elf(str(path), "x86_64", b"\xcc\xcc")


def test_verify_rejects_wrong_machine(tmp_path):
    path = tmp_path / "arm"
    path.write_bytes(make_elf(b"\x90", machine=0xB7))
    with pytest.raises(Sc2ElfError, match="expected x86_64"):
        verify_elf(str(path), "x86_64", b"\x90")


def test_verify_rejects_non_elf(tmp_path):
    path = tmp_path / "junk"
    path.write_bytes(b"x" * 100)
    with pytest.raises(Sc2ElfError, match="not an ELF"):
        verify_elf(str(path), "x86_64", b"\x90")
