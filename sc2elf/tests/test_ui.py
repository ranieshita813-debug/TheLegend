import io

from sc2elf import ui


class FakeStream:
    """A non-terminal text stream with a configurable encoding, for glyph selection tests."""

    def __init__(self, encoding="utf-8"):
        self.encoding = encoding
        self._buffer = io.StringIO()

    def write(self, text):
        return self._buffer.write(text)

    def flush(self):
        pass

    def isatty(self):
        return False

    def getvalue(self):
        return self._buffer.getvalue()


def test_unicode_glyphs_when_utf8():
    stream = FakeStream("utf-8")
    ui.action("Build nop", "ok", stream=stream)
    assert stream.getvalue().startswith("⏺ Build nop")


def test_ascii_fallback_when_not_utf8():
    stream = FakeStream("ascii")
    ui.action("Build nop", "ok", stream=stream)
    assert stream.getvalue().startswith("* Build nop")


def test_result_hangs_from_first_line():
    stream = FakeStream("utf-8")
    ui.result(["first", "second"], stream=stream)
    lines = stream.getvalue().splitlines()
    assert lines[0].startswith("  ⎿  first")
    assert lines[1].startswith("     second")


def test_welcome_panel_is_rectangular():
    stream = FakeStream("utf-8")
    ui.welcome("x86_64", stream=stream)
    lines = stream.getvalue().splitlines()
    assert {len(line) for line in lines} == {ui.PANEL_WIDTH}
    assert lines[0].startswith("╭")
    assert lines[-1].startswith("╰")


def test_no_ansi_codes_when_not_a_terminal(capsys):
    ui.success("Built")
    assert "\033[" not in capsys.readouterr().out


def test_checklist_marks_missing_required_tool():
    stream = FakeStream("utf-8")
    ui.checklist([("clang", None, True), ("strip", None, False)], stream=stream)
    out = stream.getvalue()
    assert "not found" in out
    assert "not found (optional)" in out
