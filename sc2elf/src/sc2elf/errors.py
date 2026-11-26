"""Exception types shared across sc2elf."""


class Sc2ElfError(Exception):
    """A user-facing failure.

    The message is printed as a single line. It is never shown as a traceback.
    """
