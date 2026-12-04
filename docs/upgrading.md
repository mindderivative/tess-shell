# Upgrading

How to move to a newer Tesserae Shell, what a release promises about your files, and what to do when a file written for an older release is refused. Tesserae Shell is pre-alpha: before 1.0 a minor release (0.X.0) may change files, commands and the module contract, and each change is listed in the changelog.

## The short version

1. Read the [changelog](#changelog) for the releases between yours and the new one: *Changed* and *Removed* lines are what can touch your files.
2. Upgrade the package.
3. Run `tesserae-shell check`. If it is clean, you are done; restart the shell.
4. If it reports `tdl-old-version` or `deprecated-key`, run `tesserae-shell migrate --check` to see what would change, then `tesserae-shell migrate`.
5. If a module of yours (Python) stops working, the changelog names the contract change; migrate does not rewrite Python.

## Upgrade the package

Use the same tool you installed it with ([Install and start](guide/install.md#install)):

```sh
uv tool upgrade tesserae-shell       # installed with uv tool
pipx upgrade tesserae-shell          # installed with pipx
pip install --upgrade tesserae-shell # in a virtual environment of your own
```

Then confirm what you have:

```sh
tesserae-shell version
```

The shell needs Python 3.14 or newer and pins ranges of its libraries (the engine, the expression language and the TDL reader), which the package manager installs together; you upgrade one package. A shell that is running keeps running the old code until you restart it (`systemctl --user restart tesserae-shell` under the session unit, or stop it and run it again). After moving or reinstalling the shell, `tesserae-shell install-session --force` rewrites the unit so it points at the new command.

## What a release promises

The full policy is in [The command line](guide/command-line.md#versions-and-what-a-release-promises) and, with the reasoning, in the design note Version Policy and Migration (design vault, private, not part of this site). In short:

* **A patch** (0.x.Y) fixes things and changes no file, command or API.
* **A minor before 1.0** (0.X.0) may change anything. Each change is in the changelog under *Changed* or *Removed*, with a `migrate` step when it touches your files.
* **From 1.0**, a minor only adds; a file valid for 1.X stays valid for 1.Y; a rename or removal waits for a major and is deprecated for at least two minors first.
* Several numbers move on their own: the TDL language version (`TDL:` in a file), the TEL language version, the schema export version, the module contract and the registry format. The table is in [Versions and what a release promises](guide/command-line.md#the-version-numbers).

## `migrate`

```sh
tesserae-shell migrate --check   # change nothing; exit 1 if any file would change
tesserae-shell migrate           # rewrite the files that need it
```

`migrate` brings your `.tdl` files to the current format with an ordered list of numbered steps. Each step rewrites text only and does nothing to a file that is already at its target. In 0.2.0 there are two:

* **Step 0001, TDL 0.1 to TDL 0.2:** a slot written `{{ expression }}` becomes `<| expression |>` and `TDL: 0.1` becomes `TDL: 0.2`. No other byte of the file changes. A slot whose text holds `|>` outside a quote cannot be written in the new form: it is reported and that file is left as it was.
* **Step 0002, renamed keys:** a deprecated key or block is written under its new name. Nothing is deprecated in 0.3.0, so this step has nothing to do yet.

What you see, for a file written for TDL 0.1 (this is `--check` on a copy):

```text
step 0001: TDL 0.1 to TDL 0.2: a slot is written <| expression |>, not {{ expression }}; TDL: 0.1 becomes TDL: 0.2
  would change: Shells/Main_Shell.tdl (2 edits)
1 file(s) to change, 0 not migrated
```

Exit code 1 means `--check` found work. Without `--check`, the changed files are listed, then the verdict of `check` on the result.

What it does to be safe:

* Before it writes, the originals are copied to `<configuration folder>/.migrate-backup/<timestamp>/` with their relative paths. Nothing is deleted, so a run that is interrupted leaves every original in the backup and a second run is safe.
* Each file is replaced through a temporary file and a rename: a file is either as it was or fully migrated.
* It writes only inside the configuration folders and never starts a shell.
* It refuses to run while a shell is running (exit code 4), because a reload would read half-migrated files. Stop the shell first, or pass `--force`. `--check` never refuses.
* It does not rewrite the Python of your modules.

The options and exit codes are in [The command line](guide/command-line.md#migrate); `--json` prints the result as data for a script. Start with `--check`, and keep your folder in version control if you can.

## The `Shell:` pin

A file's metadata block may say which shell release it needs:

```tdl
---
TDL: 0.2
Shell: 0.2
Name: Main_Shell
---
```

`Shell:` is the minimum release (major and minor). If it is newer than the shell you run, the file is refused with the error `shell-too-old`, at the `Shell:` line, and the hint says which release to install. Install it, or lower the pin if the file does not need it. A pin is how a file you share says what it was written for; leaving it out is fine.

The same block can pin `TDL:` (the language version; a version the installed library does not read is `version-pin`) and, for a file that needs them, `TRE:` and `TEL:` for the engine and the expression language. A file for an older language (today, TDL 0.1) is refused with `tdl-old-version` and the hint to run `migrate`; the shell does not read it and warn, because a file that parses differently from what its author wrote is worse than a clear stop. All of these are in [Messages](reference/messages.md#the-file-and-its-text).

## Deprecations

A key, block, parameter or command that is renamed or replaced keeps working under its old name for one minor before 1.0 (two after), with the warning `deprecated-key` (or `deprecated-command` on the command line) naming the replacement and the release that removes it. The schema export marks it, and `migrate` rewrites it.

**Nothing is deprecated in 0.3.0.** A removed key is an error, `removed-key`, whose hint says what to do; today that is a Bar's `Reveal_Key`.

## Upgrading from 0.4.0 to 0.5.0

Nothing needs migrating: no key is deprecated or removed, and `tesserae-shell migrate` has no step for 0.5.0. Upgrade the package, run `tesserae-shell check`, restart the shell.

* **The schema export** is 1.60, up from 1.56, all additive: 1.57 adds the Clock's `Calendar`, `Week_Start` and `Show_Week_Numbers`, the module `Calendar` and the shipped Popup `Clock_Calendar`; 1.58 adds the module `Run_Button`; 1.59 adds the modules `Notes` and `Notes_Editor` and the shipped Popup `Notes_Popup`; 1.60 adds the block `Terminal`. A program that reads the export (a configuration app) lists them.
* **New:** `Clock { Calendar: true }` opens a month when pressed; `Run_Button` runs a command (one string, no shell) and shows running, done or failed; `Notes` keeps one plain-text note in `$XDG_DATA_HOME/tesserae-shell/notes.txt`; the `Terminal` block runs your login shell in a grid of cells (a drop-down terminal is a Panel that holds one).
* **Behavior that changes:** nothing in your files.

## Upgrading from 0.3.4 to 0.4.0

Nothing needs migrating: no key is deprecated or removed, and `tesserae-shell migrate` has no step for 0.4.0. Upgrade the package, run `tesserae-shell check`, restart the shell.

* **The schema export** is 1.56, up from 1.53, all additive: 1.54 adds the action `Run` (`Command`, `Working_Directory`); 1.55 adds the modules `CPU`, `Memory`, `Disk` and `Meter_Face`; 1.56 adds the module `Monitor`. A program that reads the export (a configuration app) lists the new action and modules.
* **New:** `Action: Run` starts a program written in your file (a list of words, no shell, never a slot); the resource meters `CPU`, `Memory` and `Disk`; and `Monitor`, which reads a URL or a file you name (`tesserae-shell check` lists every source as an `info` line, which never fails the check).
* **Export details:** the params `Display` and `Format` list their choices, and a key a module declares as a param is no longer repeated in its `common_keys`; a program that reads the export should read the param.
* **Behavior that changes:** nothing in your files. The bar track of a meter has an outline so it shows in High_Contrast.

## Upgrading from 0.3.3 to 0.3.4

Nothing needs migrating: no key is added, deprecated or removed, and the schema export is still 1.53. Upgrade the package (`uv tool upgrade tesserae-shell` or `pip install -U tesserae-shell`), run `tesserae-shell check`, restart the shell. What changes is behaviour: the Launcher's keyboard selection scrolls into view, the tooltip of a cut Applications row is readable, the `Brightness_OSD` card keeps its size at every level, and a call on an optional D-Bus service that is absent is logged at debug level.

## Upgrading from 0.3.2 to 0.3.3

Nothing needs migrating: no key is deprecated or removed, and `tesserae-shell migrate` has no step for 0.3.3. Upgrade the package, run `tesserae-shell check`, restart the shell.

* **The schema export** is 1.53, up from 1.50, all additive: 1.51 adds `source` (file, line, column, path) and `opens` to the preview model's entries (`PREVIEW_VERSION` stays 1); 1.52 adds the shipped module `Brightness_OSD`; 1.53 adds the common block key `Tooltip_When_Cut`, and lists `Class` in every module's `common_keys` (a call takes a `Class`). A program that reads the export (a configuration app) lists the new module and key and may read the new preview fields.
* **New:** `Brightness_OSD` (put it in a hidden, click-through Panel as `Volume_OSD`; it needs KDE power management on the session bus and shows nothing without it). `Tooltip_When_Cut: true` next to a `Tooltip` opens the tooltip only while a `Text` inside the block is cut short. A `Tooltip` may be written inside `If` or `For` of a module's layout, and a module call takes a `Class`.
* **Behaviour that changes:** the Launcher's results scroll when `max_results` is large (they were clipped); the Applications rows show a cut name or comment in a tooltip; shortcut mode no longer carries its own held-modifier workaround (the engine reports the held modifiers; the engine floor is 0.6.14).
* **The documentation** no longer carries the design notes; the reference pages `reference/tdl.md` and `api/python-api.md` are generated.

## Upgrading from 0.3.1 to 0.3.2

Nothing needs migrating: no key is added, deprecated or removed, and the schema export is still 1.50. Upgrade the package (`uv tool upgrade tesserae-shell` or `pip install -U tesserae-shell`): it pulls tre 0.6.14 (`tesserae-engine>=0.6.14,<0.7`). Run `tesserae-shell check` and restart the shell. The new renderer costs a little more GPU time for animated shader fills (the Frame's join shaders): about 6 % on a software renderer in a quick measurement; ordinary frames are within 5 %.

## Upgrading from 0.3.0 to 0.3.1

Nothing needs migrating: `tesserae-shell migrate` has no step for 0.3.1, and no key is deprecated or removed. Upgrade the package, run `tesserae-shell check`, restart the shell.

* **The schema export** (`schema_version` in `tesserae-shell schema --json`) is 1.50, up from 1.49. The change is additive: the TextField key `Caret_Blink` and the theme token `motion.caret_blink` (the Default theme writes 530; `Reduced_Motion` writes 0).
* **What can look different** in a file that did not change: the caret of a text field blinks (530 ms; write `Caret_Blink: 0` on a field, or `Motion { Caret_Blink: 0 }` in your theme, for a steady one).
* **Shortcut mode:** F6 and Shift+F6 switch between the surfaces; Tab and Shift+Tab move between the controls inside the surface that has the keyboard. `Next_Focus` and `Previous_Focus` have no default key: if your `settings.tdl` binds Tab to `Next_Focus`, Tab still moves surface instead of control (the shell no longer needs it: use F6, or another key). A surface written `Keyboard: ON_DEMAND` now takes the keyboard from the application in front when the mode starts.
* **The engine pin** is unchanged: `tesserae-engine>=0.6.13,<0.7`.

## Upgrading from 0.2.0 to 0.3.0

Nothing needs migrating: `tesserae-shell migrate` has no step for 0.3.0, and no key is deprecated or removed. Upgrade the package, run `tesserae-shell check`, restart the shell.

* **The schema export** (`schema_version` in `tesserae-shell schema --json`) is 1.49, up from 1.12. The changes are additive: new keys (`Density` on every block, `Padding`, `Auto_Hide`, `Animation`, `Hover_Layer` and the other state-layer keys, `Empty`, `Count`, `Helper`, `Error`, `Selection: MULTIPLE`, `Appearance.Scheme`), the roles `LISTBOX` and `OPTION`, the `preview` section. A file written for 0.2.0 stays valid.
* **What can look different** in a file that did not change: the hover layer fades in 15 ms; a disabled control is at opacity 0.38; a shell with no `Appearance.Stylesheets` gets the shipped `Default` stylesheet; a Label ends over-wide text with an ellipsis; the Launcher's results are a listbox and not a Tab stop; a List you can choose from is a `listbox` of `option` entries to a screen reader. The changelog lists each one under 0.3.0.
* **The engine pin** is `tesserae-engine>=0.6.13,<0.7`; the package manager installs it with the shell.
* **Linux only.** The shell runs on KDE Plasma on Wayland (ADR-0025); there is no macOS or Windows version.
* **Density:** every block takes `Density: DEFAULT | COMPACT | DENSE`, and the level cascades to modules and popups. The shell's own level (`Appearance.Density`) is still COMPACT unless you change it.
* **For a tool that draws a mockup** (the configuration app's View): `from tess_shell.preview import preview, list_shells`; `preview(..., measure=True)` lays the blocks out headless and gives each a rectangle; see [The preview model](guide/preview.md).

## What changed for the Python of your modules in 0.2.0

A module of yours (a `Name_Module.py` that does not ship with the shell) now runs in **a process of its own**, one for each module file, instead of inside the shell. The modules that ship with the shell are unchanged. Nothing in your files has to change, and `migrate` does not touch Python. What you may notice:

* A module that hangs or crashes no longer freezes the bars: a callback that runs for 2 seconds is named, at 5 seconds its process is killed (`module-process`), and the module starts again with the usual back-off.
* It is not a sandbox. The process runs as you, as before ([Security and trust](guide/security.md)).
* What a module sends is plain data; `Event.stop()` has no effect in a module of yours (`event-stop`); a `ctx` call that must answer at once raises `ShellCallTimeout` after 2 seconds; the first values of a module can appear just after the bar's first paint. [The module API](api/module-api.md#two-kinds-of-module) lists the differences.
* `tesserae-shell check` now reads your modules' Python without running it (`module-import`, `module-classes`, `module-no-python`), and `check --import-modules` imports it in a throwaway process. [Messages](reference/messages.md#at-run-time) has the new findings `module-process`, `module-actions` and `event-stop`.
* Each process costs about 20 MB. `Debug { User_Modules_In_Process: true }` in `settings.tdl` puts your modules back in the shell's process, as in 0.1.x; it applies after a restart.
* The schema export version (`schema_version` in `tesserae-shell schema --json`) is 1.12; the changelog calls the change additive.

## Changelog

Every release in order, oldest first, with an *Unreleased* section (the next release) at the end whenever there are changes not yet released. It says what changed and what was removed.

--8<-- "CHANGELOG.md:3:"
