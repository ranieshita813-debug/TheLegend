"""Android APK packaging that produces an installable package.

The output is a signed, zip-aligned APK container that Android's package
manager can install:

* ``AndroidManifest.xml`` is compiled to binary XML (via ``aapt2`` when
  available, otherwise plain text).
* The native payload (aarch64 ELF) is stored uncompressed under
  ``lib/arm64-v8a/libpayload.so`` so it can be mapped directly, and mirrored
  under ``assets/payload``.
* There is no ``classes.dex``: the Android SDK build tool ``d8`` is not a
  hard dependency of sc2elf, and a placeholder DEX would make Android refuse
  the package. Executing the payload from the APK still needs a DEX/JNI
  launcher; packaging it is the installable container.
* The package is signed with ``apksigner`` (signature schemes v1, v2 and v3).
  When no signing identity is supplied a self-signed test key is generated,
  which is fine for installation but not for publishing.

Turn this into a publishing build by re-signing with your own key, for example::

    apksigner sign --ks my-keystore.p12 --ks-pass pass:... --min-sdk-version 21 app.apk
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from typing import Optional, Tuple

from sc2elf.build import build_elf
from sc2elf.constants import DEFAULT_BASE
from sc2elf.errors import Sc2ElfError
from sc2elf.toolchain import which

PACKAGE_NAME = "com.sc2elf.app"
NATIVE_LIB_ENTRY = "lib/arm64-v8a/libpayload.so"
ASSET_ENTRY = "assets/payload"

DEFAULT_MIN_SDK = 21
DEFAULT_TARGET_SDK = 33
KEY_DAYS = 10000

# Plain-text manifest template. aapt2 compiles it to binary XML; when aapt2 is
# unavailable the plain text is embedded and apksigner is told the min SDK via
# --min-sdk-version so it can still sign and verify the package.
ANDROID_MANIFEST = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest package="{PACKAGE_NAME}" versionCode="1" versionName="1.0">
    <application label="sc2elf Payload"></application>
</manifest>
"""


@dataclass(frozen=True)
class ApkResult:
    path: str
    size: int
    signed: bool
    warnings: Tuple[str, ...] = ()


def apk_name(output: str) -> str:
    """Return output with a .apk extension."""
    return output if output.endswith(".apk") else output + ".apk"


def _run(cmd: list[str], what: str) -> subprocess.CompletedProcess:
    """Run an external command, raising Sc2ElfError with stderr on failure."""
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise Sc2ElfError(f"{what} failed:\n{proc.stderr.strip()}")
    return proc


def _compile_manifest(workdir: str) -> bytes:
    """Return binary AndroidManifest.xml bytes, compiled by aapt2 when present."""
    manifest_path = os.path.join(workdir, "AndroidManifest.xml")
    with open(manifest_path, "w") as fh:
        fh.write(ANDROID_MANIFEST)
    aapt2 = which("aapt2")
    if aapt2 is None:
        with open(manifest_path, "rb") as fh:
            return fh.read()
    out_apk = os.path.join(workdir, "manifest.apk")
    _run(
        [
            aapt2,
            "link",
            "-o",
            out_apk,
            "--manifest",
            manifest_path,
            "--rename-manifest-package",
            PACKAGE_NAME,
        ],
        "aapt2 link",
    )
    with zipfile.ZipFile(out_apk) as zf:
        return zf.read("AndroidManifest.xml")


def _make_keystore(workdir: str) -> str:
    """Generate a self-signed test key and return a PKCS#12 keystore path."""
    key_pem = os.path.join(workdir, "test-key.pem")
    cert_pem = os.path.join(workdir, "test-cert.pem")
    keystore = os.path.join(workdir, "test-keystore.p12")
    _run(
        [
            "openssl",
            "req",
            "-new",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            key_pem,
            "-out",
            cert_pem,
            "-subj",
            "/CN=sc2elf Test/O=sc2elf",
            "-days",
            str(KEY_DAYS),
        ],
        "openssl req",
    )
    _run(
        [
            "openssl",
            "pkcs12",
            "-export",
            "-out",
            keystore,
            "-inkey",
            key_pem,
            "-in",
            cert_pem,
            "-name",
            "sc2elf",
            "-passout",
            "pass:android",
            "-passin",
            "pass:",
        ],
        "openssl pkcs12",
    )
    return keystore


def _zipalign(apk: str, workdir: str) -> Optional[str]:
    """Return a 4-byte zip-aligned copy of ``apk``, or None if zipalign is missing."""
    zipalign = which("zipalign")
    if zipalign is None:
        return None
    aligned = os.path.join(workdir, "aligned.apk")
    _run([zipalign, "-f", "4", apk, aligned], "zipalign")
    return aligned


def build_apk(
    shellcode: bytes,
    output: str,
    *,
    arch: str = "aarch64",
    add_exit_stub: bool = True,
    min_sdk: int = DEFAULT_MIN_SDK,
) -> ApkResult:
    """Package shellcode as an installable aarch64 APK container."""
    if arch != "aarch64":
        raise Sc2ElfError("APK packaging targets aarch64 only; use --arch aarch64")

    path = apk_name(output)
    workdir = tempfile.mkdtemp(prefix="sc2elf_apk_")
    warnings: list[str] = []
    signed = False
    try:
        payload = build_elf(
            shellcode,
            os.path.join(workdir, "payload"),
            arch="aarch64",
            base=DEFAULT_BASE,
            add_exit_stub=add_exit_stub,
        )
        with open(payload.path, "rb") as fh:
            payload_bytes = fh.read()
        warnings.extend(payload.warnings)

        manifest = _compile_manifest(workdir)

        unsigned = os.path.join(workdir, "unsigned.apk")
        with zipfile.ZipFile(unsigned, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("AndroidManifest.xml", manifest)
            # Native libraries are stored uncompressed so they can be mapped directly.
            zf.writestr(NATIVE_LIB_ENTRY, payload_bytes, compress_type=zipfile.ZIP_STORED)
            zf.writestr(ASSET_ENTRY, payload_bytes)

        source_to_sign = _zipalign(unsigned, workdir) or unsigned

        apksigner = which("apksigner")
        if apksigner is None:
            shutil.copyfile(source_to_sign, path)
            warnings.append(
                "apksigner not found; the APK is unsigned and Android will refuse to install it"
            )
        else:
            keystore = _make_keystore(workdir)
            _run(
                [
                    apksigner,
                    "sign",
                    "--ks",
                    keystore,
                    "--ks-pass",
                    "pass:android",
                    "--ks-key-alias",
                    "sc2elf",
                    "--min-sdk-version",
                    str(min_sdk),
                    "--out",
                    path,
                    source_to_sign,
                ],
                "apksigner sign",
            )
            signed = True

            verify = subprocess.run(
                [
                    apksigner,
                    "verify",
                    "--min-sdk-version",
                    str(min_sdk),
                    "--verbose",
                    path,
                ],
                capture_output=True,
                text=True,
            )
            if verify.returncode != 0:
                warnings.append(
                    "apksigner verify failed: "
                    + " ".join((verify.stdout + verify.stderr).split())[:200]
                )
    except BaseException:
        if os.path.exists(path):
            os.remove(path)
        raise
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    return ApkResult(
        path=path,
        size=os.path.getsize(path),
        signed=signed,
        warnings=tuple(warnings),
    )
