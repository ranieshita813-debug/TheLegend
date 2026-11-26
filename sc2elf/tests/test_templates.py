import pytest

from sc2elf.analysis import find_badchars
from sc2elf.errors import Sc2ElfError
from sc2elf.templates import TEMPLATES, get_template


def test_templates_have_valid_architectures():
    for template in TEMPLATES.values():
        assert template.arch in ("x86_64", "aarch64")
        assert template.shellcode


def test_x86_template_contains_nulls_as_documented():
    template = get_template("x86_64_execve")
    assert find_badchars(template.shellcode, [0x00])


def test_unknown_template_raises():
    with pytest.raises(Sc2ElfError, match="unknown template"):
        get_template("does_not_exist")
