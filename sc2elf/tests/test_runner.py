import pytest

from sc2elf.errors import Sc2ElfError
from sc2elf.runner import check_runnable


def test_missing_file(tmp_path):
    with pytest.raises(Sc2ElfError, match="file not found"):
        check_runnable(str(tmp_path / "nope"))


def test_non_elf_file(tmp_path):
    path = tmp_path / "text"
    path.write_text("hello")
    with pytest.raises(Sc2ElfError, match="not an ELF"):
        check_runnable(str(path))
