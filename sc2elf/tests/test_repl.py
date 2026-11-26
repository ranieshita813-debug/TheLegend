from sc2elf.repl import run_repl


def scripted_input(monkeypatch, lines):
    """Replace input() with a fixed sequence of lines, then end the input."""
    remaining = iter(lines)

    def fake_input(prompt=""):
        try:
            return next(remaining)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake_input)


def test_session_commands_update_state(monkeypatch, capsys):
    scripted_input(monkeypatch, ["/arch riscv", "/nope", "/badchars 00,0a", "/badchars", "/exit"])
    run_repl()
    out = capsys.readouterr().out
    assert "arch must be aarch64 or x86_64" in out
    assert "unknown command '/nope'" in out
    assert "bad bytes set (2 value(s))" in out
    assert "bad bytes: 00 0a" in out


def test_exit_stops_loop(monkeypatch, capsys):
    scripted_input(monkeypatch, ["/exit", "/status"])
    run_repl()
    out = capsys.readouterr().out
    assert "Goodbye" in out
    assert "Session" not in out


def test_inspect_does_not_build(monkeypatch, capsys):
    scripted_input(monkeypatch, ["/inspect 9090c3", "/exit"])
    run_repl()
    out = capsys.readouterr().out
    assert "Inspect 3 bytes" in out
    assert "Length    : 3 bytes" in out
