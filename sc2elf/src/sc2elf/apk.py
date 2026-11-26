"""Android APK container packaging.

The output is a packaging container, not an installable app:

* classes.dex is a placeholder with a valid magic and a zeroed header. It is
  not executable bytecode, so Android will refuse to install the package.
* There is no launcher. Running the native payload needs a JNI or exec shim.
* The package is unsigned. A real install needs a signature from apksigner.

Use this module to test packaging and layout. Turning the output into a
working app requires a d8-compiled DEX, a native launcher, and signing.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from typing import Tuple

from sc2elf.build import build_elf
from sc2elf.constants import DEFAULT_BASE
from sc2elf.errors import Sc2ElfError

PACKAGE_NAME = "com.sc2elf.app"
NATIVE_LIB_ENTRY = "lib/arm64-v8a/libpayload.so"
ASSET_ENTRY = "assets/payload"
DEX_ENTRY = "classes.dex"
DEX_PLACEHOLDER = b"dex\n035\x00" + bytes(104)  # magic plus zeroed header; not executable

PLACEHOLDER_WARNING = (
    "classes.dex is a placeholder; the APK is a packaging test and will not install as-is"
)

ANDROID_MANIFEST = f"""<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="{PACKAGE_NAME}"
    android:versionCode="1"
    android:versionName="1.0">
    <uses-sdk android:minSdkVersion="21" android:targetSdkVersion="33" />
    <application android:label="sc2elf Payload" android:allowBackup="true">
        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
"""


@dataclass(frozen=True)
class ApkResult:
    path: str
    size: int
    warnings: Tuple[str, ...] = ()


def apk_name(output: str) -> str:
    """Return output with a .apk extension."""
    return output if output.endswith(".apk") else output + ".apk"


def build_apk(
    shellcode: bytes,
    output: str,
    *,
    arch: str = "aarch64",
    add_exit_stub: bool = True,
) -> ApkResult:
    """Package shellcode as an aarch64 payload inside an APK container."""
    if arch != "aarch64":
        raise Sc2ElfError("APK packaging targets aarch64 only; use --arch aarch64")

    path = apk_name(output)
    workdir = tempfile.mkdtemp(prefix="sc2elf_apk_")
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

        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("AndroidManifest.xml", ANDROID_MANIFEST)
            zf.writestr(DEX_ENTRY, DEX_PLACEHOLDER)
            # Native libraries are stored uncompressed so they can be mapped directly.
            zf.writestr(NATIVE_LIB_ENTRY, payload_bytes, compress_type=zipfile.ZIP_STORED)
            zf.writestr(ASSET_ENTRY, payload_bytes)
    except BaseException:
        if os.path.exists(path):
            os.remove(path)
        raise
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    return ApkResult(
        path=path,
        size=os.path.getsize(path),
        warnings=payload.warnings + (PLACEHOLDER_WARNING,),
    )
