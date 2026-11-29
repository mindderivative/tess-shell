"""A window that logs the keys it hears: the second client of ``test_kwin_mode_keyboard``, the
stand-in for an application that has the keyboard when shortcut mode starts."""

import sys
import time

import tess_re

log = open(sys.argv[1], "a", buffering=1)
app = tess_re.App()
window = tess_re.Window(400, 300, "Key Client")
window.root.set(fill=(70, 90, 60, 255), focusable=True)
window.root.on("key_down", lambda e: log.write(f"{time.time():.3f} key {e.key}\n"))
app.add_window(window)
log.write("client up\n")
app.run()
