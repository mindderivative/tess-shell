"""The Lock_Keys_OSD: the Caps Lock and Num Lock on-screen display (SH-12): the work is in
``tess_shell.modules.lock_keys``."""

from __future__ import annotations

from tess_shell import Module
from tess_shell.modules.lock_keys import LockKeysMixin


class Lock_Keys_OSD(LockKeysMixin, Module):
    pass
