"""The kit's Key Client: a small window that shows the keys it hears and nothing else.

Use it to see WHERE your keys go: click it so it has the keyboard, then press a key. If a key shows
up here, this window had the keyboard; if it does not, another window (or the shell) did. It never
acts on a key (no quit, no save): it only prints it, in the window and in work/keys.log. Close it
with the window's own close button or Ctrl+C in its terminal. Run it with the kit's venv:
``./venv/bin/python bin/keyclient.py``."""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import tess_re

work = Path(os.environ.get("TESS_KIT_WORK", Path(__file__).resolve().parent.parent / "work"))
work.mkdir(parents=True, exist_ok=True)
log = open(work / "keys.log", "a", buffering=1)
heard: list[str] = []

app = tess_re.App()
window = tess_re.Window(520, 220, "Tesserae kit: Key Client (shows the keys it hears)")
window.root.set(fill=(30, 36, 44, 255), padding_left=16, padding_top=16, focusable=True)
label = window.create(
    "text",
    text="Click here, then press keys.\nNothing you press here does anything.",
    fill=(230, 235, 240, 255),
)
window.root.add_child(label)


def key(event: tess_re.Event) -> None:
    mods = "".join(
        name + "+"
        for name, on in (
            ("Ctrl", event.ctrl),
            ("Alt", event.alt),
            ("Shift", event.shift),
            ("Meta", event.meta),
        )
        if on
    )
    heard.append(f"{mods}{event.key}")
    del heard[:-6]
    log.write(f"{time.strftime('%H:%M:%S')} {mods}{event.key}\n")
    label.set(text="Heard (newest last):\n" + "\n".join(heard))


window.root.on("key_down", key)
app.add_window(window)
print("Key Client open: click it and press keys; it only shows them.", file=sys.stderr, flush=True)
app.run()
