import zipfile

import pytest

from sc2elf.apk import ASSET_ENTRY, NATIVE_LIB_ENTRY, apk_name, build_apk
from sc2elf.errors import Sc2ElfError


@pytest.mark.parametrize(
    "name, expected",
    [("app", "app.apk"), ("app.apk", "app.apk")],
)
def test_apk_name(name, expected):
    assert apk_name(name) == expected


def test_rejects_non_aarch64_target(tmp_path):
    with pytest.raises(Sc2ElfError, match="aarch64 only"):
        build_apk(b"\x90", str(tmp_path / "x"), arch="x86_64")


@pytest.mark.usefixtures("toolchain_ready")
def test_package_layout(tmp_path):
    out = str(tmp_path / "pkg")
    result = build_apk(bytes.fromhex("200080d2a80b80d2010000d4"), out)
    assert result.path == out + ".apk"

    with zipfile.ZipFile(result.path) as zf:
        names = set(zf.namelist())
        assert {"AndroidManifest.xml", "classes.dex", NATIVE_LIB_ENTRY, ASSET_ENTRY} <= names
        native = zf.getinfo(NATIVE_LIB_ENTRY)
        assert native.compress_type == zipfile.ZIP_STORED
        assert zf.read(NATIVE_LIB_ENTRY) == zf.read(ASSET_ENTRY)
        assert zf.read(NATIVE_LIB_ENTRY)[:4] == b"\x7fELF"

    assert any("placeholder" in w for w in result.warnings)
