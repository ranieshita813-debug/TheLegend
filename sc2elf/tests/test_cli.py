import pytest

from sc2elf.cli import main


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "2.1.0" in capsys.readouterr().out


def test_doctor_reports_host(capsys):
    assert main(["--doctor"]) == 0
    assert "host arch" in capsys.readouterr().out


def test_invalid_hex_exits_with_one(capsys):
    assert main(["909"]) == 1
    assert "odd number" in capsys.readouterr().err


def test_invalid_badchars_exits_with_one(capsys):
    assert main(["--badchars", "zz", "90"]) == 1
    assert "invalid bad byte" in capsys.readouterr().err


@pytest.mark.usefixtures("toolchain_ready")
def test_build_writes_output(tmp_path, capsys):
    out = tmp_path / "built"
    assert main(["90", "-o", str(out)]) == 0
    assert out.exists()
    assert "payload verified" in capsys.readouterr().out
