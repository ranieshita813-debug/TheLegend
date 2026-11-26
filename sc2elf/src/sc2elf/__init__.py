"""sc2elf: turn shellcode into verified Linux ELF executables and APK containers."""

from sc2elf._version import __version__
from sc2elf.build import BuildResult, build_elf
from sc2elf.errors import Sc2ElfError
from sc2elf.parsing import auto_detect_format, parse_shellcode

__all__ = [
    "BuildResult",
    "Sc2ElfError",
    "__version__",
    "auto_detect_format",
    "build_elf",
    "parse_shellcode",
]
