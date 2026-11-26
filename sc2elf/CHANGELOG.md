# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [2.1.0]

### Changed
- Redesigned the terminal UI to follow the Claude Code CLI style: a rounded welcome panel, `⏺` action lines with `⎿` result lines, a prompt framed by rules, and a status hint.
- Toolchain checks and session status render as checklists and key-value lists instead of boxes.
- Output falls back to ASCII glyphs on non-UTF-8 terminals. Colors follow `NO_COLOR` and are off when output is not a terminal.

### Added
- Transient `✻ Assembling and verifying...` progress line on terminals.
- `sc2elf.ui` tests for glyph fallback, panel geometry, and result layout.

## [2.0.0]

### Added
- Installable `src`-layout package with a `sc2elf` console script and `python -m sc2elf`.
- Post-build verification: ELF machine type, entry point, and payload bytes at the entry.
- Bad-byte scanning with per-offset reporting, configurable via `--badchars` and `/badchars`.
- `--doctor` and `/doctor` toolchain checks.
- `--keep` saves the generated assembly as `OUTPUT.S`.
- `--file` and `--arch`, plus `NO_COLOR` support and a `-v` debug log.
- Test suite, Makefile, CI workflow, and documentation.

### Fixed
- `/run` no longer passes the filename through a shell.
- The aarch64 template now performs exit(1), replacing a mislabeled `execve` template.
- Cross-architecture links use lld, so they work on hosts whose GNU ld lacks the target.
- Odd-length hex input is rejected instead of being silently padded.
- `/disasm` no longer passes unsupported options to objdump.
- Temporary build directories are always removed.
- Terminal boxes stay aligned when output contains tabs or long lines.

### Changed
- The package is split into focused modules. Import paths changed as a result.
- The aarch64 template was renamed from `aarch64_execve` to `aarch64_exit1`.
- The APK container is documented as a packaging test, not an installable app.
