import os
import shutil
import subprocess
import zipfile

import pytest

from sc2elf.apk import ASSET_ENTRY, NATIVE_LIB_ENTRY, apk_name, build_apk
from sc2elf.errors import Sc2ElfError

_HAS_CLANGLLD = shutil.which("clang") is not None and shutil.which("ld.lld") is not None
_HAS_APKSIGNER = shutil.which("apksigner") is not None
_HAS_OPENSSL = shutil.which("openssl") is not None
_HAS_ZIPALIGN = shutil.which("zipalign") is not None

SHELLCODE = bytes.fromhex("200080d2a80b80d2010000d4")


@pytest.mark.parametrize(
    "name, expected",
    [("app", "app.apk"), ("app.apk", "app.apk")],
)
def test_apk_name(name, expected):
    assert apk_name(name) == expected


def test_rejects_non_aarch64_target(tmp_path):
    with pytest.raises(Sc2ElfError, match="aarch64 only"):
        build_apk(SHELLCODE, str(tmp_path / "x"), arch="x86_64")


@pytest.mark.skipif(not _HAS_CLANGLLD, reason="clang and ld.lld are required")
def test_apk_package_layout(tmp_path):
    out = str(tmp_path / "pkg")
    result = build_apk(SHELLCODE, out)
    assert result.path == out + ".apk"
    assert os.path.exists(result.path)

    with zipfile.ZipFile(result.path) as zf:
        names = set(zf.namelist())
        assert "AndroidManifest.xml" in names
        assert NATIVE_LIB_ENTRY in names
        assert ASSET_ENTRY in names
        # No placeholder DEX: Android refuses to install an invalid classes.dex.
        assert "classes.dex" not in names
        native = zf.getinfo(NATIVE_LIB_ENTRY)
        assert native.compress_type == zipfile.ZIP_STORED
        assert zf.read(NATIVE_LIB_ENTRY) == zf.read(ASSET_ENTRY)
        assert zf.read(NATIVE_LIB_ENTRY)[:4] == b"\x7fELF"


@pytest.mark.skipif(
    not (_HAS_APKSIGNER and _HAS_OPENSSL), reason="apksigner and openssl are required"
)
def test_apk_is_signed_and_verifies(tmp_path):
    out = str(tmp_path / "pkg")
    result = build_apk(SHELLCODE, out)
    assert result.signed is True
    proc = subprocess.run(
        ["apksigner", "verify", "--min-sdk-version", "21", "--verbose", result.path],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr


@pytest.mark.skipif(not _HAS_ZIPALIGN, reason="zipalign is required")
def test_apk_is_zipaligned(tmp_path):
    out = str(tmp_path / "pkg")
    result = build_apk(SHELLCODE, out)
    proc = subprocess.run(["zipalign", "-c", "4", result.path], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
