import os

import pytest

from sc2elf.build import build_elf, generate_asm
from sc2elf.constants import host_arch
from sc2elf.elf import elf_arch
from sc2elf.errors import Sc2ElfError
from sc2elf.runner import run_binary


class TestGenerateAsm:
    def test_x86_uses_intel_syntax_and_at_sigil(self):
        asm = generate_asm(b"\x90", "x86_64", add_exit_stub=False)
        assert ".intel_syntax noprefix" in asm
        assert ".type _start, @function" in asm
        assert ".byte 0x90" in asm

    def test_aarch64_uses_percent_sigil(self):
        asm = generate_asm(b"\x90", "aarch64", add_exit_stub=False)
        assert "intel_syntax" not in asm
        assert ".type _start, %function" in asm

    def test_exit_stub_is_optional(self):
        with_stub = generate_asm(b"\x90", "x86_64", add_exit_stub=True)
        without = generate_asm(b"\x90", "x86_64", add_exit_stub=False)
        assert "syscall" in with_stub
        assert "syscall" not in without

    def test_bytes_are_wrapped_every_sixteen(self):
        asm = generate_asm(bytes(20), "x86_64", add_exit_stub=False)
        byte_lines = [line for line in asm.splitlines() if ".byte" in line]
        assert len(byte_lines) == 2

    def test_stack_marked_non_executable(self):
        assert "GNU-stack" in generate_asm(b"\x90", "aarch64", add_exit_stub=True)


class TestBuildValidation:
    """These run without a toolchain because they fail before invoking clang."""

    def test_empty_shellcode(self, tmp_path):
        with pytest.raises(Sc2ElfError, match="empty"):
            build_elf(b"", str(tmp_path / "out"))

    def test_bad_base(self, tmp_path):
        with pytest.raises(Sc2ElfError, match="4 KiB"):
            build_elf(b"\x90", str(tmp_path / "out"), base="0x400001")

    def test_unsupported_arch(self, tmp_path):
        with pytest.raises(Sc2ElfError, match="unsupported"):
            build_elf(b"\x90", str(tmp_path / "out"), arch="riscv64")


@pytest.mark.usefixtures("toolchain_ready")
class TestBuildWithToolchain:
    def test_native_build_is_verified(self, tmp_path):
        out = str(tmp_path / "native")
        result = build_elf(b"\x90", out)
        assert result.arch == host_arch()
        assert result.entry == 0x400000
        assert elf_arch(out) == host_arch()
        assert os.path.getsize(out) == result.size

    def test_cross_build_to_aarch64(self, tmp_path):
        out = str(tmp_path / "arm")
        result = build_elf(bytes.fromhex("200080d2a80b80d2010000d4"), out, arch="aarch64")
        assert result.arch == "aarch64"
        assert elf_arch(out) == "aarch64"

    def test_keep_asm_saves_source(self, tmp_path):
        out = str(tmp_path / "kept")
        result = build_elf(b"\x90", out, keep_asm=True)
        assert result.asm_path == out + ".S"
        with open(result.asm_path) as fh:
            assert "_start" in fh.read()

    def test_no_temporary_directories_left(self, tmp_path, monkeypatch):
        monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
        build_elf(b"\x90", str(tmp_path / "clean"))
        assert not [p for p in tmp_path.iterdir() if p.name.startswith("sc2elf_")]

    @pytest.mark.skipif(host_arch() != "x86_64", reason="exit stub is x86_64 specific")
    def test_exit_stub_returns_status_zero(self, tmp_path):
        out = str(tmp_path / "exit0")
        build_elf(b"\x90", out)
        assert run_binary(out) == 0
