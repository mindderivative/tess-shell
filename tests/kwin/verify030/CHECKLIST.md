# tesserae-shell on your real KWin: the checklist, run 2 (start with R, about 20 minutes)

**SAVE AFTER EVERY SECTION (Ctrl+S in your editor), or write each answer with `fish ctl.fish note B3 pass` / `fish ctl.fish note B3 fail: what I saw`: it goes straight into `answers.md` next to this file and cannot be lost. Never press a quit, close or save key while the shell's surfaces might have the keyboard: this list asks for none (H uses F9, F10 and F11 with Ctrl+Alt+Shift, which no application uses).**

Answer inline, one line each: `A3 pass` or `A3 fail: what I saw` (a screenshot helps; say its file name), or with `ctl.fish note` (see above). Start at any section: the README says which ones need what.
Pictures of the expected look are in `expected/` (taken on a test compositor with software rendering: fonts and shadows differ a little on KWin, so look at WHAT is there, not at pixels).

## Before you start

* Your live tesserae-shell must not be running (a second shell refuses to start, exit code 4, and touches nothing).
* This kit touches only the folder it is in. It uses **HDMI-A-1 only** (never DP-1), starts **no real application** (the Launcher lists 30 fake "Kit App NN" entries) and ends by itself after the minutes you give it. `main` and `frame` register no global shortcut; `shortcuts` does (two made-up chords): when it stops the keys go inactive, and the component `tesserae-shell` stays in System Settings > Shortcuts until you remove it there.
* Commands are fish. Two terminals: **T1** runs the shell, **T2** controls it.

Already verified by you, so NOT in this list: Bars, Panels, Popups and plain tooltips, the Frame's strips and melded Panels and peek, monitor hot-plug, the Clock, hot reload, Bar Auto_Hide (A1-A7 of the earlier round).
Fixes from your earlier findings are re-checked in one line each, marked **(recheck)**.

## R. Retest of run 1 (start here; each item is a fix for something you found)

Do S first (`fish setup.fish main`, then `fish run.fish main 60`). Answer with `fish ctl.fish note R1 pass` or `note R1 fail: what I saw`.

* R1 (C3) Click the top bar, then F6 four times: the surface that has the keyboard (Top_Bar, Lab, Lists, wrapping) is the ONLY one with a focus ring on its first control. Then Shift+F6 four times: it goes the OTHER way round, and the ring leaves each surface it leaves.
* R2 (E2) Open a window (any application of yours is fine: only click its task button, nothing else), click its task button once while that window is the active one. Expect: it minimises. Click the button again: it comes back and is active.
* R3 (D5) Click `Apps`, then click a window on HDMI-A-1; repeat and click a window on DP-1. Expect: the panel closes both times and the window you clicked has the keyboard at once (the click itself is taken by the shell and does not reach the window).
* R4 (B5) Fade_Bar: let it fade out (move the pointer onto it and away, wait 2 s). Expect: nothing of it on DP-1, at the top edge or anywhere.
* R5 (H3) `fish run.fish shortcuts 20`, `fish ctl.fish keyclient`, click the Key Client, Ctrl+Alt+Shift+F9 (the mode starts), Tab (the Key Client hears nothing and the ring walks the controls of the top bar, round the end), F6 (the keyboard goes to the note panel; Shift+F6 goes back), then Ctrl+Alt+Shift+F11. Expect: the mode ends and the Key Client heard none of it. (`fish ctl.fish leave` is the other way out.)
* R6 (Ctrl+C) In T1 press Ctrl+C once. Expect: the log ends with `stopping` and `stopped` and NO `resource_tracker ... leaked semaphore objects` warning.
* R7 (G1) `fish run.fish frame 20`. Expect: the ring is flush with the edge of HDMI-A-1: no strip of desktop outside it (the old picture had a 4 px margin: it was in the kit's config, now 0).

Sections A to I below are the first run's list: only what you did not pass last time matters.

## S. Start (needs: nothing)

* S1 T1: `fish setup.fish main` (once; installs the tip of main into `./venv-main`). Expect: it ends printing `tesserae-shell 0.3.0` (the version string is still 0.3.0 on main).
* S2 T1: `fish run.fish main 60` (the shell ends by itself after 60 minutes; Ctrl+C ends it now). Expect: a bar across the top of HDMI-A-1 only, two panels (left and right) and a small bar at the bottom; nothing on DP-1; windows are pushed below the bar. Picture: `expected/main-dark.png`.
* S3 T2: `fish ctl.fish status`. Expect: `state: running`, `tesserae-shell 0.3.0`, monitors `Main (HDMI-A-1)`.

## A. Just look (no clicks) (needs: `main` running)

* A1 The top bar. Expect: a 16 px gap at both ends (Padding), the button `Apps` on the left, four house icons of growing size on the right (16, 20, 24, 32 px, all crisp, none blurred or cut), then the clock.
* A2 The Lab panel (right): three buttons `DEFAULT 40`, `COMPACT 32`, `DENSE 28` of three visibly different heights (about 40, 32 and 28 px), each text centred.
* A3 The Lists panel (left). Expect: a list `Apple ... Fig` with a thin scrollbar thumb at its right edge (the list is taller than its box), the text `Nothing to show` under "An empty list", and a box of `Line 1 ...` with its own thumb.
* A4 The look of the surfaces. Expect: rounded panels with a soft shadow under them, readable text, no square corner showing behind a rounded corner.
* A5 Real modules in the bar (what is on your machine): Network, Battery, Audio icon, Tray icons, Workspaces, Tasks. Expect: the icons are the right size and colour for the dark scheme, none missing without a reason.

## B. Pointer (needs: `main` running)

* B1 Hover `One` in the Lab panel, then move away. Expect: a quick soft fade of the hover layer (about 15 ms: it looks instant but not abrupt) and NOTHING left painted after you leave (no stuck pixel or ghost square). Picture: `expected/tooltip-and-hover.png`.
* B2 Keep the pointer on `One` for a second. Expect: a tooltip card `Tooltip card on a Button` (light card, dark text, small rounded corners) below the button, fading in; moving away closes it after a moment; pressing the button closes it and it does not come back until you leave and return.
* B3 Hover `Two`, the toggle and the checkbox, press and hold each. Expect: a hover layer, a slightly stronger layer while pressed, the toggle's thumb moves, the checkbox draws a mark.
* B4 Wheel over `Line 1 ...` and the Fruit list. Expect: they scroll smoothly; the thumb grows a little when the pointer is on it and can be dragged.
* B5 Fade_Bar (bottom). Move the pointer onto it and away and wait 1.5 s. Expect: it fades out (not slides) over about 0.3 s; moving the pointer to the very bottom edge brings it back with a fade.
* B6 Right-click the Audio icon (if your machine has sound). Expect: a menu that fades in, a row for each output, the current one marked; Escape or a click outside closes it with a fade and your keyboard goes back to where it was.
* B7 Hover the Tray icons, Network and Battery. Expect: a tooltip each; each icon's click area is at least the size of its icon (no dead pixels around it) **(recheck)**.

## C. Keyboard in the surfaces (needs: `main` running; before typing anything click the surface: if no ring appears, STOP typing, your keys are going to another window)

* C1 Click the Lab panel's background, then press Tab repeatedly. Expect: a ring (blue outline, 3 px, a little off the block) moves through `One`, `Two`, the toggle, the checkbox and the text field, then wraps; clicking with the mouse draws NO ring.
* C2 In the text field type a few letters. Expect: they appear; the ring stays on the field.
* C3 Press F6 (and Shift+F6) a few times. Expect: the keyboard moves between the shell's surfaces in the order Top_Bar, Lab, Lists, wrapping; the surface that has it shows a ring on its first control.
* C4 In the Lists panel click `Apple`, then hold Shift and press Down. Expect: `Apple` and `Banana` both marked (a blue outline each). Picture: `expected/multi-select.png` (made with two presses). **Tell me how many presses it took**: on my test compositor the first press after a click did nothing and the second extended; I do not know yet whether that is the test rig or the shell.
* C5 Press Ctrl+Down twice, then Ctrl+Space. Expect: the focus moves two rows without changing the marks, and Ctrl+Space toggles the focused row's mark.
* C6 Press Ctrl+A, then Escape. Expect: all seven rows marked. Escape then hides the Lists panel (a Panel that takes the keyboard is hidden by Escape; the list itself does nothing on it); the marks are still there when you show it again.
* C7 Click `Banana` alone. Expect: only `Banana` is marked; the other marks go.

## D. Launcher (needs: `main` running)

* D1 Click `Apps` in the top bar. Expect: a panel with a search field in the middle of the screen and the first fake applications `Kit App 01 ...`; the field has the keyboard at once (the caret blinks about every half second, 530 ms on and 530 ms off, and is solid while you type; it is steady only under reduced motion). Picture: `expected/launcher.png`.
* D2 Type `kit app 07`. Expect: the list narrows to `Kit App 07`; the first row is marked.
* D3 Press Down, Up, Tab. Expect: Down/Up move the mark; Tab keeps the keyboard in the field (it does not move into the list) **(recheck)**.
* D4 Press Enter. Expect: the panel hides; in T2 `cat work/launched.txt` shows a line `started: 07` (the fake application ran) **(recheck of Enter)**.
* D5 Open it again (`Apps`), press Escape; open it, click outside it. Expect: Escape hides it; a click outside hides it too (the click is taken by the shell: click again to use the window under it).

## E. Windows and the task list (needs: `main` running)

* E1 Open two windows of your choice on HDMI-A-1. Expect: both appear in the bar's task list with their titles (one line, ending in an ellipsis if long); the active one looks different from the other.
* E2 Click a task button; then minimise a window. Expect: a click on a window that is not active activates it, a click on the active one minimises it (R2); a minimised one is shown by more than dimming (a mark), as the spec says.
* E3 Maximise a window. Expect: it starts below the top bar and ends above the Fade_Bar while that is showing; when the Fade_Bar has faded away the window grows into its space.

## F. Live changes (needs: `main` running; T2; the shell reloads by itself)

* F1 `fish ctl.fish scheme LIGHT`. Expect: within about a second every surface turns light (white panels, dark text, dark icons) without a restart and without a flash of black; the tooltip card and menus follow. Picture: `expected/main-light.png`.
* F2 `fish ctl.fish scheme DARK`. Expect: back to dark.
* F3 `fish ctl.fish density DENSE`. Expect: the shell's own controls shrink (the three buttons in the Lab stay as written: they carry their own Density). Then `fish ctl.fish density COMPACT` brings it back.

## G. The Frame variant (needs: stop `main`, run `frame`)

* G1 T1: Ctrl+C, then `fish run.fish frame 20`. Expect: a dark ring round HDMI-A-1 with a `Frame` label and the clock in its top strip, a blue inner border with rounded inner corners, and a small tab at the bottom middle. Picture: `expected/frame.png`.
* G2 Look at the inner edge of the ring against your wallpaper. Expect: a soft shadow falling INTO the screen from the ring (this ring is path-drawn: the variant whose shadow was built separately), smooth rounded corners, no jagged or doubled edge.
* G3 Move the pointer onto the tab at the bottom, then away. Expect: the dock slides out (about 0.25 s) with three icons, and slides back; the ring's edge is clean afterwards (nothing left behind).

## H. Global shortcuts and shortcut mode (needs: the MAIN build, `fish setup.fish main` once, which has the keyboard fix that 0.3.0 on PyPI lacks; stop the others, run `shortcuts`; **registers two global keys with KDE**; SKIP this section safely if you would rather not: nothing else depends on it)

The mode's keys are Ctrl+Alt+Shift+F9 (on), F11 (off), F10 (Launcher), Tab and Shift+Tab (controls inside the surface that has the keyboard), F6 and Shift+F6 (surface to surface). None of them is a quit or close key of an application. **Do this section with the Key Client, never with your editor in front**: it is a small window that shows the keys it hears and does nothing with them (`fish ctl.fish keyclient`).

* H1 T1: Ctrl+C, then `fish run.fish shortcuts 20`. Expect: a bar with two buttons and a note panel; the log line `shortcuts: N of N actions registered`.
* H2 T3: `fish ctl.fish keyclient`, click that window. Press Ctrl+Alt+Shift+F10. Expect: the Launcher opens (a global key through KDE's kglobalaccel) and the Key Client hears NOTHING; Escape closes the Launcher.
* H3 With the Key Client still clicked (it has the keyboard), press Ctrl+Alt+Shift+F9, then Tab and F6. Expect: the Key Client hears NOTHING (this is the fix: the bars are written `Keyboard: ON_DEMAND`, as most are, and KWin must still hand the mode the keyboard), Tab moves the ring from control to control of the bar, F6 moves the keyboard to the note panel (Shift+F6 back), and the log has no `did not give ... the keyboard` warning. If the Key Client lists `Tab`, the fix does not work on your KWin: say so, with the log lines `shortcut mode:`. Leave the mode with Ctrl+Alt+Shift+F11 (the Key Client must stay silent for that too) or `fish ctl.fish leave`.
* H4 Enter the mode again (F9 chord) and click another application's window. Expect: the mode ends within about 2 seconds and your keys go to that window.
* H4b A denied grab ends the mode: `fish ctl.fish denied`, Ctrl+C, `fish run.fish shortcuts 20`, click the Key Client, press the F9 chord. Expect: about 1.5 seconds later the log says `the compositor did not give Top_Bar the keyboard (on_demand) ... the mode ends`, the focus ring goes away, and the mode is off (the status says so); the Key Client got Tab if you pressed it before that. Then `fish ctl.fish granted` and restart `shortcuts` for H5.
* H5 T1: Ctrl+C, then press Ctrl+Alt+Shift+F10 again. Expect: nothing happens (the key is inactive). In System Settings > Shortcuts the component `tesserae-shell` is still listed: remove it there (select it, Remove) when you are done.

## I. install-session (needs: nothing running; OPTIONAL; it writes into YOUR real `~/.config/systemd/user`: say "skip I" if you would rather not)

* I1 `./venv-main/bin/tesserae-shell install-session --print`. Expect: the unit and desktop file as text, nothing written.
* I2 `./venv-main/bin/tesserae-shell install-session` then `systemctl --user daemon-reload` and `systemctl --user start tesserae-shell.service` (after stopping T1). Expect: the shell starts from the unit with the config in `~/.config/tesserae-shell` (your LIVE config), so only do this if that is what you want to test; `systemctl --user stop tesserae-shell.service` ends it.
* I3 `./venv-main/bin/tesserae-shell install-session --remove`. Expect: the unit and desktop file are gone and `systemctl --user daemon-reload` is clean.

## When you are done

T1: Ctrl+C (or wait). `rm -rf work` forgets the throwaway config and state; the folder is yours to delete. Nothing else was changed on your machine, apart from H (the `tesserae-shell` component in System Settings > Shortcuts: remove it there) and I (if you did it; I3 undoes it).
