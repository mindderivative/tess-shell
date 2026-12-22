# Writing a module

A module of your own is a layout in TDL and a Python file beside it. The layout says what is drawn; the Python says what is true: it keeps the state, reacts to a click and sends the values the layout shows. You use the module in a shell file the way you use the ones the shell ships ([Modules](modules.md)).

This page builds one small module, `Tally`, a counter. A click adds to it, a click with the secondary button sets it back to 0. Every name the page uses is described exactly in the [module API reference](../api/module-api.md).

> A module of your own runs in a process of its own, started by the shell, as you and with your rights. That process is there so that a module that hangs or crashes does not freeze your bars; it is **not** a sandbox. See [Trust](#what-the-shell-does-with-your-python) below and [Security](security.md).

## The folder

A module lives in `Modules/` of your [configuration folder](configuration-folder.md), in a folder of its own named like the module:

```text
Modules/
  Tally/
    Tally_Module.tdl      the layout: the name, the params, the block tree
    Tally_Module.py       the Python: one class that extends Module
```

The Python file has the name of the layout file with `.py` in place of `.tdl`, and sits next to it. A layout with no Python file beside it is an error (`module-no-python`, naming both files). A module that has no behavior still needs the file; the shipped `Toggle` has a class with `pass` in it.

A module that has a look of its own can name a style file in its layout (`Style: Tally_Style.tdl`, as the shipped modules do); this page uses the theme's colors and does not need one.

## The layout

The metadata block names the module (`Name: Tally`, which is what a shell file writes to use it), then one `Module { }` block holds the params and the block tree:

```tdl
---
TDL: 0.2
Name: Tally
---
Module {
    Params {
        step { Type: number, Default: 1 }
    }
    FlexBox {
        Name: Root
        Role: BUTTON
        Label: <| text |>
        Padding: [10, 4, 10, 4]
        On_Click { Action: bump, amount: <| params.step |> }
        On_Secondary_Click: reset
        Children {
            Text {
                Name: Face
                Text: <| text |>
            }
        }
    }
}
```

* **`Params`** lists what a use may set: here `Tally { step: 5 }`. A param has a `Type` (`string`, `number`, `boolean`, `path` or `icon`) and an optional `Default`; one with no default must be given. An unknown param in a use is an error with the nearest names as a hint.
* **The block tree** is built from the [blocks the shell has](first-bar.md#the-blocks-you-can-put-in-a-bar). A use of the module also takes the common keys of every module use (`Width`, `Margin`, `Label` and the rest, [Modules](modules.md#using-a-module)).
* **A `<| ... |>` slot** is an expression whose value the block shows and keeps up to date. It reads two things: `params.step`, a param of this use, and a name the Python sent, like `text`. When the Python sends a new value, only the blocks that read it change.
* **The type of the key decides what a slot may give.** `Text:` takes a string, a number key takes a number, a color key takes a color string such as `"#8fd3b6"`, an enum key one of its upper-case words. A slot that gives something else is logged as a warning with the key and the value, and the block keeps what it had. The [reference](../api/module-api.md#values) lists every kind.
* **Events and handlers.** `On_Click { Action: bump, amount: <| params.step |> }` calls the module's own `@action` named `bump`; `amount` is an argument, a plain value or a slot that is evaluated when the click happens. `On_Secondary_Click: reset` is the short form, a bare action name with no arguments. The events a block can raise are in [Surfaces](surfaces.md#showing-hiding-and-toggling) and on each block's page.

* **`Receives`** sends the events written on a use to a block that is not the root. A module whose root is a `FlexBox` that holds a `TextField` writes `Receives { On_Changed: Field, On_Submit: Field }` beside `Params`, with `Name: Field` on the `TextField`; `Pair { On_Changed: edited }` then raises `edited` when the field changes. Each name is a block's `Name` in the layout, the block must raise that event (the shell checks it when it reads the module, not on each use), and an event `Receives` does not name goes to the root block as before. The common keys of a use (`Width`, `Enabled`, `Label`) still go to the root.

Send every value the layout reads as early as you can, in `start()` as `Tally` does: the shell keeps what is sent before a surface exists, and a surface that is drawn then shows it.

### The names of params

A param is written in the call like a block key (`Clock { Week_Start: MONDAY }`). **The convention is a capital first letter with underscores, like the block keys: `Interval`, `Warn_At`, `Show_Week_Numbers`.** The older shipped modules (the Clock's `format`, `locale`, `hour_cycle`, `timezone` and `tooltip_format`, the Battery's `show_percent`, the Audio's, Network's, Tasks' and Applications' keys) were written in lower case before the convention, and keep those names: renaming them would break files that exist. A new param of a module that has such names follows the convention (`Clock { Calendar: true }` beside `format`). A param cannot be called `Name`, `Style`, `Tooltip` or `Class`: on a call those are the block's own keys (the resource meters call their `Style` key `Display`).

## The Manifest

A module may say what it needs and what it does, for the reader and for `check`:

```
Module {
    Manifest {
        Needs { Commands: ["spectacle"], Services: ["system:org.freedesktop.UPower"], Compositor: KWIN }
        Capabilities { Network: false, Process: true, Files: ["~/.cache/mymodule"] }
    }
    ...
}
```

| Key | Meaning |
|---|---|
| `Needs.Commands` | programs the module starts; each is looked up on the path |
| `Needs.Services` | D-Bus names, with `session:` or `system:` in front (default session), or an absolute socket path |
| `Needs.Compositor` | `ANY` (default) or `KWIN` |
| `Capabilities.Network` | the module opens network connections (default `false`) |
| `Capabilities.Process` | the module starts processes (default `false`) |
| `Capabilities.Files` | paths outside the module's own folder it reads or writes (no secrets) |

Every key is optional, and an unknown key is an error like in any other block. `tesserae-shell check` warns, naming the module and the item, for each need that is missing **in a module your shell files use** (a service is only asked who owns its name; it is never called or started). `status` lists the capabilities a running module declares (`Network`, `Process`, `Files`: names only, never a value).

**A manifest is a label, not a limit.** The shell does not stop a module from doing more than it declares: your Python runs with what your user can do ([Security](security.md)). Read it like the label on a box.

### modules.lock

If a file `modules.lock` is in your config folder, `check` compares it with the module files. It is JSON, written by hand or by a tool for modules you took from a git source (the shell has no install command and never fetches anything or runs git):

```json
{"version": 1,
 "modules": [{"name": "Gpu_Temp", "url": "https://example.org/me/gpu-temp", "commit": "<40 hex>",
              "files": {"Gpu_Temp_Module.py": "<sha256>", "Gpu_Temp_Module.tdl": "<sha256>"}}]}
```

File names are relative to the module's folder. `check` warns for each listed file that differs or is missing, and, when the module has a folder named like itself, for a file in it that is not listed. A malformed lock file is one warning and the checks are skipped; no lock file is no warning. The lock only says the files are as they were when it was written, not that the source was trustworthy. Warnings never stop the shell.

## The Python

```python
"""Tally: a counter. The class name is the module's Name."""

from __future__ import annotations

from tess_shell import Event, Module, action
from tess_shell.modules.context import UseRecord


class Tally(Module):
    def start(self) -> None:
        # one instance serves every use, so the counts are kept by use key
        self.counts: dict[str, int] = {}
        for use in self.ctx.uses.values():
            self.show(use.key)

    def validate_use(self, use: UseRecord) -> None:
        step = use.params.get("step", 1)
        if step < 1 or step != int(step):
            raise ValueError(f"step must be a whole number of 1 or more, not {step}")

    def use_added(self, use: UseRecord) -> None:
        self.show(use.key)

    def use_removed(self, use: UseRecord) -> None:
        self.counts.pop(use.key, None)

    @action
    def bump(self, event: Event, amount: float = 1) -> None:
        key = event.use
        self.counts[key] = self.counts.get(key, 0) + int(amount)
        self.show(key)

    @action
    def reset(self, event: Event) -> None:
        # a click on the module's own block names its use; a Call from another block names that
        # block's use, so then every use of the module is reset
        keys = [event.use] if event.use in self.ctx.uses else list(self.ctx.uses)
        for key in keys:
            self.counts[key] = 0
            self.show(key)
        self.ctx.announce("Tally reset")

    def show(self, key: str) -> None:
        count = self.counts.get(key, 0)
        self.ctx.send("count", count, use=key)
        self.ctx.send("text", f"Tally: {count}", use=key)
```

The pieces:

* **One class.** The file must hold exactly one class that extends `Module` (imported from `tess_shell`). None, or two, is an error (`module-classes`) naming the file. By convention it is named like the module. It takes no constructor arguments: the shell creates it, sets `self.ctx` and then calls `__init__()` with none, so `self.ctx` is already there in an `__init__` you write.
* **One instance serves every use.** `Tally { step: 1 }` and `Tally { step: 5 }` in the example are two uses of one object. `self.ctx.uses` maps each use's key to a `UseRecord` (its `key`, `name`, `uid`, `monitor` and `params`). The key, `Tally@<uid>`, is what you keep state under and pass back to name a use.
* **`start()`** runs once, on the module's loop thread (the main thread of its process), after the files are read. Return quickly: while a callback runs, the module does nothing else, and after 2 seconds the log names it. Slow work goes to a thread ([below](#slow-work-and-threads)). A value you send in `start()` can appear just after the bar's first paint.
* **`self.ctx.send(key, value, use=...)`** sends a value to the layout. With `use=` it goes to that use; with no `use` it goes to every use of the module. It may be called from any thread and never blocks: the shell takes the value on its next turn and keeps the latest one for each use and key. A value must be a string, a number, a boolean, or a list or dict of those. `None`, a `datetime` or any object is refused with an error in the log and the old value stays.
* **`@action`** marks a method that a layout, a shortcut or `tesserae-shell call` may run. Nothing else in the class can be called from a file. Its first parameter is the `Event` (its `use` is the key of the use whose block raised it); the parameters after it are the handler's arguments by name, so `On_Click { Action: bump, amount: 5 }` runs `bump(event, amount=5)`. `check` reads the handlers, not the Python, so a wrong argument name is found when the shell starts or reloads: the finding is `unknown-argument` (with the nearest name), and a required argument that no handler gives is `missing-argument`.
* **`validate_use(use)`** is called for each use when it is loaded and when its params change. Raise `ValueError` with a message to reject it: it is reported as `module-use` with the message, naming the file. Only `ValueError` is handled.
* **`use_added` / `use_removed`** tell the module that a use came or went: a surface that shows the module appeared or went away, for example after a reload that added or removed a use.
* **`self.ctx.announce(text)`** says a text through assistive technology, once, so a screen reader reads it. Nothing happens when none is connected.

## Using it

A shell file uses the module by its name, with the params as keys. A `Call` handler elsewhere can run its actions as `Module.action`:

```tdl
Tally { step: 5 }
Button { Text: "Reset all", On_Click { Action: Call, Target: "Tally.reset" } }
```

The whole folder, which is also tested to pass `check`:

<!-- BEGIN generated: example-set:12-modules/tally -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The module Tally is in Modules/Tally/. It is used like any other: its name, and its params as keys.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Tally { step: 1 }
                            Tally { step: 5, Tooltip: "Counts in fives" }
                            Spacer { }
                            Button { Text: "Reset all", On_Click { Action: Call, Target: "Tally.reset" } }
                            Clock { }
                        }
                    }
                }
            }
        }
    }
}
```

File `Modules/Tally/Tally_Module.py`:

```python
"""Tally: a counter. The class name is the module's Name."""

from __future__ import annotations

from tess_shell import Event, Module, action
from tess_shell.modules.context import UseRecord


class Tally(Module):
    def start(self) -> None:
        # one instance serves every use, so the counts are kept by use key
        self.counts: dict[str, int] = {}
        for use in self.ctx.uses.values():
            self.show(use.key)

    def validate_use(self, use: UseRecord) -> None:
        step = use.params.get("step", 1)
        if step < 1 or step != int(step):
            raise ValueError(f"step must be a whole number of 1 or more, not {step}")

    def use_added(self, use: UseRecord) -> None:
        self.show(use.key)

    def use_removed(self, use: UseRecord) -> None:
        self.counts.pop(use.key, None)

    @action
    def bump(self, event: Event, amount: float = 1) -> None:
        key = event.use
        self.counts[key] = self.counts.get(key, 0) + int(amount)
        self.show(key)

    @action
    def reset(self, event: Event) -> None:
        # a click on the module's own block names its use; a Call from another block names that
        # block's use, so then every use of the module is reset
        keys = [event.use] if event.use in self.ctx.uses else list(self.ctx.uses)
        for key in keys:
            self.counts[key] = 0
            self.show(key)
        self.ctx.announce("Tally reset")

    def show(self, key: str) -> None:
        count = self.counts.get(key, 0)
        self.ctx.send("count", count, use=key)
        self.ctx.send("text", f"Tally: {count}", use=key)
```

File `Modules/Tally/Tally_Module.tdl`:

```tdl
---
TDL: 0.2
Name: Tally
---
# A counter. A click adds `step`, a secondary click (right button) takes it back to 0. The Python
# sends `count` and `text`; the layout shows `text` and says it again as the accessible name.
Module {
    Params {
        step { Type: number, Default: 1 }
    }
    FlexBox {
        Name: Root
        Role: BUTTON
        Label: <| text |>
        Padding: [10, 4, 10, 4]
        On_Click { Action: bump, amount: <| params.step |> }
        On_Secondary_Click: reset
        Children {
            Text {
                Name: Face
                Text: <| text |>
            }
        }
    }
}
```

<!-- END generated: example-set:12-modules/tally -->

## Letting the user reorder a list

A list in a layout can be put in another order by the user: a drag with the pointer, or Alt with an arrow key on the focused row. Mark the list with `Reorderable: true` and each child that may move with `Reorder_Row: true` (or leave every child movable, the default `Reorder_Items: ALL`). The list is a `Box`, a `FlexBox` or a `ScrollBox`; `Reorder_Axis`, `Reorder_Line_Color`, `Reorder_Line_Thickness`, `Reorder_Ghost` and `Reorder_Ghost_Opacity` change how it looks, and `Reorder_Exempt` and `Reorder_Handle` on a row say which press starts a drag.

The engine moves nothing. The list raises `On_Reorder`, and the module changes its own list and sends it again; the shell then moves the block to match. The handler's event has `from_index` and `to_index` (the row's place among the rows before and after, 0 is the first), `count` (the rows) and `reason` (`"pointer"` or `"keyboard"`), so a layout writes `On_Reorder { Action: move, from_index: <| event.from_index |>, to_index: <| event.to_index |> }`. A drag that is canceled (Escape, a drop outside, a list that changed under it) raises nothing. The engine says nothing itself when a row moves: say it from the module with `ctx.announce`, as "name, position 2 of 5", the way the example does. A `Reorder_Announce` text makes the engine speak too (`{position}` and `{count}` stand for the numbers).

Reorder needs tesserae-engine 0.6.18, which is on the development channel only. On any other engine the keys are accepted and have no effect (one line in the log at start says so, and `tesserae-shell check` warns about a shell file that uses them), so a module has to keep a way to reorder that does not depend on it: the keys of a row (`On_Key_Down`) and, for a pointer, a menu entry. When the engine has the feature, Alt and an arrow on a row of a reorderable list raise `On_Reorder` and not `On_Key_Down`, so a module that does both moves a row once.

<!-- BEGIN generated: example-set:12-modules/shortlist -->
File `settings.tdl`:

```tdl
---
TDL: 0.2
Name: Settings
---
Settings {
    Appearance { Stylesheets: [Default] }
}
```

File `Shells/Main_Shell.tdl`:

```tdl
---
TDL: 0.2
Name: Main_Shell
---
# The module Shortlist is in Modules/Shortlist/. Drag a name to another place, or press Alt and
# Left or Right on it: the module keeps the order.
Shell {
    Monitor {
        Name: Main
        Index: default
        Children {
            Bar {
                Name: Top_Bar
                Edge: TOP
                Width: EXPAND
                Height: 36
                Style { Background: $color.surface }
                Children {
                    FlexBox {
                        Width: EXPAND
                        Flex: HORIZONTAL
                        Align_Items: CENTER
                        Spacing: 16
                        Padding: [12, 0, 12, 0]
                        Children {
                            Shortlist { items: "Mail, Browser, Files, Music" }
                            Spacer { }
                            Clock { }
                        }
                    }
                }
            }
        }
    }
}
```

File `Modules/Shortlist/Shortlist_Module.py`:

```python
"""Shortlist: a row of names the user can reorder."""

from __future__ import annotations

from tess_shell import Event, Module, action
from tess_shell.modules.context import UseRecord


class Shortlist(Module):
    def start(self) -> None:
        # one instance serves every use, so the order is kept by use key
        self.order: dict[str, list[str]] = {}
        for use in self.ctx.uses.values():
            self.show(use)

    def use_added(self, use: UseRecord) -> None:
        self.show(use)

    def use_removed(self, use: UseRecord) -> None:
        self.order.pop(use.key, None)

    def show(self, use: UseRecord) -> None:
        names = self.order.get(use.key)
        if names is None:
            text = str(use.params.get("items", ""))
            names = self.order[use.key] = [n.strip() for n in text.split(",") if n.strip()]
        self.ctx.send("entries", [{"name": n} for n in names], use=use)

    def put(self, use: UseRecord, name: str, to_index: int) -> None:
        """Move ``name`` to a place (0 is the first), say where it went and show the row."""
        names = self.order[use.key]
        if name not in names or not 0 <= to_index < len(names) or names.index(name) == to_index:
            return
        names.remove(name)
        names.insert(to_index, name)
        self.show(use)
        self.ctx.announce(f"{name}, position {to_index + 1} of {len(names)}", use=use)

    @action
    def move(self, event: Event, from_index: int, to_index: int) -> None:
        """The user dragged a name, or pressed Alt and an arrow on it (the engine did that):
        ``from_index`` and ``to_index`` count the names (0 is the first)."""
        use = self.ctx.uses.get(event.use)
        names = self.order.get(event.use, [])
        if use is not None and 0 <= from_index < len(names):
            self.put(use, names[from_index], to_index)

    @action
    def key(self, event: Event, name: str) -> None:
        """Alt and Left or Right on a name, on an engine that has no Reorderable (on one that has,
        the engine moves the name and calls ``move``, and this is not called for that key)."""
        use = self.ctx.uses.get(event.use)
        if use is None or not event.alt or event.ctrl or event.shift or event.meta:
            return
        step = {"arrow_left": -1, "arrow_right": 1}.get(event.key or "")
        names = self.order.get(event.use, [])
        if step is not None and name in names:
            self.put(use, name, names.index(name) + step)
```

File `Modules/Shortlist/Shortlist_Module.tdl`:

```tdl
---
TDL: 0.2
Name: Shortlist
---
# A row of names the user can put in another order. Reorderable lets the engine drag a name (with a
# ghost and a drop line) and move it with Alt and an arrow; it needs tesserae-engine 0.6.18 and, on
# any other engine, is accepted and does nothing. The engine moves nothing: On_Reorder names the
# places, and the Python sends the list again in the new order. On_Key_Down is the same move for an
# engine without Reorderable: the shell never gives a row both, so a key moves a name once.
Module {
    Params {
        # the names, comma separated
        items { Type: string, Default: "One, Two, Three" }
    }
    Values {
        entries {
            Type: list
            Description: "The names, in order."
            Fields {
                name { Type: string, Description: "The name." }
            }
        }
    }
    FlexBox {
        Name: Root
        Role: GROUP
        Label: "Shortlist"
        Flex: HORIZONTAL
        Spacing: 8
        Reorderable: true
        On_Reorder { Action: move, from_index: <| event.from_index |>, to_index: <| event.to_index |> }
        Children {
            For e In <| entries |> Key <| e.name |> {
                FlexBox {
                    Reorder_Row: true
                    Role: BUTTON
                    Label: <| e.name |>
                    Padding: [10, 4, 10, 4]
                    On_Key_Down { Action: key, name: <| e.name |> }
                    Children {
                        Text { Text: <| e.name |> }
                    }
                }
            }
        }
    }
}
```

<!-- END generated: example-set:12-modules/shortlist -->

An action may also be run from outside, by the command line: `tesserae-shell call Tally bump 3` passes `3` as the first parameter after the event (`amount`), and prints what the action returns (`None` prints nothing special). A control call has no use: `event.use` is the empty string, which is why `reset` above treats "no use of mine" as "all of them". See [The command line](command-line.md).

## Testing it

```console
$ tesserae-shell check --config-dir ~/.config/tesserae-shell
ok: 2 files checked
```

`check` reads every TDL file as the shell does: your layout must parse, a use may name only the params the layout declares, and every key and enum word must exist. It reads your Python **without running it**: it finds a file that does not parse (`module-import`, with the line), none or more than one class that extends `Module` (`module-classes`) and a missing file (`module-no-python`). It cannot tell you that the file raises when it is imported, that a handler names an action the class lacks, or that a handler's arguments do not fit the method. `tesserae-shell check --import-modules` imports each of your modules in a throwaway process, which finds an `ImportError` or an exception at the top of the file (`module-import`) or in `__init__` (`module-init`); it runs the top-level code of the file, so use it on code you have read. The rest is found when the shell loads the module, at start or at a reload, and comes back as findings that name the Python file and the line.

So the loop is: edit, save, look at the log.

* A hand test: `tesserae-shell run` in a terminal, with the module in a Bar, and the log beside it. `self.ctx.log` is a [loguru](https://loguru.readthedocs.io/) logger bound to the module (`self.ctx.log.info("started")`). Raise the level with `tesserae-shell log-level DEBUG`.
* `tesserae-shell call Tally bump 3` runs an action without a click.

## Changing it while the shell runs

The shell watches the folder ([hot reload](configuration-folder.md#hot-reload)). What it does when you save:

* **The layout (`Tally_Module.tdl`) changed:** the module keeps running, its instance is kept, and `reload()` is called, if you wrote one. The layout is read again; the values you sent stay.
* **The Python (`Tally_Module.py`) changed:** the shell starts a new process beside the old one, which imports the new file. If that fails, or the file has no class, or two, the old instance **keeps running** and the error is reported. If it loads, the old instance's `stop()` is called, the old process ends, and the new instance is started. The values the old one sent stay until the new one sends. Your own state in the old object is gone, so keep what must survive a reload in a file.
* **Any file has an error:** nothing is applied; the shell shows what it showed.

The shell calls `stop()` when it quits, before a code reload and when the module has no use left. It stops the module's `on_tick` subscriptions and its service subscriptions. The process ends after `stop()` has returned, and takes your threads with it; if `stop()` has not returned within 3 seconds, the process is killed. Close your own files and connections in `stop()`.

## Slow work and threads

Everything the shell calls on a module (`start`, an action, a tick) runs on the one loop thread of the module's process, one callback at a time. That thread is not the one that draws, so a slow callback does not freeze your bars, but it holds up everything else of that module, and one that runs for 5 seconds gets the process killed (see [below](#what-the-shell-does-with-your-python)):

* over 4 ms is a debug line with the module's name; more than 100 of those in a minute is the warning `slow-module`;
* an action over 50 ms is logged as a warning (`took N ms on the loop`).

Do slow work (a network call, a big file) in a thread you start, and send the result with `self.ctx.send`, which is safe from a thread. If the result must touch something that is for the loop thread only (open a Popup, say), hand a function to the loop with `self.ctx.call_soon(fn)`. A thread's exception is yours to catch: the shell does not see it. More than 16 live threads that run your file's code give the warning `many-threads`.

```python
import threading
import urllib.request

from tess_shell import Module, action


class Weather(Module):
    @action
    def refresh(self, event):
        threading.Thread(target=self.fetch, daemon=True).start()

    def fetch(self):                      # a thread of its own: it may block
        try:
            with urllib.request.urlopen("https://example.org/temperature", timeout=5) as r:
                text = r.read().decode().strip()
        except OSError as exc:
            self.ctx.log.warning(f"fetch failed: {exc}")
            return
        self.ctx.send("temperature", text)   # safe from any thread
```

For timers the shell has one shared clock: `self.ctx.on_tick("second", fn)` or `("minute", fn)` calls `fn` at the start of each second or minute, on the loop thread, and costs nothing while nobody has subscribed. There is no other timer in the context; use `threading.Timer` or a thread with a wait for anything else, and send from it.

The context also reaches D-Bus, the sound server, icons, the tray, the window list, the application index, Popups, surfaces and shortcut mode; they are in the [reference](../api/module-api.md#the-context).

## What the shell does with your Python

* **It raises in `start`, `use_added`, `use_removed` or `reload`:** that module alone is marked failed, with its name and UID in the log and the line in your file. The others keep running and its surfaces keep their last values. The shell starts it again, from the file as it then is, after 1, 2, 4, 8 and 16 seconds (never more than 60 in one wait, at most five tries); a module that fails every time stays failed until a reload, and a reload gives it five new tries.
* **An `@action`, a tick callback or a `call_soon` callback raises:** logged with the module's name, the event and the block's position; the module is **not** failed and the event is not repeated.
* **It hangs** (an action that loops, a `time.sleep` in a callback): only the module's process is affected. After 2 seconds the log has `module Tally: the callback bump has run for 2.0 s (stalled; the process is killed at 5 s)`; at 5 seconds the process is killed and the log has `module-process`, with the traceback of its threads in its standard error (the journal, under systemd). The module starts again after 1, 2, 4, 8 and 16 seconds, five tries, and a save of the file gives it five new ones. The bars keep running with the module's last values. A call in `ctx` that must answer at once (`ctx.is_popup_open`, `ctx.update_popup` and the like) raises `ShellCallTimeout`, naming the call, if the shell has not answered in 2 seconds. A hang in a module of the shell's own, which runs in the shell, is the loop stall that the shell's watchdog names, with a restart at 10 seconds under `systemd`. After three unclean starts in a row the next start is a **safe start** that does not run the Python of your modules (it names them) until you fix the file and run `tesserae-shell reload`. All of this is in [When the shell hangs or crashes](troubleshooting.md#when-the-shell-hangs-or-crashes).
* **It runs as you.** A module's Python is not isolated from your files: it can read what you can read and start what you can start; its own process does not change that. Write modules yourself or read them before you add them, and keep the folder writable by you only; the shell warns (`insecure-permissions`) when it is not. A file named in a module's layout (a `Style:`, an image) must be inside your configuration folder. The shell loads a module's `.py` by its path and does not put your folder or the module's folder on `sys.path`, so a helper file beside it is not importable by name; keep the module in one file, or read a neighbor through `Path(__file__).parent`. What you send is plain data (strings, numbers, booleans, lists and dicts); `Event.stop()` has no effect in your module; and `Debug { User_Modules_In_Process: true }` in `settings.tdl` puts your modules back in the shell's process ([the API reference](../api/module-api.md#two-kinds-of-module)). [Security](security.md) has the whole model.

Next: the [module API reference](../api/module-api.md).
