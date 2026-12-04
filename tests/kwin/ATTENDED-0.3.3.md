# Attended checks on a real KWin for 0.3.3

What the automated tests cannot see and a person at the machine can. Each is a few minutes. The
owner's own words for a pass or a fail matter more than a log line.

Use a throwaway config (see `tests/kwin/verify030/README.md` for the kit and its `ctl.fish`) or the
real shell.

1. **Brightness keys** (`Brightness_OSD`, `docs/guide/examples/05-modules/brightness-osd`). Put the
   example in a config, start the shell, press the brightness keys. Expect: a small card at the
   bottom with a sun icon, a bar and the percent appears on each change, shows the new level and goes
   away about 1.5 seconds after the last key; nothing at start; no focus is taken (type in another
   window meanwhile); the card is click-through.
2. **Launcher scrolling** (`Applications { max_results: 30 }` in the Launcher). Open the Launcher and
   type a letter that matches many applications. Expect: the list is as tall as the Panel leaves,
   the mouse wheel scrolls it; the Up and Down keys move the selection and the selected row scrolls
   into view (the keyboard part was not verified by a test); the Launcher still opens in a frame.
3. **Cut name tooltip** (Applications rows, `Tooltip_When_Cut`). Open the Launcher, find an
   application with a long name or comment (or write a Desktop entry with one), hover the row for
   half a second. Expect: a tooltip with the whole name and comment; none over a row whose texts fit.
4. **Desktop widget drag** (`docs/guide/examples/04-surfaces/desktop-widget`). Start with the
   example, drag the clock card with the pointer, stop and start the shell. Expect: it is drawn
   under the windows, over the wallpaper; it moves with the pointer; after a restart it is where you
   left it (`registry.json`, key `Main@<output>`).
5. **Still open from earlier releases:** the hardware unplug of a monitor (UC10) and the first frame
   of the Launcher (B16).

## Results (owner, 2026-12-03)

Run with a kit built from the released 0.3.3 (`tests/kwin/0.3.3`, since removed).

* Pass: start, Launcher first frame (B16), Launcher wheel scroll, short row opens no tooltip, brightness keys (UC3), desktop widget drag and its place after a restart (UC5), monitor power-off and on until KDED reported the display disconnected, the same message as an HDMI unplug (UC10).
* Found and fixed in 0.3.4, then re-checked (`tests/kwin/0.3.4`, since removed) and passed 3 of 3: the Launcher's keyboard selection did not scroll into view (#244); the tooltip of a cut Applications row was a blank card (#242); the Brightness_OSD card and bar grew at 85 % and above (#243).
* The desktop widget sits behind windows by design (`Layer: BOTTOM`; `Layer: TOP` puts it above, stated in the guide).
