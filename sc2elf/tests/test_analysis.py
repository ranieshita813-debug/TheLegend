from sc2elf.analysis import (
    badchar_warning,
    calculate_entropy,
    describe,
    find_badchars,
    hexdump_lines,
)


def test_entropy_bounds():
    assert calculate_entropy(b"") == 0.0
    assert calculate_entropy(b"A" * 100) == 0.0
    assert calculate_entropy(bytes(range(256))) == 8.0


def test_find_badchars_reports_offsets():
    assert find_badchars(b"\x00\x41\x00", [0x00]) == {0x00: [0, 2]}


def test_find_badchars_empty_when_clean():
    assert find_badchars(b"\x90\x90", [0x00]) == {}


def test_badchar_warning_message():
    assert badchar_warning(b"\x0a", [0x0A, 0x00]) == "payload contains bad byte(s): 0a"
    assert badchar_warning(b"\x90", [0x00]) is None


def test_hexdump_layout():
    lines = hexdump_lines(bytes(range(17)))
    assert len(lines) == 2
    assert lines[0].startswith("0000: 00 01 02")
    assert all(len(line) <= 75 for line in lines)


def test_describe_includes_summary_and_offsets():
    report = describe(b"\x90\x00", "hex", [0x00])
    assert report[0] == "Length    : 2 bytes"
    assert any("00 at offsets: 0x1" in line for line in report)
