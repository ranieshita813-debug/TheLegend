"""Slash commands for the interactive workbench.

Each handler receives the session and the text after the command name.
Register a command with the @command decorator.
"""

from __future__ import annotations

import sys
from typing import Callable, Dict

from sc2elf import toolchain, ui
from sc2elf.analysis import describe
from sc2elf.constants import normalize_arch
from sc2elf.errors import Sc2ElfError
from sc2elf.parsing import (
    FORMATS,
    auto_detect_format,
    parse_badchars,
    parse_shellcode,
    parse_switch,
    validate_base,
)
from sc2elf.runner import check_runnable, disassemble, run_binary
from sc2elf.session import Session, build_payload
from sc2elf.templates import TEMPLATES, get_template

DISASM_LINE_LIMIT = 60

Handler = Callable[[Session, str], None]
COMMANDS: Dict[str, Handler] = {}


class ExitRepl(Exception):
    """Raised by /exit to leave the workbench loop."""


def command(*names: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        for name in names:
            COMMANDS[name] = fn
        return fn

    return register


def dispatch(session: Session, name: str, arg: str) -> None:
    handler = COMMANDS.get(name)
    if handler is None:
        raise Sc2ElfError(f"unknown command '{name}' (try /help)")
    handler(session, arg)


def build_text(session: Session, text: str) -> None:
    """Treat a line of input as shellcode and build it."""
    fmt = session.fmt or auto_detect_format(text)
    data = parse_shellcode(text, fmt)
    ui.info(f"Shellcode {len(data)} bytes ({fmt})")
    build_payload(session, data)


def _on_off(value: bool) -> str:
    return "ON" if value else "OFF"


def _toggle(session: Session, attr: str, arg: str, label: str) -> None:
    value = parse_switch(arg)
    if value is None:
        ui.info(f"{label} is {_on_off(getattr(session, attr))}")
        return
    setattr(session, attr, value)
    ui.success(f"{label} {'enabled' if value else 'disabled'}")


@command("/help", "/?")
def cmd_help(session: Session, arg: str) -> None:
    ui.action("Commands", "accent")
    ui.table(
        [
            ("/help", "show this list"),
            ("/status", "show session settings"),
            ("/arch <aarch64|x86_64>", "set target architecture"),
            ("/format <fmt|auto>", "input format: hex, c, base64, raw, auto"),
            ("/output <name>", "output name; a .apk name enables APK mode"),
            ("/base <addr>", "link base address, e.g. 0x400000"),
            ("/apk <on|off>", "toggle APK packaging"),
            ("/stub <on|off>", "toggle the exit syscall stub"),
            ("/strip <on|off>", "toggle symbol stripping"),
            ("/badchars [list|clear]", "show or set bad bytes, e.g. 00,0a,0d"),
            ("/templates", "list built-in templates"),
            ("/load <template>", "build a built-in template"),
            ("/inspect <shellcode>", "analyze without building"),
            ("/disasm [file]", "disassemble the last build or a file"),
            ("/run [file]", "run a local ELF (host arch, 10 s limit)"),
            ("/doctor", "check the toolchain"),
            ("/clear", "clear the screen"),
            ("/exit", "quit"),
            ("", ""),
            ("", "Any other input is treated as shellcode and built right away."),
        ]
    )


@command("/status")
def cmd_status(session: Session, arg: str) -> None:
    ui.action("Session", "accent")
    ui.key_values(
        [
            ("Architecture", session.arch),
            ("Output", session.output),
            ("Base address", session.base),
            ("APK mode", _on_off(session.apk)),
            ("Exit stub", _on_off(session.exit_stub)),
            ("Strip", _on_off(session.strip)),
            ("Input format", session.fmt or "auto-detect"),
            ("Bad bytes", " ".join(f"{b:02x}" for b in session.badchars) or "none"),
            ("Last output", session.last_output or "none"),
        ]
    )


@command("/arch")
def cmd_arch(session: Session, arg: str) -> None:
    if not arg:
        ui.info(f"Architecture: {session.arch}")
        return
    arch = normalize_arch(arg)
    if arch is None:
        raise Sc2ElfError("arch must be aarch64 or x86_64")
    session.arch = arch
    ui.success(f"Architecture set to {arch}")


@command("/format")
def cmd_format(session: Session, arg: str) -> None:
    if not arg:
        ui.info(f"Input format: {session.fmt or 'auto-detect'}")
        return
    choice = arg.lower()
    if choice != "auto" and choice not in FORMATS:
        raise Sc2ElfError("format must be hex, c, base64, raw, or auto")
    session.fmt = None if choice == "auto" else choice
    ui.success(f"Input format set to {choice}")


@command("/output")
def cmd_output(session: Session, arg: str) -> None:
    if not arg:
        ui.info(f"Output: {session.output}")
        return
    session.output = arg
    if arg.endswith(".apk"):
        session.apk = True
    ui.success(f"Output set to {arg}")


@command("/base")
def cmd_base(session: Session, arg: str) -> None:
    if not arg:
        ui.info(f"Base address: {session.base}")
        return
    validate_base(arg)
    session.base = arg
    ui.success(f"Base address set to {arg}")


@command("/apk")
def cmd_apk(session: Session, arg: str) -> None:
    _toggle(session, "apk", arg, "APK mode")


@command("/stub")
def cmd_stub(session: Session, arg: str) -> None:
    _toggle(session, "exit_stub", arg, "Exit stub")


@command("/strip")
def cmd_strip(session: Session, arg: str) -> None:
    _toggle(session, "strip", arg, "Symbol stripping")


@command("/badchars")
def cmd_badchars(session: Session, arg: str) -> None:
    if not arg:
        shown = " ".join(f"{b:02x}" for b in session.badchars) or "none"
        ui.info(f"bad bytes: {shown}")
        return
    if arg.lower() in ("none", "clear", "off"):
        session.badchars = []
    else:
        session.badchars = parse_badchars(arg)
    ui.success(f"bad bytes set ({len(session.badchars)} value(s))")


@command("/templates")
def cmd_templates(session: Session, arg: str) -> None:
    ui.action("Templates", "accent")
    ui.table([(t.name, f"{t.description} ({t.arch})") for t in TEMPLATES.values()])


@command("/load")
def cmd_load(session: Session, arg: str) -> None:
    template = get_template(arg)
    session.arch = template.arch
    ui.info(f"Loading {template.name}: {len(template.shellcode)} bytes, {template.arch}")
    build_payload(session, template.shellcode)


@command("/inspect")
def cmd_inspect(session: Session, arg: str) -> None:
    if not arg:
        raise Sc2ElfError("usage: /inspect <shellcode>")
    fmt = session.fmt or auto_detect_format(arg)
    data = parse_shellcode(arg, fmt)
    ui.action(f"Inspect {len(data)} bytes ({fmt})", "accent")
    ui.result(describe(data, fmt, session.badchars))


@command("/disasm")
def cmd_disasm(session: Session, arg: str) -> None:
    target = arg or session.last_output
    if not target:
        raise Sc2ElfError("nothing to disassemble; build something or pass a file")
    if target.endswith(".apk"):
        raise Sc2ElfError("APK containers cannot be disassembled directly")
    lines = disassemble(target).splitlines()
    shown = lines[:DISASM_LINE_LIMIT]
    if len(lines) > DISASM_LINE_LIMIT:
        shown.append(f"... {len(lines) - DISASM_LINE_LIMIT} more lines")
    ui.action(f"Disassemble {target}", "accent")
    ui.result(shown)


@command("/run")
def cmd_run(session: Session, arg: str) -> None:
    target = arg or session.last_output
    if not target:
        raise Sc2ElfError("nothing to run; build an ELF first")
    if target.endswith(".apk"):
        raise Sc2ElfError("APK packages cannot be run on this host")
    check_runnable(target)
    ui.action(f"Run {target}", "accent")
    ui.result([f"exited with status {run_binary(target)}"])


@command("/doctor")
def cmd_doctor(session: Session, arg: str) -> None:
    ui.action("Toolchain", "accent")
    ui.checklist(toolchain.doctor_checks())


@command("/clear")
def cmd_clear(session: Session, arg: str) -> None:
    if sys.stdout.isatty():
        print("\033[2J\033[H", end="")
    ui.welcome(session.arch)


@command("/exit", "/quit", "/q")
def cmd_exit(session: Session, arg: str) -> None:
    raise ExitRepl
