# sc2elf

[![CI](https://github.com/your-org/sc2elf/actions/workflows/ci.yml/badge.svg)](https://github.com/your-org/sc2elf/actions/workflows/ci.yml)

**sc2elf** turns raw shellcode into a standalone Linux ELF executable for
`x86_64` or `aarch64`, verifies the result, and can package the payload into
an Android APK container.

It is built for security research, exploit development, and education. Use it
only on systems and payloads you are authorized to test.

## Features

- **Flexible input.** Hex, C-style `\xNN`, base64, and raw bytes, with auto-detection and an explicit `--format` override.
- **Analysis before build.** Length, Shannon entropy, bad-byte scan with offsets, and a hex/ASCII dump.
- **Reproducible builds.** Assembles through clang and links with lld, with explicit cross-architecture targets.
- **Post-build verification.** Checks the ELF header, confirms the entry point lands in a loadable segment, and confirms the payload bytes are present there.
- **Safe execution.** `--run` and `/run` refuse foreign-architecture binaries, close stdin, and enforce a timeout. No shell is involved.
- **Two front ends.** A scriptable command line and an interactive workbench with session state.

## Requirements

| Requirement | Notes |
| --- | --- |
| Python | 3.9 or newer |
| clang | Required for every build |
| lld (`ld.lld`) | Required for cross-architecture links; recommended everywhere |
| binutils or llvm `objdump` | Optional, for `/disasm` |
| llvm `strip` or `strip` | Optional, for `--strip` |

On Debian and Ubuntu:

```sh
sudo apt-get install clang lld binutils
```

## Installation

```sh
git clone https://github.com/your-org/sc2elf.git
cd sc2elf
python3 -m pip install -e ".[dev]"
```

Check the toolchain at any time:

```sh
sc2elf --doctor
```

## Quick start

```sh
# Build a native ELF from hex (a single NOP plus the exit stub)
sc2elf 90 -o nop

# Build from C-style escapes and run it locally
sc2elf -f c '\x31\xc0\xc3' -o ret_test --run

# Flag NULL and newline bytes in the payload before building
sc2elf 4831c0c3 --badchars 00,0a -o checked
```

Open the interactive workbench by running `sc2elf` with no arguments in a
terminal.

## Command-line usage

```
sc2elf [shellcode] [options]
```

| Option | Purpose |
| --- | --- |
| `-o, --output NAME` | Output ELF or APK name (default `sc2elf_out`) |
| `-f, --format {hex,base64,c,raw}` | Input format (default auto-detect; `raw` for `--file`) |
| `--file PATH` | Read raw bytes from a file |
| `--arch {x86_64,aarch64}` | Target architecture (default host; `aarch64` for APK) |
| `--base ADDR` | Link base address, 4 KiB aligned (default `0x400000`) |
| `--badchars LIST` | Bad bytes to flag, for example `00,0a,0d` (default `00`) |
| `--apk` | Package as an Android APK container |
| `--no-exit-stub` | Do not append an exit syscall |
| `--strip` | Strip symbols from the ELF |
| `--keep` | Save the generated assembly as `OUTPUT.S` |
| `--run` | Run the ELF after building |
| `--doctor` | Check the toolchain and exit |
| `-v, --verbose` | Log compiler commands |

Exit codes: `0` success, `1` user or build error, `130` interrupted.

## Interactive workbench

| Command | Purpose |
| --- | --- |
| `/status` | Show session settings |
| `/arch <aarch64\|x86_64>` | Set the target architecture |
| `/format <hex\|c\|base64\|raw\|auto>` | Set the input format |
| `/output <name>` | Set the output name; a `.apk` name enables APK mode |
| `/base <addr>` | Set the link base address |
| `/apk`, `/stub`, `/strip` | Toggle APK mode, the exit stub, or stripping |
| `/badchars [list\|clear]` | Show or set bad bytes |
| `/templates`, `/load <name>` | List and build built-in templates |
| `/inspect <shellcode>` | Analyze without building |
| `/disasm [file]`, `/run [file]` | Disassemble or run the last build |
| `/doctor`, `/clear`, `/help`, `/exit` | Utilities |

Anything that does not start with `/` is treated as shellcode and built
immediately with the current settings.

## Project layout

```
sc2elf/
├── .github/
│   └── workflows/
│       └── ci.yml
├── examples/
│   └── quickstart.sh
├── src/
│   └── sc2elf/
│       ├── repl/
│       │   ├── __init__.py
│       │   ├── app.py
│       │   └── commands.py
│       ├── __init__.py
│       ├── __main__.py
│       ├── _version.py
│       ├── analysis.py
│       ├── apk.py
│       ├── build.py
│       ├── cli.py
│       ├── constants.py
│       ├── elf.py
│       ├── errors.py
│       ├── parsing.py
│       ├── py.typed
│       ├── runner.py
│       ├── session.py
│       ├── templates.py
│       ├── toolchain.py
│       └── ui.py
├── tests/
│   ├── conftest.py
│   ├── test_analysis.py
│   ├── test_apk.py
│   ├── test_build.py
│   ├── test_cli.py
│   ├── test_elf.py
│   ├── test_parsing.py
│   ├── test_repl.py
│   ├── test_runner.py
│   └── test_templates.py
├── .gitignore
├── CHANGELOG.md
├── MANIFEST.in
├── Makefile
├── README.md
└── pyproject.toml
```

### Module guide

| Module | Responsibility |
| --- | --- |
| `cli.py` | Argument parsing, the scriptable build flow, exit codes |
| `repl/app.py`, `repl/commands.py` | Interactive loop and slash-command registry |
| `session.py` | Session state and the build dispatch shared by CLI and REPL |
| `build.py` | Assembly generation, clang/lld invocation, `BuildResult` |
| `elf.py` | ELF header inspection and post-build verification |
| `apk.py` | APK container packaging and its documented limits |
| `runner.py` | Disassembly and local execution with timeout and architecture checks |
| `toolchain.py` | Locating and invoking clang, lld, objdump, strip |
| `parsing.py` | Input formats, bad-byte lists, base addresses, switches |
| `analysis.py` | Entropy, bad-byte scanning, hexdumps, inspection reports |
| `templates.py` | Built-in shellcode templates |
| `ui.py` | Colors (honors `NO_COLOR`), boxes, status messages |
| `constants.py`, `errors.py` | Shared constants and the `Sc2ElfError` type |

## Development

```sh
make install     # editable install with dev extras
make test        # run the test suite
make lint        # ruff checks
make format      # ruff formatter
make build       # sdist and wheel into dist/
```

Tests that need clang and lld are skipped automatically when those tools are
missing, so the suite runs everywhere.

## Limitations

- **APK output is an installable container.** The package is signed (signature schemes v1, v2 and v3 via `apksigner`), zip-aligned, and carries a compiled binary `AndroidManifest.xml` plus the native payload under `lib/arm64-v8a/`. There is no `classes.dex` (the `d8` DEX compiler is not a hard dependency), so installing succeeds but running the payload still needs a DEX/JNI launcher — re-sign with your own key for publishing.
- **Auto-detection is heuristic.** A hex-only string is always read as hex, so base64 such as `AAAA` needs `-f base64`.
- **Linux only.** Builds target Linux ELF. APK packaging targets Android arm64.

## License

No license has been selected yet. Add a `LICENSE` file before publishing.
