"""Check a parsed shell file against the M1 schema and type it (Validation and Errors, stage 4).

Reads the public ``tess_dl`` tree and returns the typed model: monitors, Bars and the binder's
:class:`~tess_shell.binder.model.Node` trees. Every problem is collected, one finding each, at
the position of the offending key or value.
"""

from __future__ import annotations

import dataclasses
import os
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path

import tess_dl
from tess_dl import Block, Document, Property

from tess_shell.binder import model as m
from tess_shell.binder.convert import LOGIN_SHELL_NAME, login_shell
from tess_shell.config.confine import PathOutsideConfig
from tess_shell.schema import blocks
from tess_shell.schema.findings import Finding, Severity, nearest
from tess_shell.schema.imports import ImportBroken, ImportedShell, ImportMissing, ShellImporter
from tess_shell.schema.model import (
    PARAM_TYPES,
    VALUE_TYPES,
    BarDef,
    ClassDef,
    EdgeDef,
    FrameBorder,
    FrameDef,
    IconSource,
    Manifest,
    ModuleDef,
    MonitorDef,
    PanelDef,
    ParamDecl,
    PeekDef,
    PopupDef,
    ShellDef,
    StyleDef,
    ValueDecl,
    surface_names,
    use_names,
)
from tess_shell.schema.ranges import percent_range, scoped
from tess_shell.schema.style import apply_style
from tess_shell.schema.tree import position
from tess_shell.schema.values import (
    ValueProblem,
    coerce,
    named_shadows,
    named_sides,
    token_ref,
)

_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp")


def _absolute(text: str) -> str:
    return os.path.abspath(os.path.expanduser(text))


_SURFACES = ("Bar", "Frame", "Panel", "Popup")
_NOT_BUILT = "not built in M1"


class _Ctx:
    def __init__(
        self,
        file: str,
        read_text: Callable[[str], str],
        modules: Mapping[str, ModuleDef] | None = None,
        import_module: Callable[[str], str | None] | None = None,
        load_style: Callable[[str], StyleDef | None] | None = None,
        icons: IconSource | None = None,
        resolve_path: Callable[[str], str] | None = None,
        import_shell: ShellImporter | None = None,
        path: Path | None = None,
    ) -> None:
        self.load_style = load_style
        self.icons = icons
        # a path written in this file (an image's ``Source``, a ``path`` param) as an absolute one
        self.resolve_path = resolve_path or _absolute
        self.file = file
        self.read_text = read_text
        self.modules: Mapping[str, ModuleDef] = modules or {}
        # the call name of the module file an ``Import:`` names (a path relative to this file)
        self.import_module = import_module
        self.findings: list[Finding] = []
        self.in_module = False  # a module's layout: a bare action name is one of its @actions
        self.in_popup = False  # the blocks of a Popup: Close closes the Popup that holds them
        self.names: dict[str, m.Origin] = {}
        self.selectors: dict[tuple[str, str], m.Origin] = {}
        self.parts: dict[str, m.Origin] = {}  # a module's ``Part:`` names, where each was written
        # the shell files an ``Import:`` reads, and the file this context reads: ``path`` is its
        # absolute path (``None``: no imports can be followed), ``chain`` the files that import
        # one another down to it (name and identity, the first is the file read by ``read_shell``)
        self.import_shell = import_shell
        self.path = path
        self.chain: tuple[tuple[Path, str], ...] = ()
        self.imported: dict[Path, m.Origin] = {}  # identity of each imported file -> its Import
        self.follow_imports = True

    def for_import(self, imported: ImportedShell) -> _Ctx:
        """The context for reading ``imported``: its own file name and paths, the findings, the
        names (unique across the shell) and the imports seen so far shared with this one."""
        sub = _Ctx(
            imported.name,
            imported.read_text,
            self.modules,
            imported.import_module,
            self.load_style,
            self.icons,
            imported.resolve_path,
            self.import_shell,
            imported.path,
        )
        sub.findings = self.findings
        sub.names = self.names
        sub.imported = self.imported
        sub.chain = (*self.chain, (imported.identity, imported.name))
        return sub

    def origin(self, o: tess_dl.Origin | None) -> m.Origin:
        line, column = position(o)
        return m.Origin(self.file, line, column)

    def add(
        self,
        o: tess_dl.Origin | m.Origin | None,
        rule: str,
        message: str,
        hint: str = "",
        severity: Severity = "error",
    ) -> None:
        if isinstance(o, m.Origin):
            line, column = o.line, o.column
        else:
            line, column = position(o)
        self.findings.append(Finding(self.file, line, column, severity, rule, message, hint))

    def problem(self, o: tess_dl.Origin | None, key: str, exc: ValueProblem) -> None:
        self.add(o, exc.rule, f"{key}: {exc.message}", exc.hint)

    def outside(self, o: tess_dl.Origin | None, exc: PathOutsideConfig) -> None:
        """A path this file wrote leaves the configured directories (Security Model)."""
        self.add(o, "path-outside-config", str(exc), PathOutsideConfig.HINT)

    def name(self, prop: Property) -> str | None:
        value = prop.value
        text = value.text if isinstance(value, tess_dl.Word) else None
        if text is None or not _NAME.match(text):
            self.add(
                prop.value_origin,
                "bad-name",
                f"Name must be letters, digits and _, starting with a letter: {prop.value!r}",
                "write a name such as Top_Bar",
            )
            return None
        here = self.origin(prop.key_origin)
        if text in self.names:
            self.add(
                prop.value_origin,
                "name-duplicate",
                f"the name {text} is used twice, first at {self.names[text]}",
                "a Name is unique across the shell",
            )
        else:
            self.names[text] = here
        return text

    def part(self, prop: Property) -> str | None:
        """``Part: track``: the name a stylesheet addresses as ``Slider::track``. It belongs to a
        module's layout and is unique in the module."""
        value = prop.value
        text = value.text if isinstance(value, tess_dl.Word) else None
        if not self.in_module:
            self.add(
                prop.key_origin,
                "part-outside-module",
                "Part names a part of a module, and this block is not in a module's layout",
                "a stylesheet addresses a part as Module::part; write it in a module file",
            )
            return None
        if text is None or not _NAME.match(text):
            self.add(
                prop.value_origin,
                "bad-name",
                f"Part must be letters, digits and _, starting with a letter: {prop.value!r}",
                "write a name such as track",
            )
            return None
        here = self.origin(prop.key_origin)
        if text in self.parts:
            self.add(
                prop.value_origin,
                "part-duplicate",
                f"the part {text} is declared twice, first at {self.parts[text]}",
                "a part names one block of the module",
            )
            return None
        self.parts[text] = here
        return text

    def name_ref(self, prop: Property) -> str | None:
        """A reference to a surface's ``Name`` (``Attach_To: Top_Bar``)."""
        value = prop.value
        text = value.text if isinstance(value, tess_dl.Word) else None
        if text is None or not _NAME.match(text):
            self.add(
                prop.value_origin,
                "bad-name",
                f"{prop.key} is the Name of a surface: letters, digits and _",
                f"write {prop.key}: Top_Bar",
            )
            return None
        return text

    def unknown(
        self, origin: tess_dl.Origin | None, key: str, allowed: list[str], what: str
    ) -> None:
        close = nearest(key, allowed)
        hint = (
            f"did you mean {', '.join(close)}?"
            if close
            else f"allowed: {', '.join(sorted(allowed))}"
        )
        self.add(origin, "unknown-key", f"unknown {what} {key}", hint)

    def not_built(
        self, origin: tess_dl.Origin | None, what: str, severity: Severity = "error"
    ) -> None:
        self.add(origin, "not-built", f"{what} is {_NOT_BUILT}", "", severity)


def _choices(block: str, key: str) -> tuple[str, ...]:
    return blocks.CHOICES.get((block, key)) or blocks.CHOICES.get(("*", key)) or ()


def slot_value(ctx: _Ctx, prop: Property) -> m.SlotValue | None:
    """A value written with ``<| |>`` slots, or ``None`` for a plain value."""
    value = prop.value
    parts: list[str | m.SlotPart] = []
    if isinstance(value, tess_dl.Slot):
        parts.append(m.SlotPart(value.text, origin=ctx.origin(value.text_origin)))
    elif isinstance(value, tess_dl.Template):
        for part in value.parts:
            if isinstance(part, str):
                parts.append(part)
            else:
                parts.append(m.SlotPart(part.text, origin=ctx.origin(part.text_origin)))
    else:
        return None
    return m.SlotValue(tuple(parts), origin=ctx.origin(prop.key_origin))


def _icon(ctx: _Ctx, prop: Property, slot: m.SlotValue | None) -> m.Value | None:
    """``Icon: "mdi:account"``: the name becomes an SVG document read from the icon sets."""
    if slot is not None:  # a name the module sends: the model looks it up when it is evaluated
        return slot
    value = prop.value
    name = value.value if isinstance(value, tess_dl.String) else getattr(value, "text", None)
    if not isinstance(name, str) or not name:
        ctx.add(prop.value_origin, "bad-value", "Icon is an icon name", 'write Icon: "mdi:account"')
        return None
    found = ctx.icons.lookup(name) if ctx.icons is not None else None
    if found is None:
        close = ctx.icons.nearest(name) if ctx.icons is not None else []
        hint = (
            f"did you mean {', '.join(close)}?"
            if close
            else "icon sets are JSON files in the Icons folder of the config directory"
        )
        ctx.add(prop.value_origin, "icon-not-found", f"no icon named {name}", hint)
        return None
    return m.Text(found, origin=ctx.origin(prop.key_origin))


def _image(ctx: _Ctx, prop: Property, slot: m.SlotValue | None) -> m.Value | None:
    """``Source: cover.png``: the path of an image file, written relative to this file and kept
    absolute. A slot gives a path as it is (a module sends absolute ones). The file is read when
    the Bitmap is built; one that is missing here is a warning, since it may exist by then."""
    if slot is not None:
        return slot
    value = prop.value
    name = value.value if isinstance(value, tess_dl.String) else getattr(value, "text", None)
    if not isinstance(name, str) or not name:
        ctx.add(prop.value_origin, "bad-value", f"{prop.key} is the path of an image file", "")
        return None
    try:
        path = ctx.resolve_path(name)
    except PathOutsideConfig as exc:
        ctx.outside(prop.value_origin, exc)
        return None
    if not os.path.isfile(path):
        ctx.add(
            prop.value_origin,
            "image-not-found",
            f"no image file at {path}",
            "the path is relative to this file; the Bitmap shows the error image",
            "warning",
        )
    return m.Text(path, origin=ctx.origin(prop.key_origin))


def _typed(
    ctx: _Ctx, block: str, prop: Property, kind: str, read_text: bool = False, key: str = ""
) -> m.Value | None:
    slot = slot_value(ctx, prop)
    if kind == "icon":
        return _icon(ctx, prop, slot)
    if kind == "image":
        return _image(ctx, prop, slot)
    if slot is not None:
        return slot  # a slot of an SVG's Source gives the document, not a file name
    try:
        if not read_text:
            ref = token_ref(
                prop.value, kind, _choices(block, prop.key), ctx.origin(prop.key_origin)
            )
            if ref is not None:
                return ref
        return coerce(
            kind,
            prop.value,
            ctx.origin(prop.key_origin),
            _choices(block, prop.key),
            ctx.read_text if read_text else None,
            key or prop.key,
        )
    except ValueProblem as exc:
        ctx.problem(prop.value_origin, prop.key, exc)
        return None


def _scalar_block_keys(
    ctx: _Ctx, block: Block, table: Mapping[str, str], what: str
) -> dict[str, m.Value]:
    """The keys of an inline ``Style { }``; ``Border { Width, Color }`` is flattened (D78)."""
    out: dict[str, m.Value] = {}
    for entry in block.entries:
        if isinstance(entry, Property):
            kind = table.get(entry.key)
            if kind is None:
                ctx.unknown(entry.key_origin, entry.key, list(table), f"{what} key")
                continue
            value = _typed(ctx, what, entry, kind)
            if value is not None:
                out[entry.key] = value
        elif isinstance(entry, Block):
            if entry.type == "Border":
                for sub in entry.entries:
                    if isinstance(sub, Property) and sub.key in ("Width", "Color"):
                        flat = f"Border_{sub.key}"
                        if flat not in table:
                            ctx.unknown(sub.key_origin, flat, list(table), f"{what} key")
                            continue
                        value = _typed(ctx, what, sub, table[flat], key=flat)
                        if value is not None:
                            out[flat] = value
                    elif isinstance(sub, Property):
                        ctx.unknown(sub.key_origin, sub.key, ["Width", "Color"], "Border key")
            elif entry.type in table and table[entry.type] in ("sides", "bleed"):
                try:
                    out[entry.type] = named_sides(entry, ctx.origin(entry.origin), entry.type)
                except ValueProblem as exc:
                    ctx.problem(entry.origin, entry.type, exc)
            elif entry.type in table and table[entry.type] == "shadows":
                try:
                    out[entry.type] = named_shadows(entry, ctx.origin(entry.origin))
                except ValueProblem as exc:
                    ctx.problem(entry.origin, entry.type, exc)
            else:
                ctx.unknown(entry.origin, entry.type, list(table), f"{what} key")
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    return out


def _part(ctx: _Ctx, slot: tess_dl.Slot) -> m.SlotPart:
    return m.SlotPart(slot.text, origin=ctx.origin(slot.text_origin))


def _body(ctx: _Ctx, entries: tuple[tess_dl.Entry, ...]) -> tuple[Child, ...]:
    """The blocks of an ``If`` or ``For`` body, module calls included: a call in an ``If`` is a use
    that lives as long as the layout around it, a call in a ``For`` is one use for each entry
    (Module File > Using a Module in a Structure)."""
    out: list[Child] = []
    for entry in entries:
        if isinstance(entry, Block):
            node = _block(ctx, entry)
            if node is not None:
                out.append(node)
        elif isinstance(entry, tess_dl.If):
            out.append(_if(ctx, entry))
        elif isinstance(entry, tess_dl.For):
            out.append(_for(ctx, entry))
        elif isinstance(entry, Property):
            what = "Import" if entry.key == "Import" else f"the key {entry.key}"
            ctx.not_built(entry.key_origin, f"{what} inside If or For")
    return tuple(out)


def _if(ctx: _Ctx, entry: tess_dl.If) -> m.IfNode:
    return m.IfNode(
        condition=_part(ctx, entry.condition),
        body=_body(ctx, entry.body),
        else_body=None if entry.else_body is None else _body(ctx, entry.else_body),
        origin=ctx.origin(entry.origin),
    )


def _for(ctx: _Ctx, entry: tess_dl.For) -> m.ForNode:
    body = _body(ctx, entry.body)
    heads = [
        n.kind if isinstance(n, m.Node) else n.module
        for n in body
        if isinstance(n, m.Node | m.UseNode)
    ]
    head = heads[0] if heads else "For"
    for variable in entry.variables:
        if not _NAME.match(variable):
            ctx.add(
                entry.origin,
                "bad-name",
                f"the loop variable {variable!r} must be letters, digits and _",
                "write For item In <| items |> Key <| item.id |>",
            )
    return m.ForNode(
        variables=entry.variables,
        items=_part(ctx, entry.items),
        key=_part(ctx, entry.key),
        name=head,
        body=body,
        origin=ctx.origin(entry.origin),
    )


def _imports(ctx: _Ctx, entry: Property) -> list[Child]:
    """``Import: Clock_Module.tdl`` or a list of them: each embeds that module, called with its
    defaults, at this position (Module File > Using a Module)."""
    value = entry.value
    items = list(value.items) if isinstance(value, tess_dl.List) else [value]
    out: list[Child] = []
    for item in items:
        text = item.value if isinstance(item, tess_dl.String) else getattr(item, "text", None)
        if not isinstance(text, str):
            ctx.add(entry.value_origin, "bad-value", "Import names a file", "write a file name")
            continue
        if text.endswith("_Shell.tdl"):
            ctx.add(
                item.origin or entry.value_origin,
                "import-misplaced",
                f"Import: {text} is a shell file, and a surface's Children import modules",
                "import a shell file in a Monitor's Children: Monitor { Children { Import: ... } }",
            )
            continue
        try:
            found = ctx.import_module(text) if ctx.import_module is not None else None
        except PathOutsideConfig as exc:
            ctx.outside(item.origin or entry.value_origin, exc)
            continue
        if found is None:
            ctx.add(
                item.origin or entry.value_origin,
                "import-not-found",
                f"Import: {text} is not a module file",
                "a path is relative to this file and names a _Module.tdl",
            )
            continue
        out.append(m.UseNode(found, origin=ctx.origin(entry.key_origin)))
    return out


def _children(
    ctx: _Ctx, holder: Block, child_types: Callable[[Block], Child | None]
) -> list[Child]:
    out: list[Child] = []
    for entry in holder.entries:
        if isinstance(entry, Block):
            node = child_types(entry)
            if node is not None:
                out.append(node)
        elif isinstance(entry, Property) and entry.key == "Import":
            out.extend(_imports(ctx, entry))
        elif isinstance(entry, Property):
            ctx.add(
                entry.key_origin,
                "unknown-key",
                f"Children holds blocks, not the key {entry.key}",
                "write a block such as FlexBox { }",
            )
        elif isinstance(entry, tess_dl.If):
            out.append(_if(ctx, entry))
        elif isinstance(entry, tess_dl.For):
            out.append(_for(ctx, entry))
    return out


Child = m.Node | m.UseNode | m.IfNode | m.ForNode

_PARAM_KINDS = {
    "string": "text",
    "number": "number",
    "boolean": "bool",
    "path": "text",
    "icon": "text",
}
_FALLBACK_ICON = "mdi:image-broken-variant"


def _param_value(ctx: _Ctx, module: str, decl: ParamDecl, entry: Property) -> m.Value | None:
    """The value a call gives a param. A ``<| |>`` slot is kept (the model evaluates it in the scope
    of the place that wrote the call); a ``path`` becomes absolute; an ``icon`` becomes the SVG
    document of the named icon or file, or the absolute path of a bitmap file."""
    slot = slot_value(ctx, entry)
    if slot is not None:
        return slot  # an icon param's slot gives a name: the model looks it up when it is evaluated
    origin = ctx.origin(entry.key_origin)
    try:
        value = coerce(_PARAM_KINDS[decl.type], entry.value, origin)
    except ValueProblem as exc:
        ctx.problem(entry.value_origin, entry.key, exc)
        return None
    try:
        if decl.type == "path" and isinstance(value, m.Text) and value.value:
            return m.Text(ctx.resolve_path(value.value), origin=origin)
        if decl.type == "icon" and isinstance(value, m.Text) and value.value:
            return _icon_param(ctx, entry, value.value, origin)
    except PathOutsideConfig as exc:
        ctx.outside(entry.value_origin, exc)
        return None
    return value


def _icon_param(ctx: _Ctx, entry: Property, name: str, origin: m.Origin) -> m.Value | None:
    """An icon param: ``Icon: "mdi:home"``, ``Icon: logo.svg`` or ``Icon: logo.png``. A name that no
    icon set has is a warning, and the call shows the ``image-broken-variant`` icon (Standard
    Modules > Icon, Failure)."""
    lower = name.lower()
    if name.startswith("#"):  # a color: the Placeholder of an Image is a color or an icon
        return m.Text(name, origin=origin)
    if lower.endswith(".svg"):
        try:
            return m.Text(ctx.read_text(name), origin=origin)
        except OSError as exc:
            ctx.add(
                entry.value_origin,
                "bad-value",
                f"cannot read '{name}': {exc.strerror}",
                "the path is relative to this file",
            )
            return None
    if lower.endswith(IMAGE_SUFFIXES):
        return m.Text(ctx.resolve_path(name), origin=origin)
    found = ctx.icons.lookup(name) if ctx.icons is not None else None
    if found is None:
        close = ctx.icons.nearest(name) if ctx.icons is not None else []
        ctx.add(
            entry.value_origin,
            "icon-not-found",
            f"no icon named {name}",
            f"did you mean {', '.join(close)}?" if close else "the call shows a broken-image icon",
            "warning",
        )
        found = ctx.icons.lookup(_FALLBACK_ICON) if ctx.icons is not None else None
    return m.Text(found or "", origin=origin)


def _content(ctx: _Ctx, block: Block) -> m.Node | None:
    """``Content { }`` in a module's layout: where the blocks written in ``Children { }`` on a
    call of the module go (Standard Modules > Expander)."""
    if not ctx.in_module:
        ctx.add(
            block.origin,
            "content-outside-module",
            "Content marks where a module puts the Children written on its call, and this block is "
            "not in a module's layout",
            "write it in a module file",
        )
        return None
    if block.entries:
        ctx.add(block.origin, "bad-key", "Content takes no keys and no blocks", "write Content { }")
    return m.Node(m.CONTENT, origin=ctx.origin(block.origin))


def _use(ctx: _Ctx, block: Block) -> m.UseNode | None:
    """A call of a module: the head is its name, the keys are its params (Module File)."""
    module = ctx.modules[block.type]
    name: str | None = None
    params: dict[str, m.Value] = {}
    common: dict[str, m.Value] = {}
    handlers: dict[str, m.Handler] = {}
    children: list[Child] = []
    tooltip: m.TooltipRef | None = None
    classes: list[str] = []
    for entry in block.entries:
        if isinstance(entry, Property):
            key = entry.key
            if key == "Name":
                name = ctx.name(entry)
            elif key == "Tooltip":
                tooltip = _tooltip_name(ctx, entry, f"a use of {module.name}")
                if tooltip is not None and tooltip.description is not None:
                    common["Description"] = tooltip.description
            elif key.startswith("On_"):
                # the module's root block raises it; the model checks that it can (the layout is
                # not read yet when a call is, so the module's root block is not known here)
                if key.removeprefix("On_") in module.events:  # an event the module declares
                    handler = _action_handler(ctx, key, entry.key_origin, entry.value)
                else:
                    handler = _handler(ctx, "", key, entry.key_origin, entry.value)
                if handler is not None:
                    handlers[key] = handler
            elif key == "Class":
                classes.extend(_class_names(ctx, entry))
            elif key == "Style":
                ctx.not_built(entry.key_origin, "Style on a module call")
            elif key in module.params:
                value = _param_value(ctx, module.name, module.params[key], entry)
                if value is not None:
                    params[key] = value
            elif key in blocks.COMMON and key not in blocks.A11Y_STATE:
                # a common block key the module does not declare: its root block takes it
                typed = _typed(ctx, module.name, entry, blocks.COMMON[key])
                if typed is not None:
                    common[key] = typed
            else:
                common_keys = (k for k in blocks.COMMON if k not in blocks.A11Y_STATE)
                allowed = ["Name", *module.params, *common_keys]
                ctx.unknown(entry.key_origin, key, allowed, f"param of {module.name}")
        elif isinstance(entry, Block) and entry.type == "Tooltip":
            tooltip = _tooltip_block(ctx, entry)
            if tooltip is not None and tooltip.description is not None:
                common["Description"] = tooltip.description
        elif isinstance(entry, Block) and entry.type == "Children":
            children = _children(ctx, entry, lambda b: _block(ctx, b))
        elif isinstance(entry, Block) and entry.type.startswith("On_"):
            if entry.type.removeprefix("On_") in module.events:
                handler = _action_handler(ctx, entry.type, entry.origin, entry)
            else:
                handler = _handler(ctx, "", entry.type, entry.origin, entry)
            if handler is not None:
                handlers[entry.type] = handler
        elif isinstance(entry, Block):
            ctx.unknown(entry.origin, entry.type, ["Name", *module.params], f"key of {module.name}")
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    for decl in module.params.values():
        if decl.name not in params and decl.default is None:
            ctx.add(
                block.origin,
                "missing-key",
                f"{module.name} needs the param {decl.name}",
                f"write {decl.name}: ...",
            )
    return m.UseNode(
        module.name,
        name=name,
        params=params,
        tooltip=tooltip,
        handlers=handlers,
        common=common,
        classes=tuple(classes),
        children=tuple(children),
        origin=ctx.origin(block.origin),
    )


def _login_shell(ctx: _Ctx, prop: Property) -> bool:
    """A Terminal's ``Shell`` selects the user's login shell and nothing else: a string that is
    ``"$SHELL"`` or the login shell's own path, never a slot (a slot could name another program).
    Anything else is an error naming the key, and the terminal is not given a program."""
    if isinstance(prop.value, tess_dl.String) and prop.value.value in (
        LOGIN_SHELL_NAME,
        login_shell(),
    ):
        return True
    ctx.add(
        prop.value_origin,
        "bad-value",
        'Shell selects the login shell only: write Shell: "$SHELL" (a Terminal never runs '
        "another program)",
        'write Shell: "$SHELL", or leave Shell out',
    )
    return False


def _block(ctx: _Ctx, block: Block) -> Child | None:
    if block.type == m.CONTENT:
        return _content(ctx, block)
    row = blocks.BLOCKS.get(block.type)
    if row is None and block.type in ctx.modules:
        return _use(ctx, block)
    if row is None:
        ctx.unknown(block.origin, block.type, [*blocks.BLOCKS, *ctx.modules], "block")
        return None
    prop_keys, style_keys = row
    allowed = [*prop_keys, *style_keys, "Name", "Part", "Style", "Children"]
    name: str | None = None
    part: str | None = None
    props: dict[str, m.Value] = {}
    style: dict[str, m.Value] = {}
    style_at: dict[str, tess_dl.Origin | None] = {}
    prop_at: dict[str, tess_dl.Origin | None] = {}
    classes: list[str] = []
    handlers: dict[str, m.Handler] = {}
    children: list[Child] = []
    tooltip: m.TooltipRef | None = None
    described: m.Value | None = None  # a string Tooltip is also the accessible description
    for entry in block.entries:
        if isinstance(entry, Property):
            key = entry.key
            if key == "Name":
                name = ctx.name(entry)
            elif key == "Part":
                part = ctx.part(entry)
            elif key == "Style":
                ctx.not_built(entry.key_origin, "a Style file on a block (a module has one)")
            elif key == "Class":
                classes.extend(_class_names(ctx, entry))
            elif key.startswith("On_"):
                handler = _handler(ctx, block.type, key, entry.key_origin, entry.value)
                if handler is not None:
                    handlers[key] = handler
            elif key == "Tooltip":
                tooltip = _tooltip_name(ctx, entry, f"a {block.type}", block.type)
                if tooltip is not None and tooltip.description is not None:
                    described = tooltip.description
            elif key in prop_keys or key in style_keys:
                if block.type == m.FIELD and not _field_key(ctx, entry):
                    continue
                if key in blocks.A11Y_STATE and not ctx.in_module:
                    ctx.add(
                        entry.key_origin,
                        "state-by-module",
                        f"{key} is accessibility state, set by the module that has it, not "
                        "written in a shell file",
                        "write it in a module's layout",
                    )
                    continue
                kind = prop_keys.get(key) or style_keys[key]
                value = _typed(ctx, block.type, entry, kind, read_text=kind == "svg_source")
                if block.type == "Terminal" and key == "Shell":
                    if not _login_shell(ctx, entry):
                        continue
                    # whichever spelling was written, the terminal is given the login shell's path
                    value = m.Text(login_shell(), origin=ctx.origin(entry.key_origin))
                if value is not None:
                    props[key] = value
                    prop_at[key] = entry.key_origin
            else:
                ctx.unknown(entry.key_origin, key, allowed, f"key in {block.type}")
        elif isinstance(entry, Block):
            if entry.type.startswith("On_"):
                handler = _handler(ctx, block.type, entry.type, entry.origin, entry)
                if handler is not None:
                    handlers[entry.type] = handler
            elif entry.type == "Tooltip":
                tooltip = _tooltip_block(ctx, entry, block.type)
                if tooltip is not None and tooltip.description is not None:
                    described = tooltip.description
            elif entry.type == "Style":
                for k, v in _scalar_block_keys(ctx, entry, style_keys, block.type).items():
                    style[k] = v
                for sub in entry.entries:
                    if isinstance(sub, Property):
                        style_at[sub.key] = sub.key_origin
            elif entry.type == "Children":
                if block.type not in ("Box", "FlexBox", "ScrollBox"):
                    ctx.add(entry.origin, "bad-children", f"{block.type} cannot have children", "")
                else:
                    children = _children(ctx, entry, lambda b: _block(ctx, b))
            elif entry.type in ("Padding", "Margin") and entry.type in prop_keys:
                try:
                    props[entry.type] = named_sides(entry, ctx.origin(entry.origin), entry.type)
                    prop_at[entry.type] = entry.origin
                except ValueProblem as exc:
                    ctx.problem(entry.origin, entry.type, exc)
            elif entry.type == "Shadows" and "Shadows" in {**prop_keys, **style_keys}:
                try:
                    props["Shadows"] = named_shadows(entry, ctx.origin(entry.origin))
                    prop_at["Shadows"] = entry.origin
                except ValueProblem as exc:
                    ctx.problem(entry.origin, "Shadows", exc)
            elif entry.type == "Border" and "Border_Width" in {**prop_keys, **style_keys}:
                flat = _scalar_block_keys(
                    ctx, tess_dl.Block("Style", (entry,)), style_keys, block.type
                )
                props.update(flat)
            else:
                ctx.unknown(entry.origin, entry.type, allowed, f"block in {block.type}")
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    written = {e.key for e in block.entries if isinstance(e, Property)}
    for need in blocks.REQUIRED.get(block.type, ()):
        options = (need,) if isinstance(need, str) else need
        if not any(k in props or k in written for k in options):
            wanted = " or ".join(options)
            ctx.add(
                block.origin,
                "missing-key",
                f"{block.type} needs {wanted}",
                f"write {options[0]}: ...",
            )
    if block.type == m.FIELD:
        _field_checks(ctx, props, style, prop_at, style_at, handlers)
    if block.type == "SVG" and "Source" in written and "Icon" in written:
        ctx.add(block.origin, "bad-key", "an SVG has a Source or an Icon, not both", "keep one")
    if described is not None and "Description" not in props and "Description" in prop_keys:
        props["Description"] = described
    if "Shadows" in props and "Elevation" in props:
        ctx.add(
            prop_at.get("Elevation"),
            "shadow-both",
            f"Elevation and Shadows are both written ({ctx.origin(prop_at.get('Shadows'))}); "
            "Shadows wins",
            "keep one of the two",
            "warning",
        )
        del props["Elevation"]
    for key in props.keys() & style.keys():
        ctx.add(
            style_at.get(key),
            "style-duplicate",
            f"{key} is written both in the block ({ctx.origin(prop_at.get(key))}) and in its Style",
            "keep one of the two",
        )
    return m.Node(
        block.type,
        name=name,
        props=props,
        style=style,
        children=tuple(children),
        classes=tuple(classes),
        handlers=handlers,
        tooltip=tooltip,
        part=part,
        origin=ctx.origin(block.origin),
    )


def _field_key(ctx: _Ctx, entry: Property) -> bool:
    """A key of a TextField that the general reader would take but the field cannot: ``Wrap:
    CHAR`` (character wrapping comes later) and a slot in ``Multiline`` (the form is fixed when
    the field is built). False: the key is reported and left out."""
    if entry.key == "Wrap" and isinstance(entry.value, tess_dl.Word) and entry.value.text == "CHAR":
        ctx.not_built(entry.value_origin, "Wrap: CHAR (character wrapping; WORD, NONE are built)")
        return False
    if entry.key == "Multiline" and slot_value(ctx, entry) is not None:
        ctx.add(
            entry.value_origin,
            "bad-value",
            "Multiline cannot hold a slot: it is fixed when the field is built",
            "write true or false",
        )
        return False
    return True


def _field_checks(
    ctx: _Ctx,
    props: Mapping[str, m.Value],
    style: Mapping[str, m.Value],
    prop_at: Mapping[str, tess_dl.Origin | None],
    style_at: Mapping[str, tess_dl.Origin | None],
    handlers: dict[str, m.Handler],
) -> None:
    """A key that means nothing to the form of the field is a warning and has no effect:
    ``Wrap`` and ``Lines`` are for a multi-line field, ``Overflow`` and ``Password`` for a
    single-line one, and Enter in a multi-line field is a new line, so ``On_Submit`` never fires
    (TextField, tre ``wrap`` and ``overflow``)."""
    multi = props.get("Multiline")
    multiline = isinstance(multi, m.Bool) and multi.value
    if multiline:
        form, other = "multi-line", ("Overflow", "Password")
        hint = "Overflow and Password are for a single-line field; the key is left out"
    else:
        form, other = "single-line", ("Wrap", "Lines")
        hint = "Wrap and Lines are for a multi-line field (Multiline: true); the key is left out"
    for key in other:
        if key in props or key in style:
            at = prop_at.get(key) or style_at.get(key)
            message = f"{key} does nothing on a {form} TextField"
            ctx.add(at, "key-not-applied", message, hint, "warning")
    if multiline and "On_Submit" in handlers:
        h = handlers["On_Submit"]
        ctx.add(
            h.origin,
            "key-not-applied",
            "On_Submit does nothing on a multi-line TextField: Enter inserts a new line",
            "use On_Changed; it is left out",
            "warning",
        )
        del handlers["On_Submit"]


def _handler(
    ctx: _Ctx,
    block: str,
    key: str,
    origin: tess_dl.Origin | None,
    value: tess_dl.Value | Block,
) -> m.Handler | None:
    """An ``On_<Event>`` value: a bare action name, or a block ``{ Action: name, arg: value }``
    (Events and Actions > A Handler). An unknown event, an event this block cannot raise, a
    built-in action that is not built yet, and (in a shell file) any other name are errors."""
    if key not in blocks.EVENT_KEYS:
        ctx.unknown(origin, key, list(blocks.EVENT_KEYS), "event key")
        return None
    if block and key not in blocks.BLOCK_EVENTS.get(block, ()):
        raised = ", ".join(blocks.BLOCK_EVENTS.get(block, ()))
        hint = f"it raises: {raised}" if raised else f"put {key} on the FlexBox or Box around it"
        ctx.add(origin, "event-not-raised", f"a {block} does not raise {key}", hint)
        return None
    if key in blocks.CONTROL_EVENTS and block in blocks.CONTROL_KINDS:
        if not ctx.in_module:
            ctx.add(
                origin,
                "event-not-raised",
                f"a {block} does not raise {key}: only a module that is a control does",
                "put On_Changed on the call of a Toggle, Checkbox, Slider or List"
                if key == "On_Changed"
                else "put On_Released on the call of a Slider",
            )
            return None
    return _action_handler(ctx, key, origin, value)


def _action_handler(
    ctx: _Ctx,
    key: str,
    origin: tess_dl.Origin | None,
    value: tess_dl.Value | Block,
    skip: tuple[str, ...] = (),
) -> m.Handler | None:
    """The action a handler value names, with its arguments: the part of :func:`_handler` that is
    the same wherever the handler is written (``skip`` are keys of the block that are not
    arguments, such as a shortcut's ``Keys``)."""
    args: dict[str, object] = {}
    slots: dict[str, m.SlotValue] = {}
    if isinstance(value, Block):
        action_prop = next(
            (e for e in value.entries if isinstance(e, Property) and e.key == "Action"), None
        )
        if action_prop is None:
            ctx.add(
                value.origin,
                "missing-key",
                f"{key} needs an Action",
                f"write {key} {{ Action: name }}",
            )
            return None
        action_value, at = action_prop.value, action_prop.value_origin
        is_run = isinstance(action_value, tess_dl.Word) and action_value.text == "Run"
        for e in value.entries:
            if isinstance(e, Block):
                if e.type == "Data":
                    if not _data_block(ctx, e, args, slots):
                        return None
                    continue
                ctx.add(
                    e.origin,
                    "bad-value",
                    f"{e.type}: an argument is written Name: value, not as a block",
                    "",
                )
                return None
            if not isinstance(e, Property) or e.key == "Action" or e.key in skip:
                continue
            slot = slot_value(ctx, e)
            if slot is not None:
                slots[e.key] = slot
                continue
            plain = _plain(e.value, words=is_run and e.key == "Command")
            if plain is None:
                ctx.add(
                    e.value_origin,
                    "bad-value",
                    f"{e.key}: an argument is a string, a number, true or false, or a <| |> slot",
                    "",
                )
                return None
            args[e.key] = plain
    else:
        action_value, at = value, origin
    name = action_value.text if isinstance(action_value, tess_dl.Word) else None
    if name is None or not _NAME.match(name):
        ctx.add(
            at,
            "bad-name",
            f"{key} names an action: letters, digits and _",
            f"write {key}: Open_Launcher",
        )
        return None
    if any(k.startswith(DATA) for k in (*args, *slots)) and name not in ("Show", "Toggle"):
        ctx.add(
            at,
            "bad-value",
            f"Data is the data a Popup gets as caller.data: it belongs on Show or Toggle, "
            f"not on {name}",
            "",
        )
        return None
    if name in blocks.BUILTIN_ACTIONS:
        if name not in blocks.BUILTIN_BUILT:
            ctx.not_built(at, f"the built-in action {name}")
            return None
        if name == "Call":
            return _call(ctx, key, args, slots, at, origin)
        if any(not k.startswith(DATA) for k in slots):
            ctx.add(
                at,
                "bad-value",
                f"{name} takes literal arguments: a <| |> slot is for the arguments of Call "
                "and of a module's own action (and for the Data of Show and Toggle)",
                "",
            )
            return None
        if name == "Close":
            return _close(ctx, key, args, at, origin)
        if name == "Run":
            return _run(ctx, key, args, at, origin)
        target = args.get("Target")
        if not isinstance(target, str):
            ctx.add(
                at,
                "missing-key",
                f"the action {name} needs a Target, the Name of a Panel",
                f"write {key} {{ Action: {name}, Target: Launcher }}",
            )
            return None
        return m.Handler(name, args, builtin=True, slots=slots, origin=ctx.origin(origin))
    if not ctx.in_module:
        ctx.add(
            at,
            "unknown-action",
            f"{key}: {name} is not an action a shell file can name",
            f"a shell file names the built-in actions: {', '.join(blocks.BUILTIN_ACTIONS)}",
        )
        return None
    return m.Handler(name, args, slots=slots, origin=ctx.origin(origin))


# the arguments of a ``Data { Key: value }`` block are kept as ``Data.Key``: Show and Toggle give
# them to the Popup they open as ``caller.data`` (Events and Actions > caller.data)
DATA = "Data."


def _data_block(
    ctx: _Ctx, block: Block, args: dict[str, object], slots: dict[str, m.SlotValue]
) -> bool:
    for e in block.entries:
        if not isinstance(e, Property):
            ctx.add(
                e.origin,
                "bad-value",
                "Data holds Name: value entries: text, numbers, true or false, or a <| |> slot",
                "",
            )
            return False
        slot = slot_value(ctx, e)
        if slot is not None:
            slots[DATA + e.key] = slot
            continue
        plain = _plain(e.value)
        if plain is None:
            ctx.add(
                e.value_origin,
                "bad-value",
                f"Data.{e.key}: a string, a number, true or false, or a <| |> slot",
                "",
            )
            return False
        args[DATA + e.key] = plain
    return True


_CALL_TARGET = re.compile(
    r"^(?P<module>[A-Za-z][A-Za-z0-9_]*)\.(?P<action>[A-Za-z_][A-Za-z0-9_]*)$"
)


def _call(
    ctx: _Ctx,
    key: str,
    args: dict[str, object],
    slots: dict[str, m.SlotValue],
    at: tess_dl.Origin | None,
    origin: tess_dl.Origin | None,
) -> m.Handler | None:
    """``Call``: ``On_Click { Action: Call, Target: "Clock.cycle_format", Format: "24h" }`` runs the
    ``@action`` ``cycle_format`` of the module ``Clock`` with the other keys as its arguments
    (Events and Actions > Call). The module must be one the shell knows; whether it has the
    action is checked when its Python is loaded (the module host)."""
    target = args.pop("Target", None)
    if "Target" in slots:
        ctx.add(at, "bad-value", "Call's Target is written out: Module.action, not a slot", "")
        return None
    if not isinstance(target, str):
        ctx.add(
            at,
            "missing-key",
            "the action Call needs a Target, the module and its action",
            f'write {key} {{ Action: Call, Target: "Clock.cycle_format" }}',
        )
        return None
    found = _CALL_TARGET.match(target)
    if found is None:
        ctx.add(
            at,
            "bad-value",
            f"Call's Target is Module.action, found '{target}'",
            'write Target: "Clock.cycle_format"',
        )
        return None
    module = found["module"]
    known = list(ctx.modules or ())
    if module not in known:
        close = nearest(module, known)
        ctx.add(
            at,
            "unknown-module",
            f"Call: no module named {module}",
            f"did you mean {', '.join(close)}?"
            if close
            else (f"the modules: {', '.join(sorted(known))}" if known else "no module is defined"),
        )
        return None
    return m.Handler(found["action"], args, module=module, slots=slots, origin=ctx.origin(origin))


def _close(
    ctx: _Ctx,
    key: str,
    args: dict[str, object],
    at: tess_dl.Origin | None,
    origin: tess_dl.Origin | None,
) -> m.Handler | None:
    """``Close``: closes the Popup that holds the block, so it takes no ``Target`` and means
    something only in a Popup's blocks (or in a module's layout, which a Popup may use)."""
    if "Target" in args:
        ctx.add(
            at,
            "bad-key",
            "Close takes no Target: it closes the Popup that holds the block",
            "remove Target",
        )
        return None
    if not (ctx.in_popup or ctx.in_module):
        ctx.add(
            at,
            "close-outside-popup",
            f"{key}: Close closes the Popup that holds the block, and this block is in none",
            "write it in a Popup's Children; Hide closes a Panel",
        )
        return None
    return m.Handler("Close", args, builtin=True, origin=ctx.origin(origin))


_RUN_KEYS = ("Command", "Working_Directory")


def _run(
    ctx: _Ctx,
    key: str,
    args: dict[str, object],
    at: tess_dl.Origin | None,
    origin: tess_dl.Origin | None,
) -> m.Handler | None:
    """``Action: Run, Command: ["program", "arg", ...]``: a program and its arguments as a list of
    words, run as they are (no shell, no expansion). It is written in a file, never made from a
    value at run time, so a slot is refused (see the caller) and so is any other key."""
    for k in args:
        if k not in _RUN_KEYS:
            ctx.add(
                at,
                "unknown-key",
                f"Run takes {', '.join(_RUN_KEYS)}, not {k}",
                "write Command: [...]",
            )
            return None
    command = args.get("Command")
    if (
        not isinstance(command, tuple)
        or not command
        or not all(isinstance(w, str) for w in command)
    ):
        ctx.add(
            at,
            "missing-key",
            "Run needs a Command: a list of words, the program first",
            f'write {key} {{ Action: Run, Command: ["notify-send", "Hello"] }}',
        )
        return None
    if not command[0]:
        ctx.add(at, "bad-value", "the program of a Command is empty", "")
        return None
    folder = args.get("Working_Directory")
    if folder is not None and not (isinstance(folder, str) and folder):
        ctx.add(at, "bad-value", "Working_Directory is a folder name", "")
        return None
    return m.Handler("Run", args, builtin=True, origin=ctx.origin(origin))


def _plain(value: tess_dl.Value, words: bool = False) -> object | None:
    if words and isinstance(value, tess_dl.List):  # ``Run``'s Command: a list of words, a tuple
        found = tuple(
            i.value if isinstance(i, tess_dl.String | tess_dl.Number) else getattr(i, "text", None)
            for i in value.items
        )
        return tuple(str(w) for w in found) if None not in found else None
    if isinstance(value, tess_dl.String):
        return value.value
    if isinstance(value, tess_dl.Number):
        return value.value
    if isinstance(value, tess_dl.Word) and value.text in ("true", "false"):
        return value.text == "true"
    if isinstance(value, tess_dl.Word):
        return value.text
    return None


def _class_names(ctx: _Ctx, entry: Property) -> list[str]:
    """``Class: text_style`` or ``Class: [a, b]``."""
    value = entry.value
    items = list(value.items) if isinstance(value, tess_dl.List) else [value]
    names: list[str] = []
    for item in items:
        text = item.value if isinstance(item, tess_dl.String) else getattr(item, "text", None)
        if isinstance(text, str) and _NAME.match(text):
            names.append(text)
        else:
            ctx.add(entry.value_origin, "bad-name", "a class name is letters, digits and _", "")
    return names


def _style_def(ctx: _Ctx, block: Block) -> StyleDef:
    """The body of ``Style { }``: ``Classes { name { Kind: Text, ... } }`` and, per block type,
    default values (``Text { Font_Size: 16 }``)."""
    defaults: dict[str, dict[str, m.Value]] = {}
    classes: dict[str, ClassDef] = {}
    known = ["Classes", *blocks.BLOCKS]
    for entry in block.entries:
        if isinstance(entry, Block) and entry.type == "Classes":
            for cls in entry.entries:
                if not isinstance(cls, Block):
                    continue
                kind_prop = next(
                    (e for e in cls.entries if isinstance(e, Property) and e.key == "Kind"), None
                )
                kind = getattr(kind_prop.value, "text", None) if kind_prop is not None else None
                if kind not in blocks.BLOCKS:
                    ctx.add(
                        (kind_prop.value_origin if kind_prop else cls.origin),
                        "bad-value" if kind_prop else "missing-key",
                        f"the class {cls.type} needs Kind: one of {', '.join(blocks.BLOCKS)}",
                        "write Kind: Text",
                    )
                    continue
                body = tess_dl.Block(
                    cls.type,
                    tuple(
                        e for e in cls.entries if not (isinstance(e, Property) and e.key == "Kind")
                    ),
                )
                values = _scalar_block_keys(ctx, body, blocks.BLOCKS[kind][1], kind)
                classes[cls.type] = ClassDef(kind, values, ctx.origin(cls.origin))
        elif isinstance(entry, Block) and entry.type in blocks.BLOCKS:
            table = blocks.BLOCKS[entry.type][1]
            defaults.setdefault(entry.type, {}).update(
                _scalar_block_keys(ctx, entry, table, entry.type)
            )
        elif isinstance(entry, Block):
            ctx.unknown(entry.origin, entry.type, known, "block in Style")
        elif isinstance(entry, Property):
            ctx.unknown(entry.key_origin, entry.key, known, "key in Style")
    return StyleDef(ctx.file, defaults, classes)


def read_style(document: Document, file: str) -> tuple[StyleDef | None, list[Finding]]:
    """Type a parsed ``<Name>_Style.tdl`` (root block ``Style { }``)."""
    ctx = _Ctx(file, lambda _: "")
    root = document.root
    if root.type != "Style":
        ctx.add(
            root.origin,
            "style-root",
            f"the root block is {root.type}, not Style",
            "write Style { }",
        )
        return None, ctx.findings
    style = _style_def(ctx, root)
    if any(f.severity == "error" for f in ctx.findings):
        return None, ctx.findings
    return style, ctx.findings


BAR_KEYS: dict[str, str] = {
    "Edge": "enum",
    "Width": "length",
    "Height": "length",
    "Layer": "enum",
    "Alignment": "enum",
    "Offset": "number",
    "Gap": "number",
    "Reserve": "bool",
    "Min_Width": "bound",
    "Min_Height": "bound",
    "Max_Width": "bound",
    "Max_Height": "bound",
    "Keyboard": "enum",
    "Tab_Index": "tab_index",
    "Shortcut_Mode": "bool",
    "Visible": "bool",
    "Auto_Hide": "bool",
    "Auto_Hide_Delay": "number",
    "Density": "enum",
    "Padding": "sides",
}
BAR_CHOICES: dict[str, tuple[str, ...]] = {
    "Edge": ("TOP", "BOTTOM", "LEFT", "RIGHT"),
    "Layer": ("BOTTOM", "TOP", "OVERLAY"),
    "Alignment": ("START", "CENTER", "END"),
    # a Bar takes the keyboard on a click or not at all: EXCLUSIVE would take every key of the
    # desktop, as for the Frame's painter
    "Keyboard": ("NONE", "ON_DEMAND"),
    "Density": blocks.DENSITY_LEVELS,
}


def _density(values: Mapping[str, m.Value]) -> str | None:
    """A surface's own ``Density`` in lower case, or ``None`` for the shell's level."""
    v = values.get("Density")
    return v.name.lower() if isinstance(v, m.Enum) else None


def _shortcut_mode(values: Mapping[str, m.Value]) -> m.Origin | None:
    """Where a surface writes ``Shortcut_Mode: true`` (the key's position), or ``None``: it wrote
    false or nothing."""
    value = values.get("Shortcut_Mode")
    return value.origin if isinstance(value, m.Bool) and value.value else None


def _bar(ctx: _Ctx, block: Block) -> BarDef | None:
    allowed = ["Name", "Style", "Children", "Animation", *BAR_KEYS, *blocks.BAR_NOT_BUILT]
    name: str | None = None
    values: dict[str, m.Value] = {}
    style: dict[str, m.Value] = {}
    children: list[Child] = []
    animation = ("SLIDE", 200.0)
    for entry in block.entries:
        if isinstance(entry, Property):
            key = entry.key
            if key == "Name":
                name = ctx.name(entry)
            elif key == "Style":
                ctx.not_built(entry.key_origin, "a Style file")
            elif key in blocks.BAR_REMOVED:
                ctx.add(
                    entry.key_origin,
                    "removed-key",
                    f"the Bar key {key} was removed",
                    blocks.BAR_REMOVED[key],
                )
            elif key in blocks.BAR_NOT_BUILT:
                ctx.not_built(entry.key_origin, f"the Bar key {key}", "warning")
            elif key in BAR_KEYS:
                try:
                    values[key] = coerce(
                        BAR_KEYS[key],
                        entry.value,
                        ctx.origin(entry.key_origin),
                        BAR_CHOICES.get(key, ()),
                        key=key,
                    )
                except ValueProblem as exc:
                    ctx.problem(entry.value_origin, key, exc)
            else:
                ctx.unknown(entry.key_origin, key, allowed, "key in Bar")
        elif isinstance(entry, Block):
            if entry.type == "Style":
                style = _scalar_block_keys(ctx, entry, blocks.BAR_STYLE, "Bar")
            elif entry.type == "Children":
                children = _children(ctx, entry, lambda b: _block(ctx, b))
            elif entry.type == "Animation":
                animation = _animation(ctx, entry)
            elif entry.type in blocks.BAR_REMOVED:
                ctx.add(
                    entry.origin,
                    "removed-key",
                    f"the Bar key {entry.type} was removed",
                    blocks.BAR_REMOVED[entry.type],
                )
            elif entry.type in blocks.BAR_NOT_BUILT:
                ctx.not_built(entry.origin, f"the Bar key {entry.type}", "warning")
            else:
                ctx.unknown(entry.origin, entry.type, allowed, "block in Bar")
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    if name is None and not any(isinstance(e, Property) and e.key == "Name" for e in block.entries):
        ctx.add(block.origin, "missing-key", "a Bar needs a Name", "write Name: Top_Bar")
    missing = [k for k in ("Edge", "Width", "Height") if k not in values]
    for key in missing:
        if not any(isinstance(e, Property) and e.key == key for e in block.entries):
            ctx.add(block.origin, "missing-key", f"a Bar needs {key}", f"write {key}: ...")
    if name is None or missing:
        return None

    def px(key: str) -> float | None:
        v = values.get(key)
        return v.px if isinstance(v, m.Length) else None

    def num(key: str) -> float | None:
        v = values.get(key)
        return float(v.value) if isinstance(v, m.Number) else None

    def word(key: str, default: str | None) -> str | None:
        v = values.get(key)
        return v.name if isinstance(v, m.Enum) else default

    reserve = values.get("Reserve")
    shown = values.get("Visible")
    auto = values.get("Auto_Hide")
    auto_delay = values.get("Auto_Hide_Delay")
    edge = word("Edge", "TOP")
    assert edge is not None
    return BarDef(
        name=name,
        origin=ctx.origin(block.origin),
        edge=edge,
        width=values["Width"],
        height=values["Height"],
        layer=word("Layer", "TOP") or "TOP",
        alignment=word("Alignment", None),
        offset=num("Offset"),
        gap=num("Gap") or 0,
        reserve=reserve.value if isinstance(reserve, m.Bool) else True,
        min_width=px("Min_Width"),
        min_height=px("Min_Height"),
        max_width=px("Max_Width"),
        max_height=px("Max_Height"),
        keyboard=word("Keyboard", "NONE") or "NONE",
        keyboard_written="Keyboard" in values,
        density=_density(values),
        shortcut_mode=_shortcut_mode(values),
        visible=shown.value if isinstance(shown, m.Bool) else True,
        padding=_sides_of(values["Padding"]) if "Padding" in values else None,
        auto_hide=auto.value if isinstance(auto, m.Bool) else False,
        auto_hide_delay=float(auto_delay.value) if isinstance(auto_delay, m.Number) else 1000.0,
        animation=animation[0],
        duration=float(animation[1]),
        style=style,
        children=tuple(children),
    )


def _panel(ctx: _Ctx, block: Block) -> PanelDef | None:
    allowed = [
        "Name",
        "Style",
        "Children",
        *blocks.PANEL_KEYS,
        *blocks.PANEL_NOT_BUILT_ERROR,
        *blocks.PANEL_NOT_BUILT_WARNING,
    ]
    name: str | None = None
    values: dict[str, m.Value] = {}
    anchors: tuple[str, ...] = ()
    attach_to: str | None = None
    written: set[str] = set()  # the keys the Panel wrote, for the Attach_To rules
    style: dict[str, m.Value] = {}
    children: list[Child] = []
    handlers: dict[str, m.Handler] = {}
    animation = ("NONE", 200.0)
    peek: PeekDef | None = None
    for entry in block.entries:
        if isinstance(entry, Property):
            key = entry.key
            written.add(key)
            if key == "Name":
                name = ctx.name(entry)
            elif key == "Peek":
                ctx.add(
                    entry.value_origin,
                    "bad-value",
                    "Peek is a block",
                    "write Peek { Size: 24, Enter_Delay: 150, Exit_Delay: 300 }",
                )
            elif key.startswith("On_"):
                handler = _handler(ctx, "Panel", key, entry.key_origin, entry.value)
                if handler is not None:
                    handlers[key] = handler
            elif key == "Style":
                ctx.not_built(entry.key_origin, "a Style file")
            elif key in blocks.PANEL_NOT_BUILT_ERROR:
                ctx.not_built(entry.key_origin, f"the Panel key {key}")
            elif key in blocks.PANEL_NOT_BUILT_WARNING:
                ctx.not_built(entry.key_origin, f"the Panel key {key}", "warning")
            elif key == "Anchor":
                anchors = _anchors(ctx, entry)
                written.add(key)
            elif key == "Attach_To":
                attach_to = ctx.name_ref(entry)
                written.add(key)
            elif key == "Input_Region":
                values[key] = _input_region(ctx, entry)  # type: ignore[assignment]
            elif key in blocks.PANEL_KEYS:
                try:
                    values[key] = coerce(
                        blocks.PANEL_KEYS[key],
                        entry.value,
                        ctx.origin(entry.key_origin),
                        blocks.PANEL_CHOICES.get(key, ()),
                        key=key,
                    )
                except ValueProblem as exc:
                    ctx.problem(entry.value_origin, key, exc)
            else:
                ctx.unknown(entry.key_origin, key, allowed, "key in Panel")
        elif isinstance(entry, Block):
            if entry.type == "Style":
                style = _scalar_block_keys(ctx, entry, blocks.PANEL_STYLE, "Panel")
            elif entry.type == "Children":
                children = _children(ctx, entry, lambda b: _block(ctx, b))
            elif entry.type.startswith("On_"):
                handler = _handler(ctx, "Panel", entry.type, entry.origin, entry)
                if handler is not None:
                    handlers[entry.type] = handler
            elif entry.type == "Animation":
                written.add("Animation")
                animation = _animation(ctx, entry)
            elif entry.type == "Peek":
                written.add("Peek")
                peek = _peek(ctx, entry)
            elif entry.type == "Inset":
                written.add("Inset")
                try:
                    values["Inset"] = named_sides(entry, ctx.origin(entry.origin), "Inset")
                except ValueProblem as exc:
                    ctx.problem(entry.origin, "Inset", exc)
            elif entry.type in blocks.PANEL_NOT_BUILT_ERROR:
                ctx.not_built(entry.origin, f"the Panel key {entry.type}")
            elif entry.type in blocks.PANEL_NOT_BUILT_WARNING:
                written.add(entry.type)
                ctx.not_built(entry.origin, f"the Panel key {entry.type}", "warning")
            else:
                ctx.unknown(entry.origin, entry.type, allowed, "block in Panel")
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    if name is None and not any(isinstance(e, Property) and e.key == "Name" for e in block.entries):
        ctx.add(block.origin, "missing-key", "a Panel needs a Name", "write Name: Launcher")
    melded = values.get("Meld")
    is_meld = isinstance(melded, m.Bool) and melded.value
    size_keys = ("Depth", "Length") if is_meld else ("Width", "Height")
    for key in size_keys:
        if key not in values and not any(
            isinstance(e, Property) and e.key == key for e in block.entries
        ):
            ctx.add(block.origin, "missing-key", f"a Panel needs {key}", f"write {key}: 300")
    for key in ("Width", "Height") if is_meld else ("Depth", "Length"):
        if key in written:
            hint = (
                "a melded Panel is sized by Depth (away from the Frame's edge) and Length "
                "(along it); write Depth and Length"
                if is_meld
                else "Depth and Length size a Panel with Meld: true; write Width and Height"
            )
            ctx.add(
                block.origin,
                "meld-size" if is_meld else "meld-size-orphan",
                f"{key} is not a size of this Panel"
                if is_meld
                else f"{key} only sizes a Panel with Meld: true",
                hint,
            )
    movable_value = values.get("Movable")
    anchored = {a.upper() for a in anchors}
    for key in size_keys:
        v = values.get(key)
        if isinstance(v, m.Expand):
            ctx.add(v.origin, "not-built", f"EXPAND as a Panel {key} is {_NOT_BUILT}", "")
        elif isinstance(v, m.Auto):
            low, high = ("LEFT", "RIGHT") if key == "Width" else ("TOP", "BOTTOM")
            why = None
            if is_meld:
                why = "a melded Panel is sized by Depth and Length"
            elif attach_to is not None:
                why = "a Panel placed by Attach_To is placed from its size, which must be known"
            elif isinstance(movable_value, m.Bool) and movable_value.value:
                why = "a Movable Panel is kept on the output by its size, which must be known"
            elif low in anchored and high in anchored:
                why = f"a Panel anchored to {low} and {high} is stretched between them"
            if why is not None:
                ctx.add(v.origin, "bad-value", f"AUTO as this Panel's {key}: {why}", "write pixels")
    for key, size_key in (("Max_Width", "Width"), ("Max_Height", "Height")):
        v = values.get(key)
        if v is None:
            continue
        if isinstance(v, m.Percent):
            ctx.add(
                v.origin,
                "not-built",
                f"a percentage as a Panel {key} is {_NOT_BUILT}",
                "write pixels",
            )
        elif not isinstance(values.get(size_key), m.Auto):
            ctx.add(
                v.origin,
                "max-without-auto",
                f"{key} clamps a Panel whose {size_key} is AUTO, and this one's is not",
                f"write {size_key}: AUTO, or remove {key}",
            )
    if attach_to is not None:
        if "Attach" not in written:
            ctx.add(
                block.origin,
                "missing-key",
                "a Panel with Attach_To needs Attach",
                "write Attach: BOTTOM (the target's edge it meets: LEFT, RIGHT, TOP or BOTTOM)",
            )
        for key in blocks.PANEL_PLACED_KEYS:
            if key in written:
                ctx.add(
                    block.origin,
                    "attach-placed",
                    f"a Panel with Attach_To is placed by its target, so {key} has no meaning",
                    f"remove {key}, or remove Attach_To",
                )
    else:
        for key in blocks.PANEL_ATTACH_KEYS:
            if key in written:
                ctx.add(
                    block.origin,
                    "attach-orphan",
                    f"{key} is the placement against a target and needs Attach_To",
                    "write Attach_To: <a surface's Name>",
                )
    movable = values.get("Movable")
    if isinstance(movable, m.Bool) and movable.value and attach_to is not None:
        ctx.add(
            block.origin,
            "movable-attached",
            "a Panel placed by Attach_To cannot also be Movable",
            "only a Panel placed by Anchor and Inset (or floating) has a position to save",
        )
    layer = values.get("Layer")
    if is_meld:
        _check_meld(ctx, block, written, attach_to, handlers, style)
        depth = values.get("Depth")
        if peek is not None and peek.slide_from is not None:
            attach_word = word_of(values.get("Attach"))
            align_word = word_of(values.get("Alignment")) or "CENTER"
            corner = blocks.PEEK_CORNER_EDGE.get((attach_word or "", align_word))
            if peek.slide_from not in (attach_word, corner):
                ctx.add(
                    peek.origin or block.origin,
                    "peek-slide-from",
                    f"Slide_From: {peek.slide_from} is not an edge this Panel touches "
                    f"({attach_word}" + (f" and {corner}" if corner else "") + ")",
                    "a Panel slides out of the edge it is attached to or, in a corner "
                    "(Alignment: START or END), of the other edge it touches"
                    if corner
                    else "Alignment: CENTER touches one edge only; remove Slide_From, or align the "
                    "Panel to START or END to put it in a corner",
                )
                peek = None
            elif peek.slide_from != attach_word:
                depth = values.get("Length")  # the Panel slides along what was its length
        if peek is not None and isinstance(depth, m.Length) and peek.size >= depth.px:
            ctx.add(
                peek.origin or block.origin,
                "peek-size",
                f"Peek Size {peek.size:g} is not smaller than the "
                f"{'Depth' if depth is values.get('Depth') else 'Length'} {depth.px:g}",
                "the tab is part of the body: write a Size below the extent it slides along",
            )
            peek = None
    elif "Content_Fade" in values:
        ctx.add(
            block.origin,
            "not-built",
            "Content_Fade is for a Panel with Meld: true: a Panel in a window of its own fades "
            "its whole surface with its animation",
            "remove Content_Fade, or write Meld: true and Attach_To: <a Frame>",
            "warning",
        )
    if not is_meld and peek is not None:
        ctx.add(
            peek.origin or block.origin,
            "peek-window",
            "Peek is for a Panel with Meld: true or a strip; a Panel in a window of its own has "
            "no peek",
            "write Meld: true and Attach_To: <a Frame>, or remove Peek",
        )
        peek = None
    if name is None or any(k not in values for k in size_keys):
        return None

    def word(key: str, default: str) -> str:
        v = values.get(key)
        return v.name if isinstance(v, m.Enum) else default

    inset = values.get("Inset")
    if isinstance(inset, m.Length):
        sides = (inset.px,) * 4
    elif isinstance(inset, m.Sides):
        sides = (inset.left, inset.top, inset.right, inset.bottom)
    else:
        sides = (0, 0, 0, 0)
    hide = values.get("Hide_After")
    fade = values.get("Content_Fade")
    visible = values.get("Visible")
    region = values.get("Input_Region")
    gap = values.get("Gap")
    cap_w, cap_h = values.get("Max_Width"), values.get("Max_Height")
    max_px = cap_w.px if isinstance(cap_w, m.Length) else None
    max_py = cap_h.px if isinstance(cap_h, m.Length) else None
    return PanelDef(
        name=name,
        origin=ctx.origin(block.origin),
        layer=layer.name if isinstance(layer, m.Enum) else "TOP",
        anchor=anchors,
        inset=sides,
        width=values.get("Width"),  # type: ignore[arg-type]
        height=values.get("Height"),  # type: ignore[arg-type]
        max_width=max_px,
        max_height=max_py,
        depth=values.get("Depth"),  # type: ignore[arg-type]
        length=values.get("Length"),  # type: ignore[arg-type]
        keyboard=word("Keyboard", "NONE"),
        keyboard_written="Keyboard" in values,
        density=_density(values),
        input=region.value if isinstance(region, m.Text) else "WHOLE",
        visible=visible.value if isinstance(visible, m.Bool) else True,
        hide_after=float(hide.value) if isinstance(hide, m.Number) else None,
        padding=_sides_of(values["Padding"]) if "Padding" in values else None,
        style=style,
        children=tuple(children),
        attach_to=attach_to,
        meld=is_meld,
        attach=word("Attach", "") or None,
        gap=float(gap.value) if isinstance(gap, m.Number) else 0,
        alignment=word("Alignment", "CENTER"),
        movable=movable.value if isinstance(movable, m.Bool) else False,
        animation=animation[0],
        duration=float(animation[1]),
        peek=peek,
        content_fade=fade.value if isinstance(fade, m.Bool) else True,
        shortcut_mode=_shortcut_mode(values),
        handlers=handlers,
        shortcut=hotkey if isinstance(hotkey := values.get("Shortcut"), m.Text) else None,
    )


def _check_meld(
    ctx: _Ctx,
    block: Block,
    written: set[str],
    attach_to: str | None,
    handlers: Mapping[str, m.Handler],
    style: Mapping[str, m.Value],
) -> None:
    """A Panel with ``Meld: true`` is drawn inside the Frame it is attached to (Frame > Hosted
    Melding). A ``Margin`` stops the meld; what only a window of its own can do is not built."""
    if attach_to is None:
        ctx.add(
            block.origin,
            "meld-target",
            "Meld: true needs Attach_To naming a Frame",
            "write Attach_To: <the Name of a Frame of this Monitor>",
        )
    if "Margin" in written:
        ctx.add(
            block.origin,
            "meld-margin",
            "a Margin on the Frame-facing side stops the meld: the Panel would not grow out of "
            "the Frame",
            "remove the Margin to meld, or Meld to keep a separate Panel",
        )
    for key in blocks.PANEL_MELD_NOT_BUILT:
        if key in written:
            ctx.not_built(block.origin, f"{key} on a Panel with Meld: true")
    if "Layer" in written:
        ctx.not_built(
            block.origin,
            "Layer on a Panel with Meld: true (it is in the Frame's surface)",
            "warning",
        )
    for key in blocks.PANEL_MELD_IGNORED_STYLE:
        if key in style:
            ctx.add(
                getattr(style[key], "origin", None) or block.origin,
                "not-built",
                f"{key} on a Panel with Meld: true is ignored: the Panel is drawn in the Frame's "
                "color and border",
                "",
                "warning",
            )


def _animation(ctx: _Ctx, block: Block) -> tuple[str, float]:
    """``Animation { Type: SLIDE, Duration: 200 }``: the type defaults to SLIDE, the duration to
    200 ms (Panel > Configuration); ``NONE`` or a duration of 0 is no animation."""
    kind, duration = "SLIDE", 200.0
    for entry in block.entries:
        if isinstance(entry, Property) and entry.key == "Type":
            try:
                value = coerce(
                    "enum", entry.value, ctx.origin(entry.key_origin), blocks.PANEL_ANIMATION_TYPES
                )
            except ValueProblem as exc:
                ctx.problem(entry.value_origin, "Type", exc)
                continue
            if isinstance(value, m.Enum):
                kind = value.name
        elif isinstance(entry, Property) and entry.key == "Duration":
            try:
                value = coerce("number", entry.value, ctx.origin(entry.key_origin), ())
            except ValueProblem as exc:
                ctx.problem(entry.value_origin, "Duration", exc)
                continue
            if isinstance(value, m.Number):
                duration = float(value.value)
        else:
            key = entry.key if isinstance(entry, Property) else getattr(entry, "type", "?")
            ctx.unknown(
                getattr(entry, "key_origin", None) or getattr(entry, "origin", None),
                key,
                ["Type", "Duration"],
                "key in Animation",
            )
    return ("NONE", 0.0) if kind == "NONE" or duration <= 0 else (kind, duration)


PEEK_WORDS = {
    "Trigger": blocks.PEEK_TRIGGERS,
    "Handle": blocks.PEEK_HANDLES,
    "Slide_From": blocks.PEEK_EDGES,
}


def word_of(value: m.Value | None) -> str | None:
    """The name of an enum value, or ``None``."""
    return value.name if isinstance(value, m.Enum) else None


def _peek(ctx: _Ctx, block: Block, strip: bool = False) -> PeekDef:
    """``Peek { Size: 24, Enter_Delay: 150, Exit_Delay: 300, Trigger: HOVER, Handle: AUTO,
    Slide_From: TOP }``: pixels that show at rest (1 or more), the milliseconds the pointer stays
    before it comes out and after it leaves before it goes back (0 or more; they apply to
    ``HOVER``), what opens it, the icon on its tab and, for a Panel in a Frame corner, the edge it
    slides out of (checked against ``Attach`` and ``Alignment`` by the Panel)."""
    values = {"Size": 24.0, "Enter_Delay": 150.0, "Exit_Delay": 300.0, "Handle_Opacity": 0.6}
    words: dict[str, str] = {}
    written: set[str] = set()
    allowed = [*values, "Trigger", "Handle", *([] if strip else ["Slide_From"])]
    for entry in block.entries:
        if isinstance(entry, Property) and entry.key in PEEK_WORDS and entry.key in allowed:
            if isinstance(entry.value, tess_dl.List):
                ctx.add(
                    entry.value_origin,
                    "not-built",
                    f"a list of values for {entry.key} is not built: a Peek takes one",
                    f"write {entry.key}: {PEEK_WORDS[entry.key][0]} (one of "
                    f"{', '.join(PEEK_WORDS[entry.key])})",
                )
                continue
            try:
                value = coerce(
                    "enum", entry.value, ctx.origin(entry.key_origin), PEEK_WORDS[entry.key]
                )
            except ValueProblem as exc:
                ctx.problem(entry.value_origin, entry.key, exc)
                continue
            assert isinstance(value, m.Enum)
            words[entry.key] = value.name
        elif isinstance(entry, Property) and entry.key == "Slide_From" and strip:
            ctx.add(
                entry.key_origin,
                "peek-slide-from",
                "Slide_From is for a Panel in a Frame corner; a strip runs the whole side",
                "remove Slide_From",
            )
        elif isinstance(entry, Property) and entry.key in values:
            if entry.key not in ("Size", "Handle_Opacity"):
                written.add(entry.key)
            try:
                value = coerce(
                    "number",
                    entry.value,
                    ctx.origin(entry.key_origin),
                    (),
                    key=scoped("Peek", entry.key),
                )
            except ValueProblem as exc:
                ctx.problem(entry.value_origin, entry.key, exc)
                continue
            assert isinstance(value, m.Number)
            values[entry.key] = float(value.value)
        else:
            key = entry.key if isinstance(entry, Property) else getattr(entry, "type", "?")
            ctx.unknown(
                getattr(entry, "key_origin", None) or getattr(entry, "origin", None),
                key,
                allowed,
                "key in Peek",
            )
    trigger = words.get("Trigger", "HOVER")
    if trigger != "HOVER" and written:
        ctx.add(
            block.origin,
            "not-built",
            f"{', '.join(sorted(written))} apply to Trigger: HOVER only and have no effect with "
            f"Trigger: {trigger}",
            "remove them, or write Trigger: HOVER",
            "warning",
        )
    return PeekDef(
        values["Size"],
        values["Enter_Delay"],
        values["Exit_Delay"],
        ctx.origin(block.origin),
        trigger,
        words.get("Handle", "AUTO"),
        words.get("Slide_From"),
        values["Handle_Opacity"],
    )


def _tooltip_hosts(ctx: _Ctx, origin: tess_dl.Origin | None, kind: str | None) -> bool:
    """A Tooltip opens when the pointer enters its block, so the block must raise pointer events;
    a Text raises none (tre: it takes no listener)."""
    if kind is None or kind in blocks.BLOCK_EVENTS:
        return True
    ctx.add(
        origin,
        "event-not-raised",
        f"a {kind} raises no pointer events, so it cannot have a Tooltip",
        "put the Tooltip on the FlexBox or Box around it",
    )
    return False


def _tooltip_name(
    ctx: _Ctx, entry: Property, what: str, kind: str | None = None
) -> m.TooltipRef | None:
    """``Tooltip: Clock_Tooltip``: the ``Name`` of a Popup of the shell, which opens as this
    block's or use's tooltip. A file name (``Clock_Tooltip.tdl``) is not built."""
    if not _tooltip_hosts(ctx, entry.key_origin, kind):
        return None
    value = entry.value
    if isinstance(value, tess_dl.String | tess_dl.Template | tess_dl.Slot):
        return _tooltip_text(ctx, entry)  # a quoted string is the text of a one-line tooltip
    text = value.value if isinstance(value, tess_dl.String) else getattr(value, "text", None)
    if isinstance(text, str) and text.endswith(".tdl"):
        ctx.not_built(entry.value_origin, f"Tooltip: {text} (a Popup in a file)")
        return None
    if not isinstance(text, str) or not _NAME.match(text):
        ctx.add(
            entry.value_origin,
            "bad-name",
            "Tooltip is the Name of a Popup, or an inline Tooltip { } block",
            "write Tooltip: Clock_Tooltip",
        )
        return None
    if ctx.in_module:
        ctx.not_built(
            entry.value_origin,
            f"naming a Popup in {what} inside a module (a module does not know the shell's "
            "Popups; write the Tooltip { } block)",
        )
        return None
    return m.TooltipRef(name=text, origin=ctx.origin(entry.key_origin))


def tooltip_card_style(o: m.Origin) -> dict[str, m.Value]:
    """The plain tooltip's card (Tooltip: ``inverse_surface`` fill, radius ``shape.small``, no
    shadow), read from the theme's tokens. An inline ``Tooltip { }`` and the ``Tooltip: "text"``
    form start from it; a key the author writes in the tooltip's ``Style`` replaces its own. The
    text inside takes ``$color.inverse_on_surface``."""
    return {
        "Background": m.TokenRef("color.inverse_surface", "color", origin=o),
        "Corner_Radius": m.TokenRef("shape.small", "radius", origin=o),
    }


def _tooltip_text(ctx: _Ctx, entry: Property) -> m.TooltipRef | None:
    """``Tooltip: "Save the file"``: the short form of an inline tooltip Popup that holds the text
    on one line (Standard Modules > Tooltip). The text may hold ``<| |>`` slots in a module. It is
    also the block's accessible description (Accessibility, rule 11)."""
    o = ctx.origin(entry.key_origin)
    slot = slot_value(ctx, entry)
    value: m.Value
    if slot is not None:
        value = slot
    elif isinstance(entry.value, tess_dl.String) and entry.value.value.strip():
        value = m.Text(entry.value.value, origin=o)
    else:
        ctx.add(
            entry.value_origin,
            "bad-value",
            "a Tooltip text is a string that is not empty or blank",
            "",
        )
        return None

    def token(path: str, kind: str) -> m.TokenRef:
        return m.TokenRef(path, kind, origin=o)

    label = m.Node(
        "Text",
        props={
            "Text": value,
            "Width": m.Auto(origin=o),
            "Height": m.Auto(origin=o),
            "Wrap": m.Enum("NONE", origin=o),
        },
        style={
            "Font_Size": token("type.body.font_size", "positive"),
            "Foreground": token("color.inverse_on_surface", "color"),
        },
        origin=o,
    )
    body = m.Node(
        "FlexBox", props={"Padding": m.Sides(8, 4, 8, 4, origin=o)}, children=(label,), origin=o
    )
    popup = PopupDef(
        name="",
        origin=o,
        attach="BOTTOM",
        alignment="CENTER",
        gap=4,
        width=m.Auto(origin=o),
        height=m.Auto(origin=o),
        focus=False,
        tooltip=True,
        open_on_enter=True,
        close_on_exit=True,
        style=tooltip_card_style(o),
        children=(body,),
    )
    return m.TooltipRef(popup=popup, description=value, origin=o)


def _tooltip_block(ctx: _Ctx, block: Block, kind: str | None = None) -> m.TooltipRef | None:
    """``Tooltip { Children { ... } }``: an inline Popup that is a tooltip."""
    if not _tooltip_hosts(ctx, block.origin, kind):
        return None
    popup = _popup(ctx, block, inline=True)
    if popup is None:
        return None
    return m.TooltipRef(
        popup=popup,
        description=_tip_description(popup.children, ctx.in_module),
        origin=ctx.origin(block.origin),
    )


def _tip_description(nodes: tuple[object, ...], in_module: bool) -> m.Value | None:
    """The text of an inline tooltip, as the trigger's accessible description (Accessibility, rule
    11: an open tip is hidden from assistive technology, so the text must be on the trigger). The
    one ``Text`` block of the tip gives its text (in a module a slot stays a slot; in a shell file
    a slot is not built outside a module, so only plain text counts); several plain ones are
    joined by a space. Content with no text, or text that is not allowed, gives none."""
    found: list[m.Value] = []

    def walk(items: tuple[object, ...]) -> None:
        for node in items:
            if not isinstance(node, m.Node):
                continue
            if node.kind == "Text" and "Text" in node.props:
                found.append(node.props["Text"])
            walk(node.children)

    walk(nodes)
    if len(found) == 1 and (in_module or isinstance(found[0], m.Text)):
        return found[0]
    if found and all(isinstance(v, m.Text) for v in found):
        return m.Text(
            " ".join(v.value for v in found if isinstance(v, m.Text)), origin=found[0].origin
        )
    return None


def _adjust(ctx: _Ctx, entry: Property) -> tuple[str, ...] | None:
    """``Adjust: [FLIP_Y, SLIDE_X]`` or one word: what the compositor may do to keep the popup
    on screen; ``[]`` asks for nothing."""
    value = entry.value
    items = list(value.items) if isinstance(value, tess_dl.List) else [value]
    out: list[str] = []
    for item in items:
        word = item.text if isinstance(item, tess_dl.Word) else None
        if word not in blocks.POPUP_ADJUST:
            ctx.add(
                entry.value_origin,
                "bad-value",
                f"Adjust is {', '.join(blocks.POPUP_ADJUST)}, one or a list",
                "write Adjust: [FLIP_Y, SLIDE_X]",
            )
            return None
        if word.lower() in out:
            ctx.add(entry.value_origin, "bad-value", f"Adjust names {word} twice", "")
            return None
        out.append(word.lower())
    return tuple(out)


def _popup(ctx: _Ctx, block: Block, inline: bool = False) -> PopupDef | None:
    """A ``Popup { }`` of a Monitor, or the ``Tooltip { }`` block of a block or use (``inline``:
    it has no ``Name`` and is a tooltip by being one)."""
    what = "Tooltip" if inline else "Popup"
    allowed = [
        "Style",
        "Children",
        *(k for k in blocks.POPUP_KEYS if not (inline and k == "Tooltip")),
        *blocks.POPUP_NOT_BUILT,
        "Animation",
        *(() if inline else ("Name",)),
    ]
    name: str | None = None
    values: dict[str, m.Value] = {}
    adjust: tuple[str, ...] | None = None
    written: set[str] = set()
    style: dict[str, m.Value] = {}
    children: list[Child] = []
    animation = ("NONE", 200.0)
    for entry in block.entries:
        if isinstance(entry, Property):
            key = entry.key
            written.add(key)
            if key == "Name" and not inline:
                name = ctx.name(entry)
            elif key == "Style":
                ctx.not_built(entry.key_origin, "a Style file")
            elif key in blocks.POPUP_NOT_BUILT:
                ctx.not_built(entry.key_origin, f"the {what} key {key}")
            elif key == "Adjust":
                adjust = _adjust(ctx, entry)
            elif key in blocks.POPUP_KEYS and not (inline and key == "Tooltip"):
                try:
                    values[key] = coerce(
                        blocks.POPUP_KEYS[key],
                        entry.value,
                        ctx.origin(entry.key_origin),
                        blocks.POPUP_CHOICES.get(key, ()),
                        key=key,
                    )
                except ValueProblem as exc:
                    ctx.problem(entry.value_origin, key, exc)
            else:
                ctx.unknown(entry.key_origin, key, allowed, f"key in {what}")
        elif isinstance(entry, Block):
            if entry.type == "Style":
                style = _scalar_block_keys(ctx, entry, blocks.POPUP_STYLE, what)
            elif entry.type == "Children":
                before = ctx.in_popup
                ctx.in_popup = True
                try:
                    children = _children(ctx, entry, lambda b: _block(ctx, b))
                finally:
                    ctx.in_popup = before
            elif entry.type in blocks.POPUP_NOT_BUILT:
                ctx.not_built(entry.origin, f"the {what} key {entry.type}")
            elif entry.type == "Animation":
                animation = _animation(ctx, entry)
                if animation[0] == "SLIDE":
                    ctx.not_built(entry.origin, f"Type: SLIDE on a {what} (it fades)")
                    animation = ("NONE", 0.0)
            else:
                ctx.unknown(entry.origin, entry.type, allowed, f"block in {what}")
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    if not inline and name is None and "Name" not in written:
        ctx.add(block.origin, "missing-key", "a Popup needs a Name", "write Name: Tray_Menu")
    for key in ("Width", "Height"):
        v = values.get(key)
        if isinstance(v, m.Percent | m.Expand):
            ctx.add(
                v.origin,
                "not-built",
                f"{type(v).__name__.upper()} as a {what} {key} is {_NOT_BUILT}",
                "write pixels or AUTO",
            )
    v = values.get("Max_Width")
    if isinstance(v, m.Percent):
        ctx.add(v.origin, "not-built", f"a percentage as Max_Width is {_NOT_BUILT}", "write pixels")
    share = values.get("Max_Height")
    max_height_percent: float | None = None
    if isinstance(share, m.Percent):
        limit = percent_range("Tooltip" if inline else "Popup", "Max_Height")
        if limit is not None and not limit.holds(share.value):
            ctx.add(
                share.origin,
                "bad-value",
                f"expected a percentage of the output's height, {limit.words('%')}, "
                f"found {share.value:g}%",
            )
        else:
            max_height_percent = float(share.value)
    if (name is None and not inline) or any(
        isinstance(values.get(k), m.Percent | m.Expand) for k in ("Width", "Height")
    ):
        return None

    def flag(key: str, default: bool) -> bool:
        v = values.get(key)
        return v.value if isinstance(v, m.Bool) else default

    def num(key: str, default: float) -> float:
        v = values.get(key)
        return float(v.value) if isinstance(v, m.Number) else default

    def bound(key: str, default: float) -> float:
        v = values.get(key)
        return v.px if isinstance(v, m.Length) else default

    def word(key: str, default: str) -> str:
        v = values.get(key)
        return v.name if isinstance(v, m.Enum) else default

    tooltip = inline or flag("Tooltip", False)  # a tooltip: no focus, opens and closes on hover
    return PopupDef(
        name=name or "",
        origin=ctx.origin(block.origin),
        attach=word("Attach", "BOTTOM"),
        alignment=word("Alignment", "START"),
        gap=num("Gap", 0),
        adjust=("flip_y", "slide_x") if adjust is None else adjust,
        width=values.get("Width") or m.Auto(),
        height=values.get("Height") or m.Auto(),
        max_width=bound("Max_Width", 300),
        max_height=bound("Max_Height", 400),
        max_height_percent=max_height_percent,
        focus=flag("Focus", not tooltip),
        tooltip=tooltip,
        open_on_enter=flag("Open_On_Enter", tooltip),
        enter_delay=num("Enter_Delay", 500),
        close_on_exit=flag("Close_On_Exit", tooltip),
        exit_delay=num("Exit_Delay", 150),
        animation=animation[0],
        duration=float(animation[1]),
        density=_density(values),
        style={**tooltip_card_style(ctx.origin(block.origin)), **style} if inline else style,
        children=tuple(children),
    )


def _tooltip_refs(children: tuple[Child, ...]) -> list[tuple[m.TooltipRef, bool]]:
    """Every Tooltip written in ``children`` at any depth, with whether it names a Popup."""
    found: list[tuple[m.TooltipRef, bool]] = []
    for node in children:
        if isinstance(node, m.Node | m.UseNode) and node.tooltip is not None:
            found.append((node.tooltip, node.tooltip.name is not None))
        if isinstance(node, m.Node):
            found.extend(_tooltip_refs(node.children))
            if node.tooltip is not None and node.tooltip.popup is not None:
                found.extend(_tooltip_refs(node.tooltip.popup.children))
        elif isinstance(node, m.UseNode) and node.tooltip and node.tooltip.popup is not None:
            found.extend(_tooltip_refs(node.tooltip.popup.children))
        elif isinstance(node, m.IfNode):
            found.extend(_tooltip_refs(node.body))
            found.extend(_tooltip_refs(node.else_body or ()))
        elif isinstance(node, m.ForNode):
            found.extend(_tooltip_refs(node.body))
    return found


def _check_tooltips(ctx: _Ctx, monitors: list[MonitorDef]) -> None:
    """``Tooltip: Name`` names a Popup of the same Monitor that opens on enter (a Popup with
    ``Tooltip: true``, or ``Open_On_Enter: true``)."""
    for monitor in monitors:
        popups = {p.name: p for p in monitor.popups}
        trees: list[tuple[Child, ...]] = [s.children for s in monitor.surfaces]
        trees.extend(p.children for p in monitor.popups)
        for frame in monitor.frames:  # strips and melded Panels are content too
            trees.extend(e.children for e in frame.edges.values())
            trees.extend(p.children for p in frame.melds)
        for tree in trees:
            for ref, by_name in _tooltip_refs(tree):
                if not by_name:
                    continue
                target = popups.get(ref.name or "")
                if target is None:
                    ctx.add(
                        ref.origin,
                        "tooltip-unknown",
                        f"Tooltip names {ref.name}, which is no Popup of Monitor {monitor.name}",
                        "the Popups here are: " + (", ".join(sorted(popups)) or "none"),
                    )
                elif not target.open_on_enter:
                    ctx.add(
                        ref.origin,
                        "tooltip-not-hover",
                        f"Popup {target.name} is used as a Tooltip but does not open on enter",
                        f"write Tooltip: true (or Open_On_Enter: true) in {target.name}",
                    )


def _check_shortcut_mode(ctx: _Ctx, monitors: list[MonitorDef]) -> None:
    """At most one surface is in shortcut mode (Focus and Keyboard, rule 1): two or more written
    ``Shortcut_Mode: true`` are one warning that names them all, and the first in document order
    keeps it (the others start false). A surface is a Bar, a Panel, a Frame or a strip, named as the
    focus order names it."""
    written: list[tuple[m.Origin, str, str]] = []
    for monitor in monitors:
        for surface in monitor.surfaces:
            if surface.shortcut_mode is not None:
                kind = "Bar" if isinstance(surface, BarDef) else "Panel"
                written.append((surface.shortcut_mode, kind, surface.name))
        for frame in monitor.frames:
            if frame.shortcut_mode is not None:
                written.append((frame.shortcut_mode, "Frame", frame.name))
            for side, edge in frame.edges.items():
                if edge.shortcut_mode is not None:
                    written.append((edge.shortcut_mode, "strip", f"{frame.name}.{side}"))
    if len(written) < 2:
        return
    written.sort(key=lambda w: (w[0].line, w[0].column))
    named = ", ".join(f"{kind} {name} ({where})" for where, kind, name in written)
    first = written[0]
    ctx.add(
        first[0],
        "shortcut-mode-twice",
        f"Shortcut_Mode: true is written on {len(written)} surfaces: {named}; at most one surface "
        f"is in shortcut mode, so {first[2]} keeps it and the others start false",
        "write Shortcut_Mode: true on one surface only",
        "warning",
    )


def _sides_of(value: m.Value | None) -> tuple[float, float, float, float]:
    if isinstance(value, m.Length):
        return (float(value.px),) * 4
    if isinstance(value, m.Sides):
        return (value.left, value.top, value.right, value.bottom)
    return (0, 0, 0, 0)


def _corners_of(value: m.Value | None) -> tuple[float, float, float, float]:
    if isinstance(value, m.Length):
        return (float(value.px),) * 4
    if isinstance(value, m.Seq):
        a, b, c, d = (float(x.px) for x in value.items if isinstance(x, m.Length))
        return (a, b, c, d)
    return (0, 0, 0, 0)


def _frame_border(ctx: _Ctx, block: Block) -> FrameBorder | None:
    """``Inner_Border { Width: 2, Color: "#ffffff22" }``; a color may be a token."""
    width: float | None = None
    color: m.Value | None = None
    for entry in block.entries:
        if isinstance(entry, Property):
            if entry.key == "Width":
                try:
                    value = coerce(
                        "number",
                        entry.value,
                        ctx.origin(entry.key_origin),
                        key=scoped("Border", entry.key),
                    )
                except ValueProblem as exc:
                    ctx.problem(entry.value_origin, entry.key, exc)
                    continue
                assert isinstance(value, m.Number)
                width = float(value.value)
            elif entry.key == "Color":
                typed = _typed(ctx, "Frame", entry, "color")
                if isinstance(typed, m.SlotValue):
                    ctx.add(entry.value_origin, "bad-value", "a Frame has no slots", "")
                else:
                    color = typed
            else:
                ctx.unknown(
                    entry.key_origin, entry.key, list(blocks.FRAME_BORDER_KEYS), "border key"
                )
        elif isinstance(entry, Block):
            ctx.unknown(entry.origin, entry.type, list(blocks.FRAME_BORDER_KEYS), "border key")
    if width is None:
        ctx.add(block.origin, "missing-key", f"{block.type} needs a Width", "write Width: 2")
        return None
    if color is None:
        ctx.add(
            block.origin, "missing-key", f"{block.type} needs a Color", 'write Color: "#ffffff22"'
        )
        return None
    return FrameBorder(width, color)


def _frame(ctx: _Ctx, block: Block) -> FrameDef | None:
    allowed = [
        "Name",
        "Style",
        "Inner_Border",
        "Outer_Border",
        "Edges",
        *blocks.FRAME_KEYS,
        *blocks.FRAME_NOT_BUILT_ERROR,
        *blocks.FRAME_NOT_BUILT_WARNING,
    ]
    name: str | None = None
    values: dict[str, m.Value] = {}
    style: dict[str, m.Value] = {}
    borders: dict[str, FrameBorder] = {}
    edges: dict[str, EdgeDef] = {}
    for entry in block.entries:
        if isinstance(entry, Property):
            key = entry.key
            if key == "Name":
                name = ctx.name(entry)
            elif key == "Style":
                ctx.not_built(entry.key_origin, "a Style file")
            elif key == "Edges":
                ctx.add(
                    entry.value_origin, "bad-value", "Edges is a block", "write Edges { Top { } }"
                )
            elif key in blocks.FRAME_NOT_BUILT_ERROR:
                ctx.not_built(entry.key_origin, f"the Frame key {key}")
            elif key in blocks.FRAME_NOT_BUILT_WARNING:
                ctx.not_built(entry.key_origin, f"the Frame key {key}", "warning")
            elif key in blocks.FRAME_KEYS:
                try:
                    value = coerce(
                        blocks.FRAME_KEYS[key],
                        entry.value,
                        ctx.origin(entry.key_origin),
                        blocks.FRAME_CHOICES.get(key, ()),
                        key=key,
                    )
                except ValueProblem as exc:
                    ctx.problem(entry.value_origin, key, exc)
                    continue
                values[key] = value
            elif key in ("Inner_Border", "Outer_Border"):
                ctx.add(
                    entry.value_origin,
                    "bad-value",
                    f"{key} is a block with Width and Color",
                    f'write {key} {{ Width: 1, Color: "#ffffff22" }}',
                )
            else:
                ctx.unknown(entry.key_origin, key, allowed, "key in Frame")
        elif isinstance(entry, Block):
            kind = entry.type
            if kind == "Style":
                style = _scalar_block_keys(ctx, entry, blocks.FRAME_STYLE, "Frame")
            elif kind == "Edges":
                edges = _edges(ctx, entry)
            elif kind in ("Thickness", "Margin", "Padding"):
                try:
                    named = named_sides(entry, ctx.origin(entry.origin), kind)
                except ValueProblem as exc:
                    ctx.problem(entry.origin, kind, exc)
                    continue
                values[kind] = named
            elif kind in ("Inner_Border", "Outer_Border"):
                border = _frame_border(ctx, entry)
                if border is not None:
                    borders[kind] = border
            elif kind in blocks.FRAME_NOT_BUILT_ERROR:
                ctx.not_built(entry.origin, f"the Frame key {kind}")
            elif kind in blocks.FRAME_NOT_BUILT_WARNING:
                ctx.not_built(entry.origin, f"the Frame key {kind}", "warning")
            else:
                ctx.unknown(entry.origin, kind, allowed, "block in Frame")
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    saw = {e.key for e in block.entries if isinstance(e, Property)} | {
        e.type for e in block.entries if isinstance(e, Block)
    }
    if name is None and "Name" not in saw:
        ctx.add(block.origin, "missing-key", "a Frame needs a Name", "write Name: Screen_Frame")
    if "Thickness" not in saw:
        ctx.add(block.origin, "missing-key", "a Frame needs a Thickness", "write Thickness: 8")
    for key in blocks.FRAME_STYLE_NOT_BUILT:
        if key in style:
            ctx.not_built(getattr(style[key], "origin", None), f"{key} on a Frame")
    for key, value in style.items():
        if key not in blocks.FRAME_STYLE_NOT_BUILT and isinstance(value, m.SlotValue):
            ctx.add(value.origin, "bad-value", "a Frame has no slots", "")
    short = [k for k in ("Border_Width", "Border_Color") if k in style]
    if short and "Inner_Border" in borders:
        ctx.add(
            block.origin,
            "frame-border-twice",
            f"the Frame has an Inner_Border and {short[0]} in its Style, which is shorthand for it",
            "write the inner border once",
        )
    if "Border_Width" in style:
        width = style["Border_Width"]
        if isinstance(width, m.Number):
            color = style.get("Border_Color")
            if color is None:
                ctx.add(
                    block.origin,
                    "missing-key",
                    "Border_Width in a Frame's Style needs a Border_Color",
                    'write Border_Color: "#ffffff22"',
                )
            else:
                borders.setdefault("Inner_Border", FrameBorder(float(width.value), color))
        else:
            ctx.add(getattr(width, "origin", None), "bad-value", "Border_Width is a number", "")
    elif "Border_Color" in style:
        ctx.add(
            block.origin,
            "missing-key",
            "Border_Color in a Frame's Style needs a Border_Width",
            "write Border_Width: 1",
        )
    background = style.get("Background")
    if background is not None and not isinstance(background, m.Color | m.TokenRef):
        ctx.add(
            getattr(background, "origin", None),
            "bad-value",
            "the Frame's Background is a color or a token",
            "a gradient is not built",
        )
    if name is None or "Thickness" not in values:
        return None
    thickness = _sides_of(values["Thickness"])
    for side, edge in edges.items():
        index = ("left", "top", "right", "bottom").index(side)
        total = edge.thickness if edge.thickness is not None else thickness[index]
        if edge.peek is not None and edge.peek.size >= total:
            ctx.add(
                edge.peek.origin or edge.origin,
                "peek-size",
                f"Peek Size {edge.peek.size:g} is not smaller than the {side} strip's thickness "
                f"{total:g}",
                "the strip rests as a sliver of Size pixels and comes out to its Thickness: write "
                "a Thickness above the Size",
            )
        if edge.children and total <= 0:
            ctx.add(
                edge.origin,
                "frame-strip-thickness",
                f"the {side} strip has Children but no thickness",
                "write Thickness in the strip, or a Thickness for that side of the Frame",
            )
    if "Padding" in values and not any(e.children for e in edges.values()):
        ctx.add(
            block.origin,
            "not-built",
            "Padding has no effect: no side of the Frame is a strip",
            "",
            "warning",
        )
    visible = values.get("Visible")
    keyboard = values.get("Keyboard")
    return FrameDef(
        name=name,
        origin=ctx.origin(block.origin),
        thickness=_sides_of(values["Thickness"]),
        margin=_sides_of(values.get("Margin")),
        outer_radius=_corners_of(values.get("Corner_Radius")),
        inner_radius=_corners_of(values.get("Inner_Radius")),
        inner_border=borders.get("Inner_Border"),
        outer_border=borders.get("Outer_Border"),
        visible=visible.value if isinstance(visible, m.Bool) else True,
        style=style,
        padding=_sides_of(values.get("Padding")),
        keyboard=keyboard.name if isinstance(keyboard, m.Enum) else "NONE",
        keyboard_written=keyboard is not None,
        edges=edges,
        shortcut_mode=_shortcut_mode(values),
        shortcut=hotkey if isinstance(hotkey := values.get("Shortcut"), m.Text) else None,
    )


def _edges(ctx: _Ctx, block: Block) -> dict[str, EdgeDef]:
    """``Edges { Top { Thickness: 32, Padding: 4, Children { ... } } }``: a side with its own
    thickness, and a strip when it has ``Children``."""
    out: dict[str, EdgeDef] = {}
    for entry in block.entries:
        if not isinstance(entry, Block) or entry.type not in blocks.EDGE_SIDES:
            origin = getattr(entry, "origin", None) or getattr(entry, "key_origin", None)
            ctx.unknown(
                origin,
                getattr(entry, "type", getattr(entry, "key", "?")),
                list(blocks.EDGE_SIDES),
                "side in Edges",
            )
            continue
        side = entry.type.lower()
        if side in out:
            ctx.add(entry.origin, "frame-edge-duplicate", f"Edges names {entry.type} twice", "")
            continue
        thickness: float | None = None
        padding: tuple[float, float, float, float] | None = None
        children: list[Child] = []
        edge_name: str | None = None
        peek: PeekDef | None = None
        content_fade = True
        shortcut_mode: m.Origin | None = None
        keys = [
            "Name",
            "Thickness",
            "Padding",
            "Children",
            "Peek",
            "Content_Fade",
            "Tab_Index",
            "Shortcut_Mode",
        ]
        for sub in entry.entries:
            if isinstance(sub, Property):
                if sub.key == "Name":
                    edge_name = ctx.name(sub)
                elif sub.key == "Content_Fade":
                    try:
                        flag = coerce("bool", sub.value, ctx.origin(sub.key_origin))
                    except ValueProblem as exc:
                        ctx.problem(sub.value_origin, sub.key, exc)
                        continue
                    assert isinstance(flag, m.Bool)
                    content_fade = flag.value
                elif sub.key == "Thickness":
                    try:
                        value = coerce(
                            "number",
                            sub.value,
                            ctx.origin(sub.key_origin),
                            key=scoped("Edge", sub.key),
                        )
                    except ValueProblem as exc:
                        ctx.problem(sub.value_origin, sub.key, exc)
                        continue
                    assert isinstance(value, m.Number)
                    thickness = float(value.value)
                elif sub.key == "Tab_Index":
                    try:
                        coerce("tab_index", sub.value, ctx.origin(sub.key_origin), key="Tab_Index")
                    except ValueProblem as exc:
                        ctx.problem(sub.value_origin, sub.key, exc)
                        continue
                elif sub.key == "Shortcut_Mode":
                    try:
                        flag = coerce(
                            "bool", sub.value, ctx.origin(sub.key_origin), key="Shortcut_Mode"
                        )
                    except ValueProblem as exc:
                        ctx.problem(sub.value_origin, sub.key, exc)
                        continue
                    assert isinstance(flag, m.Bool)
                    shortcut_mode = flag.origin if flag.value else None
                elif sub.key == "Padding":
                    try:
                        value = coerce(
                            "sides", sub.value, ctx.origin(sub.key_origin), key="Padding"
                        )
                    except ValueProblem as exc:
                        ctx.problem(sub.value_origin, sub.key, exc)
                        continue
                    padding = _sides_of(value)
                else:
                    ctx.unknown(sub.key_origin, sub.key, keys, f"key in {entry.type}")
            elif isinstance(sub, Block):
                if sub.type == "Children":
                    children = _children(ctx, sub, lambda b: _block(ctx, b))
                elif sub.type == "Peek":
                    peek = _peek(ctx, sub, strip=True)
                elif sub.type == "Padding":
                    try:
                        named = named_sides(sub, ctx.origin(sub.origin), "Padding")
                    except ValueProblem as exc:
                        ctx.problem(sub.origin, "Padding", exc)
                        continue
                    padding = _sides_of(named)
                else:
                    ctx.unknown(sub.origin, sub.type, keys, f"key in {entry.type}")
            elif isinstance(sub, tess_dl.If | tess_dl.For):
                ctx.not_built(sub.origin, "If and For")
        if peek is not None and not children:
            ctx.add(
                peek.origin or entry.origin,
                "peek-empty",
                f"Peek on {entry.type} needs Children: a strip with nothing in it has nothing to "
                "reveal",
                "write Children { ... } in the strip, or remove Peek",
            )
            peek = None
        if edge_name is not None and peek is None:
            ctx.add(
                entry.origin,
                "not-built",
                f"Name on {entry.type} is the target of Show, Hide and Toggle, which act on a "
                "strip with Peek only (hiding a plain strip is not built)",
                "write a Peek block in the strip, or remove Name",
            )
            edge_name = None
        out[side] = EdgeDef(
            side,
            ctx.origin(entry.origin),
            thickness,
            padding,
            tuple(children),
            edge_name,
            peek,
            content_fade,
            shortcut_mode,
        )
    return out


def _anchors(ctx: _Ctx, entry: Property) -> tuple[str, ...]:
    """``Anchor: TOP`` or ``Anchor: [TOP, LEFT]``."""
    value = entry.value
    items = list(value.items) if isinstance(value, tess_dl.List) else [value]
    out: list[str] = []
    for item in items:
        word = item.text if isinstance(item, tess_dl.Word) else None
        if word not in ("TOP", "BOTTOM", "LEFT", "RIGHT"):
            ctx.add(
                entry.value_origin,
                "bad-value",
                "Anchor is TOP, BOTTOM, LEFT or RIGHT, one or a list",
                "write Anchor: [TOP, LEFT]",
            )
            return ()
        if word in out:
            ctx.add(entry.value_origin, "bad-value", f"Anchor names {word} twice", "")
            return ()
        out.append(word)
    return tuple(out)


def _input_region(ctx: _Ctx, entry: Property) -> m.Text | None:
    """``Input_Region: []`` is nothing (clicks pass through), ``AUTO`` the drawn shapes; leaving
    the key out is the whole surface. Rectangles are not built yet."""
    value = entry.value
    if isinstance(value, tess_dl.List) and not value.items:
        return m.Text("NONE", origin=ctx.origin(entry.key_origin))
    if isinstance(value, tess_dl.Word) and value.text == "AUTO":
        return m.Text("AUTO", origin=ctx.origin(entry.key_origin))
    if isinstance(value, tess_dl.List):
        ctx.not_built(entry.value_origin, "Input_Region rectangles")
    else:
        ctx.add(entry.value_origin, "bad-value", "Input_Region is [] or AUTO", "")
    return None


def _monitor(ctx: _Ctx, block: Block) -> MonitorDef | None:
    allowed = ["Name", "Index", "Connector", "Description", "Children"]
    name: str | None = None
    index: int | str | None = None
    connector: str | None = None
    description: str | None = None
    taken = _Surfaces()
    saw_name = False
    for entry in block.entries:
        if isinstance(entry, Property):
            key = entry.key
            if key == "Name":
                saw_name = True
                name = ctx.name(entry)
            elif key == "Index":
                v = entry.value
                if isinstance(v, tess_dl.Number) and isinstance(v.value, int) and v.value >= 0:
                    index = v.value
                elif isinstance(v, tess_dl.Word) and v.text == "default":
                    index = "default"
                else:
                    ctx.add(
                        entry.value_origin,
                        "bad-value",
                        "Index: a position (0, 1, ...) or default",
                        "",
                    )
            elif key in ("Connector", "Description"):
                v = entry.value
                text = v.value if isinstance(v, tess_dl.String) else getattr(v, "text", None)
                if text is None:
                    ctx.add(entry.value_origin, "bad-value", f"{key} is text", "")
                elif key == "Connector":
                    connector = text
                else:
                    description = text
            else:
                ctx.unknown(entry.key_origin, key, allowed, "key in Monitor")
        elif isinstance(entry, Block):
            if entry.type == "Children":
                _surface_entries(ctx, entry.entries, taken)
            else:
                ctx.unknown(entry.origin, entry.type, allowed, "block in Monitor")
    if not saw_name:
        ctx.add(block.origin, "missing-key", "a Monitor needs a Name", "write Name: Main")
    if name is None:
        return None
    surfaces, frames = _host_melds(ctx, taken.surfaces, taken.frames)
    here = ctx.origin(block.origin)
    for kind, value in (
        ("Index", None if index is None else str(index)),
        ("Connector", connector),
        ("Description", description),
    ):
        if value is None:
            continue
        previous = ctx.selectors.get((kind, value))
        if previous is not None:
            ctx.add(
                block.origin,
                "monitor-duplicate",
                f"two Monitors select the same monitor ({kind}: {value}), "
                f"the first is at {previous}",
                "a monitor is named by one Monitor block",
            )
        else:
            ctx.selectors[(kind, value)] = here
    return MonitorDef(
        name=name,
        origin=here,
        index=index,
        connector=connector,
        description=description,
        surfaces=tuple(surfaces),
        popups=tuple(taken.popups),
        frames=tuple(frames),
    )


class _Surfaces:
    """What a Monitor's ``Children`` hold, in the order written: the surfaces of its own file and
    those of every file imported at the position of the ``Import``."""

    def __init__(self) -> None:
        self.surfaces: list[BarDef | PanelDef] = []
        self.popups: list[PopupDef] = []
        self.frames: list[FrameDef] = []


def _surface_entries(ctx: _Ctx, entries: Iterable[object], into: _Surfaces) -> None:
    """The entries of a Monitor's ``Children``, or of an imported shell file's root: surface
    blocks and ``Import`` of other shell files."""
    for child in entries:
        if isinstance(child, Block):
            if child.type == "Bar":
                bar = _bar(ctx, child)
                if bar is not None:
                    into.surfaces.append(bar)
            elif child.type == "Panel":
                panel = _panel(ctx, child)
                if panel is not None:
                    into.surfaces.append(panel)
            elif child.type == "Popup":
                popup = _popup(ctx, child)
                if popup is not None:
                    into.popups.append(popup)
            elif child.type == "Frame":
                frame = _frame(ctx, child)
                if frame is not None and into.frames:
                    ctx.add(
                        child.origin,
                        "frame-duplicate",
                        f"Monitor has a second Frame ({frame.name}); the first is "
                        f"{into.frames[0].name}",
                        "a Monitor has one Frame",
                    )
                elif frame is not None:
                    into.frames.append(frame)
            elif child.type == "Monitor" and len(ctx.chain) > 1:
                ctx.add(
                    child.origin,
                    "import-monitor",
                    "an imported shell file holds surface blocks, not a Monitor",
                    "the Monitor that imports the file chooses the monitor",
                )
            else:
                ctx.unknown(child.origin, child.type, list(_SURFACES), "surface")
        elif isinstance(child, Property) and child.key == "Import":
            _import_shells(ctx, child, into)
        elif isinstance(child, Property):
            ctx.unknown(child.key_origin, child.key, list(_SURFACES), "surface")
        elif isinstance(child, tess_dl.If | tess_dl.For):
            ctx.not_built(child.origin, "If and For")


def _import_shells(ctx: _Ctx, entry: Property, into: _Surfaces) -> None:
    """``Import: Top_Shell.tdl`` (one file or a list) in a Monitor's ``Children``: the surfaces of
    each file, read as if written here, in this order (Shell File > Structure, D22). A file is
    imported once into a shell, because a surface's ``Name`` is unique across it."""
    if not ctx.follow_imports:
        return  # a file read alone (nothing imports it yet): the importing shell reads its imports
    value = entry.value
    items = list(value.items) if isinstance(value, tess_dl.List) else [value]
    for item in items:
        text = item.value if isinstance(item, tess_dl.String) else getattr(item, "text", None)
        where = item.origin or entry.value_origin
        if not isinstance(text, str):
            ctx.add(where, "bad-value", "Import names a file", "write a file name")
            continue
        if not text.endswith("_Shell.tdl"):
            ctx.add(
                where,
                "import-misplaced",
                f"Import: {text} is not a shell file, and a Monitor's Children import shell files",
                "a module is imported in a surface's Children; a shell file ends in _Shell.tdl",
            )
            continue
        try:
            if ctx.import_shell is None or ctx.path is None:
                raise ImportMissing(text)
            imported = ctx.import_shell(ctx.path, text)
        except PathOutsideConfig as exc:
            ctx.outside(where, exc)
            continue
        except ImportMissing as exc:
            ctx.add(
                where,
                "import-not-found",
                f"Import: {text} names a file that does not exist: {exc.tried}",
                "a path is relative to the file that writes the Import",
            )
            continue
        except ImportBroken as exc:
            ctx.findings.extend(exc.findings)
            ctx.add(
                where,
                "import-failed",
                f"Import: {text} could not be read; the findings in that file say why",
                "",
            )
            continue
        here = ctx.origin(entry.key_origin)
        for i, (identity, _) in enumerate(ctx.chain):
            if identity == imported.identity:
                circle = [name for _, name in ctx.chain[i:]] + [imported.name]
                ctx.add(
                    where,
                    "import-cycle",
                    f"shell files import each other in a circle: {' -> '.join(circle)}",
                    "remove one of the imports",
                )
                break
        else:
            first = ctx.imported.get(imported.identity)
            if first is not None:
                ctx.add(
                    where,
                    "import-twice",
                    f"{imported.name} is imported twice, first at {first}",
                    "a surface's Name is unique across the shell, so a file of surfaces is "
                    "imported once; give each Monitor its own file",
                )
                continue
            ctx.imported[imported.identity] = here
            _surface_entries(ctx.for_import(imported), imported.document.root.entries, into)


def _host_melds(
    ctx: _Ctx, surfaces: list[BarDef | PanelDef], frames: list[FrameDef]
) -> tuple[list[BarDef | PanelDef], list[FrameDef]]:
    """A Panel with ``Meld: true`` is drawn inside its Frame's surface, so it moves from the
    Monitor's surfaces to the ``melds`` of the Frame it names."""
    kept: list[BarDef | PanelDef] = []
    hosted: dict[str, list[PanelDef]] = {}
    for surface in surfaces:
        if not (isinstance(surface, PanelDef) and surface.meld):
            kept.append(surface)
            continue
        if any(f.name == surface.attach_to for f in frames):
            hosted.setdefault(surface.attach_to or "", []).append(surface)
        else:
            ctx.add(
                surface.origin,
                "meld-target",
                f"Panel {surface.name} has Meld: true but Attach_To {surface.attach_to} is no "
                "Frame of this Monitor",
                "a Panel melds into a Frame of its own Monitor",
            )
    return kept, [
        dataclasses.replace(f, melds=tuple(hosted[f.name])) if f.name in hosted else f
        for f in frames
    ]


def read_shell(
    document: Document,
    file: str,
    read_text: Callable[[str], str],
    modules: Mapping[str, ModuleDef] | None = None,
    import_module: Callable[[str], str | None] | None = None,
    icons: IconSource | None = None,
    resolve_path: Callable[[str], str] | None = None,
    import_shell: ShellImporter | None = None,
    path: Path | None = None,
) -> tuple[ShellDef | None, list[Finding]]:
    """Type a parsed shell file. ``read_text`` reads a file named in the shell file (an SVG's
    ``Source``) and raises ``OSError``; the schema does no I/O of its own. ``resolve_path`` makes
    a path written in the file (an image's ``Source``) absolute. ``modules`` are the known module
    files by call name: a block with such a head is a module call. ``import_shell`` reads the
    shell file an ``Import:`` in a Monitor's ``Children`` names, relative to ``path``, the absolute
    path of this file.

    A root that holds surface blocks and ``Import`` and no ``Monitor`` is a file of surfaces, made
    to be imported (Shell File > Structure, D22). Read alone it is checked block by block and
    follows no import (the shell that imports it does); it has no monitors."""
    ctx = _Ctx(
        file, read_text, modules, import_module, None, icons, resolve_path, import_shell, path
    )
    if path is not None:
        ctx.chain = ((Path(os.path.realpath(path)), file),)
    root = document.root
    if root.type != "Shell":
        ctx.add(
            root.origin,
            "shell-root",
            f"the root block is {root.type}, not Shell",
            "write Shell { }",
        )
        return None, ctx.findings
    monitors: list[MonitorDef] = []
    focus_order: tuple[str, ...] = ()
    if _is_surface_file(root):
        ctx.follow_imports = False
        loose = _Surfaces()
        _surface_entries(ctx, root.entries, loose)
        name = document.metadata.get("Name")
        shell_name = getattr(name, "text", None) or getattr(name, "value", "") or ""
        if any(f.severity == "error" for f in ctx.findings):
            return None, ctx.findings
        surfaces, frames = _host_melds(ctx, loose.surfaces, loose.frames)
        held = MonitorDef(  # what a preview draws: the surfaces as a Monitor on any output
            name=shell_name or "Surfaces",
            origin=ctx.origin(root.origin),
            index="default",
            connector=None,
            description=None,
            surfaces=tuple(surfaces),
            popups=tuple(loose.popups),
            frames=tuple(frames),
        )
        return ShellDef(file, shell_name, (), surfaces_only=True, loose=held), ctx.findings
    for entry in root.entries:
        if isinstance(entry, Block):
            if entry.type == "Monitor":
                monitor = _monitor(ctx, entry)
                if monitor is not None:
                    monitors.append(monitor)
            else:
                ctx.unknown(entry.origin, entry.type, ["Monitor"], "block in Shell")
        elif isinstance(entry, Property) and entry.key == "Import":
            ctx.add(
                entry.key_origin,
                "import-misplaced",
                "Import in Shell is not read: a Monitor's Children import shell files",
                "write Monitor { Children { Import: Top_Shell.tdl } }",
            )
        elif isinstance(entry, Property) and entry.key == "Focus_Order":
            focus_order = _focus_order(ctx, entry)
        elif isinstance(entry, Property):
            ctx.unknown(entry.key_origin, entry.key, ["Monitor", "Focus_Order"], "key in Shell")
    if focus_order:
        _check_focus_order(ctx, root, monitors, focus_order)
    _check_attach(ctx, monitors)
    _check_tooltips(ctx, monitors)
    _check_shortcut_mode(ctx, monitors)
    name = document.metadata.get("Name")
    shell_name = getattr(name, "text", None) or getattr(name, "value", "") or ""
    if any(f.severity == "error" for f in ctx.findings):
        return None, ctx.findings
    return ShellDef(file, shell_name, tuple(monitors), focus_order=focus_order), ctx.findings


def _focus_order(ctx: _Ctx, entry: Property) -> tuple[str, ...]:
    """``Focus_Order: [Top_Bar, Launcher]``: surface names, one or a list."""
    value = entry.value
    items = list(value.items) if isinstance(value, tess_dl.List) else [value]
    out: list[str] = []
    for item in items:
        name = item.text if isinstance(item, tess_dl.Word | tess_dl.String) else None
        if name is None:
            ctx.add(
                entry.value_origin,
                "bad-value",
                "Focus_Order is a surface Name or a list of them",
                "write Focus_Order: [Top_Bar, Launcher]",
            )
            return ()
        if name in out:
            ctx.add(entry.value_origin, "bad-value", f"Focus_Order names {name} twice", "")
            return ()
        out.append(name)
    return tuple(out)


def _check_focus_order(
    ctx: _Ctx, root: Block, monitors: Sequence[MonitorDef], order: tuple[str, ...]
) -> None:
    """A name in ``Focus_Order`` that no surface has is a warning with the nearest names: the
    surface may be one a reload brings or an import adds, so the shell still starts."""
    known = surface_names(monitors)
    entry = next(
        (e for e in root.entries if isinstance(e, Property) and e.key == "Focus_Order"), None
    )
    for name in order:
        if name not in known:
            close = nearest(name, known)
            ctx.add(
                entry.value_origin if entry is not None else root.origin,
                "focus-order-unknown",
                f"Focus_Order names {name}, and no surface has that Name",
                f"did you mean {', '.join(close)}?"
                if close
                else f"the surfaces: {', '.join(known)}",
                "warning",
            )


def _is_surface_file(root: Block) -> bool:
    """A shell file whose root holds surfaces (or imports) and no Monitor: a file to import."""
    kinds = [
        e.type if isinstance(e, Block) else e.key if isinstance(e, Property) else ""
        for e in root.entries
    ]
    return "Monitor" not in kinds and any(k in (*_SURFACES, "Import") for k in kinds)


def _check_attach(ctx: _Ctx, monitors: list[MonitorDef]) -> None:
    """``Attach_To`` names a Bar, a Panel or a module used in a Bar, of the same Monitor; a Panel
    has one target, a target has one attached Panel, and a chain of attached Panels ends at a
    surface that is placed."""
    home: dict[str, tuple[MonitorDef, BarDef | PanelDef]] = {}
    places: dict[str, MonitorDef] = {}  # every name a Panel may attach to, and its Monitor
    for monitor in monitors:
        for surface in monitor.surfaces:
            home[surface.name] = (monitor, surface)
            places[surface.name] = monitor
            if isinstance(surface, BarDef):
                for use in use_names(surface.children):
                    places[use] = monitor
    taken: dict[str, PanelDef] = {}
    frames = {f.name for monitor in monitors for f in monitor.frames}
    for monitor in monitors:
        for panel in monitor.surfaces:
            if not isinstance(panel, PanelDef) or not panel.attach_to:
                continue
            target = panel.attach_to
            if target in frames:
                ctx.add(
                    panel.origin,
                    "not-built",
                    f"Attach_To the Frame {target} (melding a Panel into a Frame) is {_NOT_BUILT}",
                    "attach the Panel to a Bar, or place it with Anchor and Inset",
                )
            elif target == panel.name:
                ctx.add(
                    panel.origin, "attach-self", f"Panel {panel.name} is attached to itself", ""
                )
            elif target not in places:
                ctx.add(
                    panel.origin,
                    "attach-unknown",
                    f"Attach_To names {target}, which is no Bar, Panel or module used in a Bar",
                    "the names here are: " + ", ".join(sorted(places)),
                )
            elif places[target] is not monitor:
                ctx.add(
                    panel.origin,
                    "attach-other-monitor",
                    f"{target} is on Monitor {places[target].name}, Panel {panel.name} on "
                    f"{monitor.name}",
                    "a Panel attaches to a surface of its own Monitor",
                )
            elif target in taken:
                ctx.add(
                    panel.origin,
                    "attach-duplicate",
                    f"{target} already has Panel {taken[target].name} attached "
                    f"({taken[target].origin})",
                    "a target has one attached Panel",
                )
            else:
                taken[target] = panel
    for monitor in monitors:
        for panel in monitor.surfaces:
            seen = {panel.name}
            at = panel
            while isinstance(at, PanelDef) and at.attach_to in home and at.attach_to not in seen:
                seen.add(at.attach_to)
                at = home[at.attach_to][1]
            if isinstance(at, PanelDef) and at.attach_to in seen and at.attach_to in home:
                ctx.add(
                    panel.origin,
                    "attach-cycle",
                    f"Panel {panel.name} is attached in a circle: {' > '.join(sorted(seen))}",
                    "a chain of attached Panels must end at a Bar or an anchored Panel",
                )
                break


def _param_decls(ctx: _Ctx, block: Block) -> dict[str, ParamDecl]:
    out: dict[str, ParamDecl] = {}
    for entry in block.entries:
        if not isinstance(entry, Block):
            if isinstance(entry, Property):
                ctx.add(
                    entry.key_origin,
                    "bad-key",
                    f"Params holds one block per param, not the key {entry.key}",
                    "write text { Type: string }",
                )
            continue
        if entry.type in out:
            ctx.add(entry.origin, "name-duplicate", f"the param {entry.type} is declared twice")
            continue
        type_word: str | None = None
        default: m.Value | None = None
        default_prop: Property | None = None
        for sub in entry.entries:
            if isinstance(sub, Property) and sub.key == "Type":
                type_word = sub.value.text if isinstance(sub.value, tess_dl.Word) else None
                if type_word not in PARAM_TYPES:
                    ctx.add(
                        sub.value_origin,
                        "bad-value",
                        f"a param type is one of {', '.join(PARAM_TYPES)}",
                        f"{', '.join(nearest(str(type_word), PARAM_TYPES))}?" if type_word else "",
                    )
                    type_word = None
            elif isinstance(sub, Property) and sub.key == "Default":
                default_prop = sub
            elif isinstance(sub, Property):
                ctx.unknown(sub.key_origin, sub.key, ["Type", "Default"], "key of a param")
        if type_word is None:
            if not any(isinstance(s, Property) and s.key == "Type" for s in entry.entries):
                ctx.add(
                    entry.origin,
                    "missing-key",
                    f"the param {entry.type} needs a Type",
                    "write Type: string",
                )
            continue
        if default_prop is not None:
            try:
                default = coerce(
                    _PARAM_KINDS[type_word], default_prop.value, ctx.origin(default_prop.key_origin)
                )
                if type_word == "path" and isinstance(default, m.Text) and default.value:
                    # a call's path is made absolute (``_param_value``); so is the default
                    default = m.Text(ctx.resolve_path(default.value), origin=default.origin)
            except ValueProblem as exc:
                ctx.problem(default_prop.value_origin, "Default", exc)
            except PathOutsideConfig as exc:
                ctx.outside(default_prop.value_origin, exc)
        out[entry.type] = ParamDecl(entry.type, type_word, default, ctx.origin(entry.origin))
    return out


def read_module(
    document: Document,
    file: str,
    modules: Mapping[str, ModuleDef] | None = None,
    import_module: Callable[[str], str | None] | None = None,
    load_style: Callable[[str], StyleDef | None] | None = None,
    icons: IconSource | None = None,
    read_text: Callable[[str], str] | None = None,
    resolve_path: Callable[[str], str] | None = None,
) -> tuple[ModuleDef | None, list[Finding]]:
    """Type a parsed ``<Name>_Module.tdl``: ``Module { Params { } Children { } }``, or a single
    layout block written directly in the root (Module File > Structure). ``read_text`` and
    ``resolve_path`` are as for :func:`read_shell`: a module that calls another with an icon or an
    image file names it relative to its own file."""
    ctx = _Ctx(
        file, read_text or (lambda _: ""), modules, import_module, load_style, icons, resolve_path
    )
    ctx.in_module = True
    root = document.root
    if root.type != "Module":
        ctx.add(
            root.origin,
            "module-root",
            f"the root block is {root.type}, not Module",
            "write Module { }",
        )
        return None, ctx.findings
    name_entry = document.metadata.get("Name")
    name = getattr(name_entry, "text", None) or getattr(name_entry, "value", None)
    if not isinstance(name, str) or not _NAME.match(name):
        ctx.add(root.origin, "bad-name", "a module's Name must be letters, digits and _", "")
        return None, ctx.findings
    params: dict[str, ParamDecl] = {}
    children: list[Child] = []
    style: StyleDef | None = None
    style_seen = False
    style_file = ""
    receives: dict[str, tuple[str, m.Origin]] = {}
    events: dict[str, str] = {}
    values: dict[str, ValueDecl] = {}
    manifest: Manifest | None = None
    for entry in root.entries:
        if isinstance(entry, Block):
            if entry.type == "Values":
                values = _value_decls(ctx, entry)
            elif entry.type == "Events":
                events = _event_decls(ctx, entry)
            elif entry.type == "Params":
                params = _param_decls(ctx, entry)
            elif entry.type == "Manifest":
                if manifest is not None:
                    ctx.add(entry.origin, "manifest-duplicate", "a module has one Manifest", "")
                manifest = _manifest(ctx, entry)
            elif entry.type == "Receives":
                receives = _receives(ctx, entry)
            elif entry.type == "Children":
                children.extend(_children(ctx, entry, lambda b: _block(ctx, b)))
            elif entry.type == "Style":
                if style_seen:
                    ctx.add(entry.origin, "style-duplicate", "a module has one Style", "")
                style_seen = True
                style = _style_def(ctx, entry)
            else:
                node = _block(ctx, entry)
                if node is not None:
                    children.append(node)
        elif isinstance(entry, Property):
            if entry.key == "Style":
                text = getattr(entry.value, "text", None) or getattr(entry.value, "value", None)
                if style_seen:
                    ctx.add(entry.key_origin, "style-duplicate", "a module has one Style", "")
                style_seen = True
                if not isinstance(text, str):
                    ctx.add(entry.value_origin, "bad-value", "Style names a file", "")
                elif ctx.load_style is None:
                    ctx.not_built(entry.key_origin, "a Style file here")
                else:
                    style_file = text
                    try:
                        style = ctx.load_style(text)
                    except PathOutsideConfig as exc:
                        ctx.outside(entry.value_origin, exc)
                        style = None
                    else:
                        if style is None:
                            ctx.add(
                                entry.value_origin,
                                "style-not-found",
                                f"the style file {text} could not be read",
                                "a path is relative to the module file; the findings above say why",
                            )
            elif entry.key == "Import":
                ctx.not_built(entry.key_origin, "Import")
            else:
                ctx.unknown(
                    entry.key_origin,
                    entry.key,
                    ["Params", "Manifest", "Children", "Style"],
                    "key in Module",
                )
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")
    if len(children) != 1 and not any(f.severity == "error" for f in ctx.findings):
        ctx.add(
            root.origin,
            "missing-key",
            "a module has one layout root",
            "write one block in Module { }",
        )
    styled = apply_style(
        tuple(children),
        style,
        lambda origin, rule, message, hint: ctx.add(origin, rule, message, hint),
    )
    if any(f.severity == "error" for f in ctx.findings):
        return None, ctx.findings
    parts = tuple(ctx.parts)
    if _holds_field(styled) and "placeholder" not in parts:
        parts = (*parts, "placeholder")  # every TextField has the part ``::placeholder``
    receives = _check_receives(ctx, receives, styled)
    if any(f.severity == "error" for f in ctx.findings):
        return None, ctx.findings
    definition = ModuleDef(
        name,
        file,
        ctx.origin(root.origin),
        params,
        styled,
        style_file,
        parts,
        receives,
        events,
        values,
        manifest,
    )
    return definition, ctx.findings


def _value_decls(ctx: _Ctx, block: Block) -> dict[str, ValueDecl]:
    """``Values { percent { Type: number, Description: "The charge, 0 to 100." } }``: the values a
    module sends, which its slots read by name. A ``list`` or ``map`` may describe the keys of its
    entries in ``Fields { summary { Type: string } }`` (one level)."""
    out: dict[str, ValueDecl] = {}
    for entry in block.entries:
        if not isinstance(entry, Block):
            ctx.add(
                getattr(entry, "origin", block.origin),
                "bad-value",
                "Values holds blocks: percent { Type: number }",
                "",
            )
            continue
        if not _NAME.match(entry.type) or entry.type in out:
            ctx.add(entry.origin, "bad-name", f"{entry.type} is not a name of a value", "")
            continue
        decl = _value_decl(ctx, entry, allow_fields=True)
        if decl is not None:
            out[entry.type] = decl
    return out


def _value_decl(ctx: _Ctx, block: Block, allow_fields: bool) -> ValueDecl | None:
    kind, text = "", ""
    fields: dict[str, tuple[str, str]] = {}
    for item in block.entries:
        if isinstance(item, Property) and item.key == "Type":
            kind = str(getattr(item.value, "text", None) or getattr(item.value, "value", ""))
        elif isinstance(item, Property) and item.key == "Description":
            value = getattr(item.value, "value", None)
            text = value if isinstance(value, str) else ""
        elif isinstance(item, Block) and item.type == "Fields" and allow_fields:
            for field_block in item.entries:
                if isinstance(field_block, Block):
                    sub = _value_decl(ctx, field_block, allow_fields=False)
                    if sub is not None:
                        fields[field_block.type] = (sub.type, sub.doc)
        else:
            ctx.add(
                getattr(item, "key_origin", None) or getattr(item, "origin", block.origin),
                "unknown-key",
                "a value has Type, Description and (a list or map) Fields",
                "",
            )
    if kind not in VALUE_TYPES:
        ctx.add(
            block.origin,
            "bad-value",
            f"{block.type}: Type is one of {', '.join(VALUE_TYPES)}",
            "",
        )
        return None
    return ValueDecl(kind, text, fields)


MANIFEST_NEEDS = ("Commands", "Services", "Compositor")
MANIFEST_CAPABILITIES = ("Network", "Process", "Files")
COMPOSITORS = ("ANY", "KWIN")


def _text_list(ctx: _Ctx, entry: Property, what: str) -> tuple[str, ...]:
    """A list of plain text for a Manifest key (a bad item is a finding and is left out)."""
    value = entry.value
    items = value.items if isinstance(value, tess_dl.List) else None
    if items is None:
        ctx.add(
            entry.value_origin, "bad-value", f"{what} is a list of text", f'write {what}: ["x"]'
        )
        return ()
    out: list[str] = []
    for item in items:
        text = item.value if isinstance(item, tess_dl.String) else None
        if not text or "\n" in text or len(text) > 200:
            ctx.add(
                entry.value_origin, "bad-value", f"{what} holds text of 1 to 200 characters", ""
            )
            continue
        out.append(text)
    return tuple(out)


def _manifest(ctx: _Ctx, block: Block) -> Manifest:
    """``Manifest { Needs { Commands, Services, Compositor }, Capabilities { Network, Process,
    Files } }`` (Module Manifest): declared names, never enforced. An unknown key is an error."""
    commands: tuple[str, ...] = ()
    services: tuple[str, ...] = ()
    compositor = "ANY"
    flags = {"Network": False, "Process": False}
    files: tuple[str, ...] = ()
    for part in block.entries:
        if not isinstance(part, Block) or part.type not in ("Needs", "Capabilities"):
            ctx.unknown(
                getattr(part, "key_origin", None) or getattr(part, "origin", block.origin),
                str(getattr(part, "key", None) or getattr(part, "type", "?")),
                ["Needs", "Capabilities"],
                "block in Manifest",
            )
            continue
        allowed = list(MANIFEST_NEEDS if part.type == "Needs" else MANIFEST_CAPABILITIES)
        for entry in part.entries:
            if not isinstance(entry, Property) or entry.key not in allowed:
                ctx.unknown(
                    getattr(entry, "key_origin", None) or getattr(entry, "origin", part.origin),
                    str(getattr(entry, "key", None) or getattr(entry, "type", "?")),
                    allowed,
                    f"key in {part.type}",
                )
            elif entry.key == "Commands":
                commands = _text_list(ctx, entry, "Commands")
            elif entry.key == "Services":
                services = _text_list(ctx, entry, "Services")
            elif entry.key == "Files":
                files = _text_list(ctx, entry, "Files")
            elif entry.key == "Compositor":
                text = getattr(entry.value, "text", None)
                if text in COMPOSITORS:
                    compositor = text
                else:
                    ctx.add(
                        entry.value_origin,
                        "bad-value",
                        f"Compositor is one of {', '.join(COMPOSITORS)}",
                        "",
                    )
            else:  # Network, Process
                text = getattr(entry.value, "text", None)
                if text in ("true", "false"):
                    flags[entry.key] = text == "true"
                else:
                    ctx.add(entry.value_origin, "bad-value", f"{entry.key} is true or false", "")
    return Manifest(commands, services, compositor, flags["Network"], flags["Process"], files)


def _event_decls(ctx: _Ctx, block: Block) -> dict[str, str]:
    """``Events { Finished { Description: "The timer reached zero" } }``: the events a module may
    raise. A name is a capitalized word that no built-in event (``On_Click``...) already has."""
    out: dict[str, str] = {}
    for entry in block.entries:
        if not isinstance(entry, Block):
            ctx.add(
                getattr(entry, "origin", block.origin),
                "bad-value",
                'Events holds blocks: Finished { Description: "..." }',
                "",
            )
            continue
        if not _NAME.match(entry.type) or not entry.type[0].isupper():
            ctx.add(
                entry.origin, "bad-name", f"{entry.type} is not an event name", "write Finished"
            )
            continue
        if f"On_{entry.type}" in blocks.EVENT_KEYS:
            ctx.add(
                entry.origin,
                "event-clash",
                f"On_{entry.type} is a built-in event of the shell",
                "choose another name",
            )
            continue
        text = ""
        for item in entry.entries:
            if isinstance(item, Property) and item.key == "Description":
                value = getattr(item.value, "value", None)
                text = value if isinstance(value, str) else ""
            else:
                ctx.add(
                    getattr(item, "key_origin", None) or getattr(item, "origin", entry.origin),
                    "unknown-key",
                    "an event has a Description",
                    "",
                )
        out[entry.type] = text
    return out


def _receives(ctx: _Ctx, block: Block) -> dict[str, tuple[str, m.Origin]]:
    """``Receives { On_Changed: Field, On_Submit: Field }``: which block of the module's layout
    each event written on a call goes to (a name is a block's ``Name``)."""
    out: dict[str, tuple[str, m.Origin]] = {}
    for entry in block.entries:
        if not isinstance(entry, Property):
            ctx.unknown(
                getattr(entry, "origin", block.origin),
                getattr(entry, "type", "?"),
                ["On_..."],
                "entry in Receives",
            )
        elif not entry.key.startswith("On_"):
            ctx.add(
                entry.key_origin,
                "bad-key",
                f"{entry.key} is not an event: Receives names events (On_Changed) and the block "
                "that raises each",
                "write On_Changed: Field",
            )
        elif entry.key in out:
            ctx.add(
                entry.key_origin,
                "receives-duplicate",
                f"{entry.key} is written twice in Receives",
                "an event goes to one block",
            )
        else:
            word = entry.value.text if isinstance(entry.value, tess_dl.Word) else None
            if word is None or not _NAME.match(word):
                ctx.add(
                    entry.value_origin,
                    "bad-name",
                    f"Receives names a block by its Name (letters, digits and _): {entry.value!r}",
                    "write On_Changed: Field",
                )
            else:
                out[entry.key] = (word, ctx.origin(entry.key_origin))
    return out


def _blocks_named(children: Sequence[Child], found: dict[str, list[m.Node]]) -> None:
    for node in children:
        if isinstance(node, m.Node):
            if node.name is not None:
                found.setdefault(node.name, []).append(node)
            _blocks_named(node.children, found)
        elif isinstance(node, m.IfNode):
            _blocks_named(node.body, found)
            _blocks_named(node.else_body or (), found)
        elif isinstance(node, m.ForNode):
            _blocks_named(node.body, found)


def _check_receives(
    ctx: _Ctx, receives: dict[str, tuple[str, m.Origin]], layout: Sequence[Child]
) -> dict[str, tuple[str, m.Origin]]:
    """Each target is one block of the layout that raises its event (read once, here, not on every
    call): no such block, or a block that does not raise it, is an error (two blocks of one Name
    are refused anyway: a Name is unique)."""
    if not receives:
        return receives
    found: dict[str, list[m.Node]] = {}
    _blocks_named(layout, found)
    for event, (target, origin) in receives.items():
        nodes = found.get(target, [])
        if not nodes:
            ctx.add(
                origin,
                "receives-unknown",
                f"Receives sends {event} to {target}, which is no block of the layout",
                "name a block with Name: in the layout",
            )
        elif not event_raised(nodes[0], event):
            raised = blocks.BLOCK_EVENTS.get(nodes[0].kind, ())
            ctx.add(
                origin,
                "receives-event",
                f"{target} is a {nodes[0].kind}, which does not raise {event}",
                f"it raises: {', '.join(raised)}" if raised else "it raises no event",
            )
    return receives


def event_raised(node: m.Node, event: str) -> bool:
    """Whether the block ``node`` raises ``event`` (the rule a call's handler is checked by)."""
    if event not in blocks.BLOCK_EVENTS.get(node.kind, ()):
        return False
    needs = blocks.CONTROL_EVENTS.get(event)
    return (
        needs is None
        or node.kind not in blocks.CONTROL_KINDS
        or any(k in node.props for k in needs)
    )


def _holds_field(children: Sequence[Child]) -> bool:
    for node in children:
        if isinstance(node, m.Node):
            if node.kind == m.FIELD or _holds_field(node.children):
                return True
        elif isinstance(node, m.IfNode):
            if _holds_field(node.body) or _holds_field(node.else_body or ()):
                return True
        elif isinstance(node, m.ForNode) and _holds_field(node.body):
            return True
    return False


def read_module_params(document: Document, file: str) -> ModuleDef | None:
    """A module's call name and params only, with no layout: the first of two passes, so a layout
    can call any module whatever the order of the files (the findings are the second pass's)."""
    ctx = _Ctx(file, lambda _: "")
    root = document.root
    name_entry = document.metadata.get("Name")
    name = getattr(name_entry, "text", None) or getattr(name_entry, "value", None)
    if root.type != "Module" or not isinstance(name, str) or not _NAME.match(name):
        return None
    params: dict[str, ParamDecl] = {}
    for entry in root.entries:
        if isinstance(entry, Block) and entry.type == "Params":
            params = _param_decls(ctx, entry)
    return ModuleDef(name, file, ctx.origin(root.origin), params, ())


def read_shortcut_handler(
    block: Block, file: str, modules: Mapping[str, ModuleDef]
) -> tuple[m.Handler | None, list[Finding]]:
    """The handler of a ``Shortcuts`` block entry (``Volume_Up { Keys: "...", Action: Call,
    Target: "Audio.step", delta: 5 }``, Global Shortcuts > Action Names and Forms): the form of
    Events and Actions > A Handler, with ``Keys`` beside it. A key press has no event and no value,
    so a ``<| |>`` argument is refused; the checks of the ``Call`` target are those of any other
    ``Call``."""
    ctx = _Ctx(file, lambda p: "", modules)
    handler = _action_handler(ctx, block.type, block.origin, block, skip=("Keys",))
    if handler is not None and handler.slots:
        slot = next(iter(handler.slots))
        ctx.add(
            block.origin,
            "bad-value",
            f"{block.type}: {slot} is a <| |> slot, and a key press has no event or value to read",
            "write the argument as a plain value",
        )
        return None, ctx.findings
    return handler, ctx.findings
