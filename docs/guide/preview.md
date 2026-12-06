# The preview model

A tool that edits your configuration (the configuration app) can show a mockup of what the shell will give you, before you save. It does not read the files itself: the shell has a function that returns what it would show, as plain data, with the same rules it uses when it runs. The tool only draws it.

```python
from pathlib import Path
from tess_shell.preview import VirtualOutput, preview

model = preview(
    Path("~/.config/tesserae-shell").expanduser(),
    overrides={Path("~/.config/tesserae-shell/Shells/Main_Shell.tdl").expanduser(): text},
    outputs=[VirtualOutput("DP-1", 1920, 1080)],
)
data = model.to_dict()   # dicts, lists, strings, numbers, booleans and None
```

Nothing opens a window and nothing touches the compositor. The shell does not import a toolkit for this: the module is `tess_shell.preview`, and it is safe to call on every keystroke (the example takes a few tens of milliseconds; the shell's own files are read once).

## The arguments

* `config`: the configuration folder.
* `overrides`: path to text. The text an editor holds for a file is read instead of the disk's, for a file that does not exist yet as well. The disk is not touched.
* `outputs`: the outputs to preview on, each a name (what a `Monitor` selects with `Connector`), a size in logical pixels and a scale. The default is one 1920 by 1080 output.
* `appearance`: the light or dark scheme and the accent to preview with; the default follows the theme's default.

## Which shell file

By default the preview shows the main shell. `shell=` shows one other shell file instead and `shells=` several at once, each a path or the file's name as the findings write it (`"Shells/Bar_Shell.tdl"`); `list_shells(config, overrides)` lists the files to choose from: `file`, `name`, `main`, `surfaces_only` and `monitors`.

```python
from tess_shell.preview import list_shells, preview

files = list_shells(config)                                  # for a choice
only_bar = preview(config, shell="Shells/Bar_Shell.tdl")     # one file
both = preview(config, shells=["Shells/Bar_Shell.tdl", "Shells/Main_Shell.tdl"])
```

Every monitor, surface and popup has a `shell` tag (`{"name": ..., "file": ...}`) and `desktop` has one entry per shell and output: the area is worked out for each shell alone, never as a union, because the real shell runs one main shell and showing several is a mockup convenience. A file made to be imported (surface blocks and no `Monitor`) is shown as one Monitor on every output. A name that is no shell file is a `preview-shell-unknown` warning in `findings`. A Monitor that matches none of the outputs given (its `Connector`, `Description` or `Index`) has `status: "skipped: matches no output"`, shows no surface and gives a `preview-monitor-skipped` warning that names what it asks for and the outputs the preview had, so a front end can offer an output that matches. The `shells` key of the model lists every shell file and marks the ones it shows (`selected`).

A Bar is its own surface and a Frame is another, drawn only when the shell file has a `Frame` block: a shell file with a Bar and no Frame is a bar only. A surface has a `label` such as `Bar (Top_Bar)`, `Panel (Dock)` or `Frame (Ring)`.

## What you get

| Key | What it holds |
|---|---|
| `preview_version` | The version of this shape (`"1"`). A key is added without a bump; a key that is changed or removed bumps it. |
| `findings` | What `tesserae-shell check` prints: `file`, `line`, `column`, `severity`, `rule`, `message`, `hint`. |
| `outputs` | The outputs given: `name`, `width`, `height`, `scale`, `description`. |
| `appearance` | `scheme`, `density`, `theme` (a name or `null`), `stylesheets`. |
| `tokens` | The theme's tokens by dotted path: colours as `#RRGGBB`, numbers, words. |
| `shell` | `name` and `file` of the shell shown (the first one chosen), or `null` when there is none. |
| `shells` | Every shell file: `file`, `name`, `main`, `surfaces_only`, `monitors`, `selected`. |
| `monitors` | Each `Monitor` block: `name`, `index`, `connector`, `description`, the `outputs` it lands on and its `status`. |
| `surfaces` | Every Bar, Panel and Frame, one per `Monitor` and output (below). |
| `popups` | Each Popup of a `Monitor` as a static card: where it opens relative to its caller, its size and its blocks. |
| `desktop` | Per shell shown and output, the rectangle windows get after the exclusive zones of that shell's Bars and Frame: `shell`, `output`, `x`, `y`, `width`, `height`. |

A surface has `kind` (`bar`, `panel` or `frame`), `name`, `monitor`, `output`, `status`, `visible`, `layer`, `style` and `blocks`. A Bar and a Panel also have `anchor`, `size`, `margin`, `exclusive_zone` and `rect`, the body's rectangle on the output in logical pixels, worked out by the same placement the shell opens its windows from (`content_sized` says which axis the content decides: that size is a stand-in). A Frame has `thickness`, `margin`, `outer_radius`, `inner_radius`, `inner_border`, `outer_border`, its `edges` (with their blocks) and the names of the Panels melded into it.

`status` is `ok`, or `skipped: ` and the reason (a Panel attached to a Panel that the content sizes, a size of zero). A skipped surface has no placement.

## Blocks

`blocks` is the tree of what a surface holds. Each entry has a `type`:

* `block`: `kind`, `name`, `classes`, `props`, `style` and `children`. The stylesheets' rules are already in `style`.
* `module`: the call of a module: `module`, `name`, `label` (a placeholder: its `Label`, `Text` or `Format` when that is plain text, else its name), `params` (what the module declares as default, with what the call writes over it) and `children`. There is **no live data**: a clock shows no time, a tray no icons.
* Every entry also has `source`: `file`, `line`, `column` and `path`, where it is written. `path` is the entry index at each level from the file's root block, which `tess_dl`'s `Document.at(path)` takes, so a block is found exactly in its file, also inside or after an `If` or a `For`, and in a Popup, a melded Panel or a strip; the picture's click can select the block in the text with it. A `block` and a `module` also have `opens`: the names of the Panels and Popups its `Show` or `Toggle` handlers and its tooltip open.
* `if` and `for`: the condition or the list as the text written, and the blocks of the body. Which branch or how many entries is known only to the running shell.

A value is plain data: a length is a number of pixels, `auto`, `expand` and the words of a key are lower-case text, a percentage is text (`"50%"`), a colour is `#RRGGBB` or `#RRGGBBAA`, a token reference is `{"token": "color.surface", "value": "#12171D"}` and a slot (`<| ... |>`) is `{"slot": "text"}`.

## Measured sizes

By default a block has the size the file declares, and a block that sizes itself (`AUTO`) has none. `measure=True` (or a list of surface, strip and Popup names, `measure=["Top_Bar"]`) lays the named ones out with the shell's own binder in a headless window (no compositor, no module running; 50 to 150 milliseconds a surface, so call it after edits stop and not on every keystroke):

```python
model = preview(config, overrides, measure=["Top_Bar"])
bar = next(s for s in model.to_dict()["surfaces"] if s["name"] == "Top_Bar")
bar["measured"]                      # True
bar["blocks"][0]["layout"]           # {"x": 0, "y": 0, "width": 1920, "height": 32}
```

* Every block of a measured surface has `layout` (`x`, `y`, `width`, `height`) in logical pixels, origin at the top left corner of the surface's body (the surface without its transparent margin). It is one origin for every block of a surface, of a melded Panel, of an edge strip and of a Popup. A module call's `layout` is the box its blocks take.
* A surface that the content sizes (`AUTO`) gets its real `rect`; `content_sized` stays so you can tell.
* The measurement reads the `overrides` you give, not only the saved files.
* A module's blocks are what its layout says; what its Python would put in them (the clock's time) is not known, so an empty text of a module is measured with a sample (`12:34` for the Clock) and the block has `placeholder: true`; a module's `resolved` has its `texts` and `icons`. What a module that is not running gives in `resolved` for a View to draw: a sample text (a meter's `Label` while it has no value, `12:34` for the Clock), the names of its icons (the ones its layout writes, else its default icon such as `mdi:volume-high` for the Audio, else a generic one) and, for a module that draws nothing until it runs (Workspaces, Tasks), its own name as the text; `placeholder` is then `true`. A module that has several states (Battery: normal, low, critical; Run_Button: idle, asking) shows one in a measured preview: the `Visible` slots are worked out as if every value the module would send were false, so its usual state shows and `resolved` holds its texts once. A module whose layout is another module (CPU, Memory and Disk draw a `Meter_Face`) has the rectangle of the whole of it. A module with nothing to draw until it runs (Workspaces and Tasks list your desktops and windows) has a `layout` of width 0 at the place it would start.
* A module is not running, so an icon it would send is a sample circle (as its text is a sample text) and the surface is still laid out.
* A surface that cannot be laid out keeps the declared sizes and `findings` has a `preview-measure-failed` warning.

Without `measure` every `layout` is `null`. Either way a block has `density` (the level after the cascade: `default`, `compact` or `dense`), `text` (a Text's text) and `colors` (`fill` and `foreground` as `#RRGGBB`, after the theme and the stylesheets, when it has them). A Popup has `open` (`attach`, `alignment`, `gap`, `adjust`, `grab`) and, measured, the `size` of its card: place it beside the rectangle of the block that opens it. The Popup's density here is its own or the app's; the density of the block that opens it is known only at the call.

## A configuration with errors

The preview never fails on a configuration error. `findings` has everything `check` would say. The surfaces that resolve are still in the model; a file the shell cannot read at all (a syntax error in the main shell file) gives no surfaces, so a tool that wants to keep drawing while you type keeps the last good model underneath and shows the findings over it. A `settings.tdl` that does not read gives the findings and nothing else.

## What it is not

It is a structural mockup: placement, sizes, colours and what is in each slot. It does not measure content (an `AUTO` size is a flag, not a number), does not run modules, and does not draw shadows, animations or the Frame's blended joins as the shell does. The shape is also in the [schema export](../reference/schema.md) under `preview`.
