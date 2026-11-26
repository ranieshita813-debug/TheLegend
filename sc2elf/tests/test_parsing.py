import pytest

from sc2elf.errors import Sc2ElfError
from sc2elf.parsing import (
    auto_detect_format,
    parse_badchars,
    parse_shellcode,
    parse_switch,
    validate_base,
)


class TestParseShellcode:
    def test_hex_accepts_separators_and_prefixes(self):
        assert parse_shellcode("0x90, 0x90 ;90", "hex") == b"\x90\x90\x90"

    def test_hex_rejects_odd_length(self):
        with pytest.raises(Sc2ElfError, match="odd number"):
            parse_shellcode("909", "hex")

    def test_hex_rejects_invalid_character(self):
        with pytest.raises(Sc2ElfError, match="invalid hex character"):
            parse_shellcode("90zz", "hex")

    def test_hex_rejects_empty_input(self):
        with pytest.raises(Sc2ElfError, match="empty hex"):
            parse_shellcode("   ", "hex")

    def test_c_escapes(self):
        assert parse_shellcode(r"\x31\xc0\xDB", "c") == b"\x31\xc0\xdb"

    def test_c_requires_escapes(self):
        with pytest.raises(Sc2ElfError, match="no"):
            parse_shellcode("9090", "c")

    def test_base64_round_trip(self):
        assert parse_shellcode("aGk=", "base64") == b"hi"

    def test_base64_rejects_invalid_input(self):
        with pytest.raises(Sc2ElfError, match="invalid base64"):
            parse_shellcode("a", "base64")

    def test_raw_is_byte_exact(self):
        assert parse_shellcode("\x00\xff", "raw") == b"\x00\xff"

    def test_raw_rejects_wide_characters(self):
        with pytest.raises(Sc2ElfError):
            parse_shellcode("\u20ac", "raw")

    def test_unknown_format(self):
        with pytest.raises(Sc2ElfError, match="unknown format"):
            parse_shellcode("90", "octal")


class TestAutoDetect:
    @pytest.mark.parametrize(
        "text, expected",
        [
            ("90909090", "hex"),
            ("0x90 0x90", "hex"),
            (r"\x31\xc0", "c"),
            ("aGVsbG8=", "base64"),
            ("909", "hex"),
            # Documented ambiguity: base64 that uses only hex characters reads as hex.
            ("AAAA", "hex"),
        ],
    )
    def test_detection(self, text, expected):
        assert auto_detect_format(text) == expected


class TestBadchars:
    def test_mixed_notations(self):
        assert parse_badchars("00,0a,\\x0d 0x0a") == [0, 10, 13]

    def test_empty_list(self):
        assert parse_badchars("") == []

    def test_rejects_invalid_token(self):
        with pytest.raises(Sc2ElfError, match="invalid bad byte"):
            parse_badchars("zz")


class TestValidateBase:
    def test_accepts_aligned_address(self):
        assert validate_base("0x400000") == 0x400000

    def test_rejects_unaligned(self):
        with pytest.raises(Sc2ElfError, match="4 KiB"):
            validate_base("0x400001")

    def test_rejects_out_of_range(self):
        with pytest.raises(Sc2ElfError):
            validate_base(hex(1 << 50))

    def test_rejects_garbage(self):
        with pytest.raises(Sc2ElfError, match="invalid base"):
            validate_base("nonsense")


class TestParseSwitch:
    @pytest.mark.parametrize("word", ["on", "ON", "yes", "1"])
    def test_on_words(self, word):
        assert parse_switch(word) is True

    @pytest.mark.parametrize("word", ["off", "no", "0"])
    def test_off_words(self, word):
        assert parse_switch(word) is False

    def test_empty_returns_none(self):
        assert parse_switch("  ") is None

    def test_invalid_word(self):
        with pytest.raises(Sc2ElfError):
            parse_switch("maybe")
