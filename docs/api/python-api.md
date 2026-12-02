# The Python API

The public Python of the shell, as its docstrings say it. This page is generated from the code, so it follows it. A module's own Python (what `ctx` offers) is in the [Module API](module-api.md); this page lists what you import.

<!-- BEGIN generated: python-api -->
## The names a module imports

`tess_shell`

### class BlockingCallError

A blocking form was used on the loop thread (or on the service thread, where it would wait
for itself).

### class Event

What an `@action` receives (Events and Actions > Python Contract): the event, where it
happened and when, the handler's named arguments and, for a click, the pointer position.

#### Event.stop(self) -> None

Keep the event from going further up the tree: the surface does not hear it (a Panel's
Escape that hides it, the keys of shortcut mode). Only while the handler runs. For an
`On_Key_Down` of a text field the key reaches the module before the field acts, and the
field acts on it whatever the module does: a stop cannot veto an edit.

### class Module

Base class of a module's Python. One instance serves every use of the module.

#### Module.on_service_found(self, name: str) -> None

A well-known name this module made a proxy for has an owner again: its properties were
read again (`on_property_changed` callbacks got them). Called on the loop thread.

#### Module.on_service_lost(self, name: str) -> None

A well-known name this module made a proxy for lost its owner (`ctx.dbus`): show the
empty state. Called on the loop thread; `available` was sent as false just before.

#### Module.reload(self) -> None

The module's TDL file changed and the Python did not; re-read `self.ctx.config`.

#### Module.start(self) -> None

Called once, after the model is built, on the loop thread. Return quickly.

#### Module.stop(self) -> None

Called on quit or before a code reload. Stop threads and close connections.

#### Module.use_added(self, use: UseRecord) -> None

A surface showing this module appeared.

#### Module.use_removed(self, use: UseRecord) -> None

A surface showing this module went away.

#### Module.validate_use(self, use: UseRecord) -> None

Raise `ValueError` with a message to reject a use's params.

### class ServiceError

A call failed. `service` is the bus name; `name` the D-Bus error name, if the service
sent one.

### class ServiceState

What the layer knows of a service. `UNAVAILABLE`: the well-known name has no owner (or
the bus is not reachable).

### class ServiceTimeout

The call did not finish within its timeout (default 5 s).

### class ServiceUnavailable

The service has no owner on the bus (`ServiceUnknown`, `NameHasNoOwner`, `NoReply`) or
the bus is not reachable. The layer has set the service's state to `UNAVAILABLE`.

### class ShellCallTimeout

A module that runs in its own process asked the shell something that answers at once in the
shell's own process (`update_popup`, `is_popup_open`, `focus`, `surface.hide`,
`apps.search`, `icons.*`) and the shell did not answer in time (2 s). The message names the
module and the call. Never raised for a module that runs in the shell. A `RuntimeError`.

### action(fn: F) -> F

Mark a method as an action: `On_Click: name` calls it with an :class:`Event`.

## The preview model

`tess_shell.preview`

### preview(config: Path, overrides: Mapping[Path, str] | None = None, outputs: Sequence[VirtualOutput] = (VirtualOutput(name='Preview-1', width=1920, height=1080, scale=1.0, description=''),), appearance: Appearance | None = None, shell: Path | str | None = None, shells: Sequence[Path | str] | None = None, measure: bool | Sequence[str] = False) -> PreviewModel

What `config` (a configuration folder) would show on `outputs`, with `overrides`
(path -> text) read instead of the files. Never raises for a configuration error: an
unreadable `settings.tdl` gives the findings and nothing else.

Which shell file: by default the main shell. `shell` names one other shell file to show
instead, `shells` several at once (a path, or the file's name as `findings` write it,
`Shells/Bar_Shell.tdl`). Every monitor, surface, popup and desktop entry carries a `shell`
tag, and the desktop area is worked out for each shell alone: the real shell runs one main
shell, so showing several is a mockup convenience. A file of surfaces made to be imported
(no `Monitor`) is shown as one Monitor on every output.

`measure`: `False` (the default) gives the sizes the files declare. `True`, or a list of
surface and Popup names, also lays those out with the shell's binder in a headless window (no
compositor, no module running; 50 to 150 ms a surface): every block of a measured surface gets
a `layout` rectangle in the surface body's own pixels, a surface the content sizes gets its
real `rect`, and `measured` says so. A surface that cannot be laid out stays as declared
and `findings` has a `preview-measure-failed` warning.

### list_shells(config: Path, overrides: Mapping[Path, str] | None = None) -> list[Json]

The shell files of `config`, for a choice of which to preview: `file` (as `findings`
write it), `name`, `main` (the one the shell runs), `surfaces_only` (a file made to be
imported: no Monitor) and `monitors` (how many Monitor blocks it has). A file that did not
read (an error) is not listed: `findings` of `preview` says why.

## The schema export

`tess_shell.schema.export`

### schema_dict() -> Json

The export as plain data (dicts, lists, strings, numbers, booleans, `None`), in a stable
order.

### schema_json() -> str

The export as JSON text: two-space indent, keys in the model's order, a newline at the end.
Two calls give the same bytes.

<!-- END generated: python-api -->
