#!/usr/bin/env sh
# Walk through common sc2elf workflows. Run from any directory with sc2elf installed.
set -eu

echo "== toolchain =="
sc2elf --doctor

echo "== native build from hex =="
sc2elf 90 -o examples_nop

echo "== C-style escapes, then run locally (status is informational) =="
sc2elf -f c '\x31\xc0\xc3' -o examples_ret --run || true

echo "== APK container (aarch64) =="
sc2elf 200080d2a80b80d2010000d4 --apk -o examples_app

rm -f examples_nop examples_ret examples_app.apk
