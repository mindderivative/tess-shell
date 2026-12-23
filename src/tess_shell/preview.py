"""The preview model: what the shell would show for a configuration, as plain data.

``preview(config, overrides, outputs)`` reads the configuration with the shell's own pipeline
(``scan``, the look, the placement of every Bar and Panel) and returns a :class:`PreviewModel`: the
outputs, the Monitor blocks and the outputs they land on, every surface with its anchor, size,
margin, exclusive zone and layer, the area left for windows (the desktop) of each output, the
theme's tokens, the module slots of each surface as placeholders (no live data) and the findings
``check`` would print. A tool that draws a mockup (the configuration app) uses it and holds none of
these rules itself.

Nothing here opens a window, touches the compositor or imports a toolkit. ``overrides`` maps a
file's path to the text an editor holds for it: the preview reads that text instead of the disk's,
for a file that does not exist yet as well. A configuration with errors still gives what resolves:
the findings say what did not, and a surface that gets no geometry has a ``status`` that says why.

The shape of ``to_dict()`` is documented by ``describe()`` (also the ``preview`` entry of the
schema export) and versioned by ``PREVIEW_VERSION`` (``schema/preview_shape.py``): a key is added
without a bump, a key is changed or removed with one."""

from __future__ import annotations

import dataclasses
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tess_dl

from tess_shell.appearance import Appearance
from tess_shell.binder import model as m
from tess_shell.binder.build import Entry
from tess_shell.config import overlay
from tess_shell.config.settings import load_settings
from tess_shell.model.look import apply_rules
from tess_shell.preview_measure import Measured, rect_of, union
from tess_shell.preview_measure import measure as measure_tree
from tess_shell.scanner import Scan, build_look, scan
from tess_shell.schema.findings import Finding
from tess_shell.schema.model import (
    BarDef,
    FrameDef,
    ModuleDef,
    MonitorDef,
    PanelDef,
    PopupDef,
    ShellDef,
)
from tess_shell.schema.preview_shape import PREVIEW_VERSION, describe
from tess_shell.surfaces.bar import Geometry, body_rect, surface_rect
from tess_shell.surfaces.frame import _thickness, meld_spec
from tess_shell.surfaces.manager import _body_extra, _place, assign

Json = dict[str, Any]
_OPPOSITE = {"top": "bottom", "bottom": "top", "left": "right", "right": "left"}
_MARGIN_AT = {"top": 0, "right": 1, "bottom": 2, "left": 3}


@dataclass(frozen=True, slots=True)
class VirtualOutput:
    """An output to preview on: a name a ``Monitor`` can select (``Connector``), its size in
    logical pixels and its scale."""

    name: str = "Preview-1"
    width: int = 1920
    height: int = 1080
    scale: float = 1.0
    description: str = ""


@dataclass(frozen=True, slots=True)
class PreviewModel:
    """The result; ``to_dict()`` is the plain-data form a drawing tool reads."""

    findings: tuple[Finding, ...] = ()
    outputs: tuple[VirtualOutput, ...] = ()
    appearance: Json = field(default_factory=dict)
    tokens: Json = field(default_factory=dict)
    shell: Json | None = None
    monitors: tuple[Json, ...] = ()
    surfaces: tuple[Json, ...] = ()
    popups: tuple[Json, ...] = ()
    desktop: tuple[Json, ...] = ()
    shells: tuple[Json, ...] = ()

    def to_dict(self) -> Json:
        return {
            "preview_version": PREVIEW_VERSION,
            "findings": [_finding(f) for f in self.findings],
            "outputs": [
                {
                    "name": o.name,
                    "width": o.width,
                    "height": o.height,
                    "scale": o.scale,
                    "description": o.description,
                }
                for o in self.outputs
            ],
            "appearance": self.appearance,
            "tokens": self.tokens,
            "shell": self.shell,
            "monitors": list(self.monitors),
            "surfaces": list(self.surfaces),
            "popups": list(self.popups),
            "desktop": list(self.desktop),
            "shells": list(self.shells),
        }


def preview(
    config: Path,
    overrides: Mapping[Path, str] | None = None,
    outputs: Sequence[VirtualOutput] = (VirtualOutput(),),
    appearance: Appearance | None = None,
    shell: Path | str | None = None,
    shells: Sequence[Path | str] | None = None,
    measure: bool | Sequence[str] = False,
) -> PreviewModel:
    """What ``config`` (a configuration folder) would show on ``outputs``, with ``overrides``
    (path -> text) read instead of the files. Never raises for a configuration error: an
    unreadable ``settings.tdl`` gives the findings and nothing else.

    Which shell file: by default the main shell. ``shell`` names one other shell file to show
    instead, ``shells`` several at once (a path, or the file's name as ``findings`` write it,
    ``Shells/Bar_Shell.tdl``). Every monitor, surface, popup and desktop entry carries a ``shell``
    tag, and the desktop area is worked out for each shell alone: the real shell runs one main
    shell, so showing several is a mockup convenience. A file of surfaces made to be imported
    (no ``Monitor``) is shown as one Monitor on every output.

    ``measure``: ``False`` (the default) gives the sizes the files declare. ``True``, or a list of
    surface and Popup names, also lays those out with the shell's binder in a headless window (no
    compositor, no module running; 50 to 150 ms a surface): every block of a measured surface gets
    a ``layout`` rectangle in the surface body's own pixels, a surface the content sizes gets its
    real ``rect``, and ``measured`` says so. A surface that cannot be laid out stays as declared
    and ``findings`` has a ``preview-measure-failed`` warning."""
    config = Path(config)
    with overlay.overlaid(overrides or {}):
        settings, found = load_settings(config)
        if settings is None:
            return PreviewModel(findings=tuple(found), outputs=tuple(outputs))
        result = scan(settings, config)
        findings = [*found, *result.findings]
        try:
            look = build_look(result, settings, appearance or Appearance())
        except KeyError:  # the theme or a stylesheet is missing: the scan has said so
            look = None
    wanted = list(shells) if shells else ([shell] if shell else [])
    chosen: list[tuple[Path, ShellDef]] = []
    if wanted:
        for item in wanted:
            found_shell = _find_shell(result, config, item)
            if found_shell is None:
                findings.append(
                    Finding(
                        str(item),
                        1,
                        1,
                        "warning",
                        "preview-shell-unknown",
                        f"{item} is no shell file of this configuration",
                        "the files are listed by list_shells()",
                    )
                )
            elif found_shell not in chosen:
                chosen.append(found_shell)
    elif settings.main_shell_path is not None and settings.main_shell_path in result.shells:
        chosen = [(settings.main_shell_path, result.shells[settings.main_shell_path])]
    tokens = _tokens(look)
    state: Json = {
        "scheme": look.appearance.scheme if look else "default",
        "density": look.appearance.density if look else settings.appearance.density.lower(),
        "theme": settings.appearance.theme,
        "stylesheets": list(settings.appearance.stylesheets),
    }
    listing = _shell_list(result, settings, {path for path, _ in chosen})
    if not chosen:
        return PreviewModel(
            tuple(findings),
            tuple(outputs),
            state,
            tokens,
            None,
            (),
            (),
            (),
            _desktop(outputs, [], None),
            listing,
        )
    ctx = _Ctx(
        result,
        look,
        measure if isinstance(measure, bool) else frozenset(measure),
        look.appearance.density if look else settings.appearance.density.lower(),
        findings,
        config,
        overrides,
    )
    monitors: list[Json] = []
    surfaces: list[Json] = []
    popups: list[Json] = []
    desktop: list[Json] = []
    for _path, one in chosen:
        tag = {"name": one.name, "file": one.file}
        held = one.monitors or ((one.loose,) if one.loose is not None else ())
        got_m, got_s, got_p, reserved = _monitors(held, outputs, ctx)
        for entry in (*got_m, *got_s, *got_p):
            entry["shell"] = tag
        monitors += got_m
        surfaces += got_s
        popups += got_p
        desktop += _desktop(outputs, reserved, tag)
    first = chosen[0][1]
    return PreviewModel(
        tuple(findings),
        tuple(outputs),
        state,
        tokens,
        {"name": first.name, "file": first.file},
        tuple(monitors),
        tuple(surfaces),
        tuple(popups),
        tuple(desktop),
        listing,
    )


def list_shells(config: Path, overrides: Mapping[Path, str] | None = None) -> list[Json]:
    """The shell files of ``config``, for a choice of which to preview: ``file`` (as ``findings``
    write it), ``name``, ``main`` (the one the shell runs), ``surfaces_only`` (a file made to be
    imported: no Monitor) and ``monitors`` (how many Monitor blocks it has). A file that did not
    read (an error) is not listed: ``findings`` of ``preview`` says why."""
    config = Path(config)
    with overlay.overlaid(overrides or {}):
        settings, _found = load_settings(config)
        if settings is None:
            return []
        result = scan(settings, config)
    return list(_shell_list(result, settings, set()))


def _shell_list(result: Scan, settings: Any, selected: set[Path]) -> tuple[Json, ...]:
    return tuple(
        {
            "file": one.file,
            "name": one.name,
            "main": path == settings.main_shell_path,
            "surfaces_only": one.surfaces_only,
            "monitors": len(one.monitors),
            "selected": path in selected,
        }
        for path, one in result.shells.items()
    )


def _find_shell(result: Scan, config: Path, item: Path | str) -> tuple[Path, ShellDef] | None:
    """The shell file ``item`` names: an absolute or config-relative path, or the name of the file
    as the findings write it."""
    text = str(item)
    wanted = {os.path.realpath(text), os.path.realpath(config / text)}
    for path, one in result.shells.items():
        if os.path.realpath(path) in wanted or one.file == text:
            return path, one
    return None


# -- the walk ------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _Ctx:
    scan: Scan
    look: Any
    measure: bool | frozenset[str] = False
    app_level: str = "compact"
    findings: list[Finding] = field(default_factory=list)
    config: Path | None = None
    overrides: Mapping[Path, str] | None = None
    paths: dict[str, dict[tuple[int, int], list[int]]] = field(default_factory=dict)

    def source(self, origin: Any) -> Json | None:
        """Where a block is written: its file, the line and column of its opening and ``path``,
        the entry index at each level from the file's root block (``tess_dl``'s ``Document.at``
        takes it). ``None`` for a block the shell made itself."""
        file = getattr(origin, "file", None)
        if not file or not str(file).endswith(".tdl"):
            return None
        found = self._index(file).get((origin.line, origin.column))
        return {
            "file": file,
            "line": origin.line,
            "column": origin.column,
            "path": found,
        }

    def _index(self, file: str) -> dict[tuple[int, int], list[int]]:
        if file in self.paths:
            return self.paths[file]
        index: dict[tuple[int, int], list[int]] = {}
        self.paths[file] = index
        if self.config is None:
            return index
        try:
            with overlay.overlaid(self.overrides or {}):
                text = overlay.read_bytes(self.config / file).decode("utf-8")
            document = tess_dl.parse(text, path=file).document
        except OSError, UnicodeDecodeError, ValueError:
            return index
        if document is None:
            return index

        def walk(node: Any) -> None:
            for group in (
                getattr(node, "entries", ()),
                getattr(node, "body", ()),
                getattr(node, "else_body", None) or (),
            ):
                for child in group:
                    path = getattr(child, "index_path", None)
                    origin = getattr(child, "origin", None)
                    if (
                        path is not None
                        and origin is not None
                        and not isinstance(child, tess_dl.Property)
                    ):
                        index.setdefault((origin.line, origin.column), list(path))
                        walk(child)

        walk(document.root)
        return index

    def measures(self, name: str) -> bool:
        """Whether the surface (or Popup) ``name`` is to be laid out."""
        if self.look is None:
            return False
        return self.measure is True or (
            isinstance(self.measure, frozenset) and name in self.measure
        )

    def modules(self) -> dict[str, ModuleDef]:
        return {n: mf.definition for n, mf in self.scan.modules.items()}

    def rules(self, children: Sequence[Any]) -> Sequence[Any]:
        """The blocks with the stylesheets' rules folded into their style, as the shell plans
        them."""
        if self.look is None or not self.look.rules:
            return children
        return apply_rules(tuple(children), self.look.rules)

    def module(self, name: str) -> ModuleDef | None:
        found = self.scan.modules.get(name)
        return found.definition if found else None


def _monitors(
    monitors_of: Sequence[MonitorDef], outputs: Sequence[VirtualOutput], ctx: _Ctx
) -> tuple[list[Json], list[Json], list[Json], list[tuple[str, str, float]]]:
    monitors: list[Json] = []
    surfaces: list[Json] = []
    popups: list[Json] = []
    reserved: list[tuple[str, str, float]] = []  # (output, edge, pixels)
    landed = {id(mon): idx for mon, idx in assign(monitors_of, outputs)}
    for monitor in monitors_of:
        indices = landed.get(id(monitor), [])
        monitors.append(
            {
                "name": monitor.name,
                "index": monitor.index,
                "connector": monitor.connector,
                "description": monitor.description,
                "outputs": [outputs[i].name for i in indices],
                "status": "ok" if indices else "skipped: matches no output",
            }
        )
        if not indices:
            ctx.findings.append(
                Finding(
                    monitor.origin.file,
                    monitor.origin.line,
                    monitor.origin.column,
                    "warning",
                    "preview-monitor-skipped",
                    f"Monitor {monitor.name} matches no output, so its surfaces are not shown",
                    "it names "
                    + (
                        f"Connector {monitor.connector}"
                        if monitor.connector
                        else f"Description {monitor.description}"
                        if monitor.description
                        else f"Index {monitor.index}"
                    )
                    + "; the outputs given are "
                    + (", ".join(o.name for o in outputs) or "none"),
                )
            )
        for i in indices:
            out = outputs[i]
            hosts = {
                use: surface.name
                for surface in monitor.surfaces
                if isinstance(surface, BarDef)
                for use in _use_names(surface.children)
            }
            geometries, failed = _place(
                monitor.surfaces, ctx.look, (out.width, out.height), hosts, None, None
            )
            for surface in monitor.surfaces:
                geometry = geometries.get(surface.name)
                if geometry is None:
                    surfaces.append(_failed(surface, monitor, out, failed.get(surface.name, "")))
                    continue
                surfaces.append(_surface(surface, geometry, monitor, out, ctx))
                if surface.visible and getattr(surface, "meld", False) is False:
                    edge = _edge(geometry)
                    if edge and geometry.exclusive_zone > 0:
                        pixels = geometry.exclusive_zone + geometry.margin[_MARGIN_AT[edge]]
                        reserved.append((out.name, edge, pixels))
            for frame in monitor.frames:
                surfaces.append(_frame(frame, monitor, out, ctx))
                if frame.visible:
                    for side, thick, margin in zip(
                        ("left", "top", "right", "bottom"),
                        _thickness(frame),
                        frame.margin,
                        strict=True,
                    ):
                        if thick > 0:
                            reserved.append((out.name, side, thick + margin))
            for popup in monitor.popups:
                popups.append(_popup(popup, monitor, out, ctx))
    return monitors, surfaces, popups, reserved


def _edge(geometry: Geometry) -> str | None:
    """The edge a surface reserves: its ``exclusive_edge``, else the one anchored edge whose
    opposite is not anchored."""
    if geometry.exclusive_edge:
        return geometry.exclusive_edge
    anchors = set(geometry.anchor)
    free = [e for e in anchors if _OPPOSITE.get(e) not in anchors]
    return free[0] if len(free) == 1 else None


def _desktop(
    outputs: Sequence[VirtualOutput], reserved: list[tuple[str, str, float]], tag: Json | None
) -> tuple[Json, ...]:
    """The area of each output that windows get: the output minus the exclusive zones."""
    out: list[Json] = []
    for o in outputs:
        taken = {"top": 0.0, "right": 0.0, "bottom": 0.0, "left": 0.0}
        for name, edge, pixels in reserved:
            if name == o.name and edge in taken:
                taken[edge] += pixels
        width = max(o.width - taken["left"] - taken["right"], 0)
        height = max(o.height - taken["top"] - taken["bottom"], 0)
        out.append(
            {
                "shell": tag,
                "output": o.name,
                "x": _num(taken["left"]),
                "y": _num(taken["top"]),
                "width": _num(width),
                "height": _num(height),
            }
        )
    return tuple(out)


def _surface(
    surface: BarDef | PanelDef,
    geometry: Geometry,
    monitor: MonitorDef,
    out: VirtualOutput,
    ctx: _Ctx,
) -> Json:
    size = (out.width, out.height)
    body = body_rect(geometry, size)
    is_bar = isinstance(surface, BarDef)
    level = surface.density or ctx.app_level
    children = ctx.rules(surface.children)
    at: _At | None = None
    if ctx.measures(surface.name):
        whole = surface_rect(geometry, size)
        window = (
            (geometry.max_size[0] or out.width) if geometry.content[0] else whole.width,
            (geometry.max_size[1] or out.height) if geometry.content[1] else whole.height,
        )
        done = _measure(
            ctx,
            children,
            surface.name,
            window,
            geometry.content,
            geometry.body_margin,
            level,
            body_props=_body_extra(surface, ctx.look),
        )
        if done is not None:
            at = _At(done, done.entries, "")
            if any(geometry.content):
                top, right, bottom, left = geometry.body_margin
                new = (
                    done.body[2] + left + right if geometry.content[0] else geometry.size[0],
                    done.body[3] + top + bottom if geometry.content[1] else geometry.size[1],
                )
                geometry = dataclasses.replace(geometry, size=(int(new[0]), int(new[1])))
                body = body_rect(geometry, size)
    data: Json = {
        "kind": "bar" if is_bar else "panel",
        "name": surface.name,
        "label": f"{'Bar' if is_bar else 'Panel'} ({surface.name})",
        "monitor": monitor.name,
        "output": out.name,
        "status": "ok",
        "visible": surface.visible,
        "layer": surface.layer.lower(),
        "anchor": sorted(geometry.anchor),
        "size": [_num(geometry.size[0]), _num(geometry.size[1])],
        "margin": [_num(v) for v in geometry.margin],
        "exclusive_zone": _num(geometry.exclusive_zone),
        "exclusive_edge": geometry.exclusive_edge,
        "rect": {
            "x": _num(body.x),
            "y": _num(body.y),
            "width": _num(body.width),
            "height": _num(body.height),
        },
        "content_sized": list(geometry.content),
        "measured": at is not None,
        "density": level,
        "warnings": list(geometry.warnings),
        "style": _style(surface.style, ctx),
        "blocks": _blocks(children, ctx, level, at),
    }
    if isinstance(surface, PanelDef):
        data["attach_to"] = surface.attach_to
        data["meld"] = surface.meld
        data["movable"] = surface.movable
        data["animation"] = surface.animation.lower()
        data["hide_after"] = surface.hide_after
        data["keyboard"] = surface.keyboard.lower()
    else:
        data["edge"] = surface.edge.lower()
    return data


def _failed(surface: BarDef | PanelDef, monitor: MonitorDef, out: VirtualOutput, why: str) -> Json:
    return {
        "kind": "bar" if isinstance(surface, BarDef) else "panel",
        "name": surface.name,
        "label": f"{'Bar' if isinstance(surface, BarDef) else 'Panel'} ({surface.name})",
        "monitor": monitor.name,
        "output": out.name,
        "status": f"skipped: {why}" if why else "skipped",
        "visible": surface.visible,
        "layer": surface.layer.lower(),
        "blocks": [],
    }


def _frame(frame: FrameDef, monitor: MonitorDef, out: VirtualOutput, ctx: _Ctx) -> Json:
    def sides(v: Sequence[float]) -> Json:
        return dict(zip(("left", "top", "right", "bottom"), (_num(x) for x in v), strict=True))

    def corners(v: Sequence[float]) -> Json:
        return dict(
            zip(
                ("top_left", "top_right", "bottom_right", "bottom_left"),
                (_num(x) for x in v),
                strict=True,
            )
        )

    def border(b: Any) -> Json | None:
        return None if b is None else {"width": _num(b.width), "color": _plain(b.color, ctx)}

    return {
        "kind": "frame",
        "name": frame.name,
        "label": f"Frame ({frame.name})",
        "monitor": monitor.name,
        "output": out.name,
        "status": "ok",
        "visible": frame.visible,
        "layer": "bottom",
        "thickness": sides(frame.thickness),
        "margin": sides(frame.margin),
        "outer_radius": corners(frame.outer_radius),
        "inner_radius": corners(frame.inner_radius),
        "inner_border": border(frame.inner_border),
        "outer_border": border(frame.outer_border),
        "style": _style(frame.style, ctx),
        "edges": {
            side: _edge_strip(frame, side, e, out, ctx) for side, e in sorted(frame.edges.items())
        },
        "melds": [meld.name for meld in frame.melds],
        "meld_panels": [_meld(frame, meld, out, ctx) for meld in frame.melds],
        "blocks": [],
    }


def _strip(frame: FrameDef, side: str, out: VirtualOutput) -> Json:
    """The band of an ``Edges`` strip: the side's full thickness (its own or the Frame's), along
    the side between the other two bands."""
    t = [frame.thickness[i] + frame.margin[i] for i in range(4)]
    edge = frame.edges[side]
    thick = (
        edge.thickness
        if edge.thickness is not None
        else frame.thickness[("left", "top", "right", "bottom").index(side)]
    )
    if side in ("top", "bottom"):
        rect = (
            t[0],
            t[1] if side == "top" else out.height - thick - t[3],
            out.width - t[0] - t[2],
            thick,
        )
    else:
        rect = (
            t[0] if side == "left" else out.width - thick - t[2],
            t[1],
            thick,
            out.height - t[1] - t[3],
        )
    return dict(zip(("x", "y", "width", "height"), (_num(v) for v in rect), strict=True))


def _edge_strip(frame: FrameDef, side: str, e: Any, out: VirtualOutput, ctx: _Ctx) -> Json:
    rect = _strip(frame, side, out)
    name = e.name or f"{frame.name}.{side}"
    at = None
    if ctx.measures(name) or ctx.measures(f"{frame.name}.{side}"):
        done = _measure(
            ctx,
            e.children,
            name,
            (rect["width"], rect["height"]),
            (False, False),
            (0, 0, 0, 0),
            ctx.app_level,
        )
        at = None if done is None else _At(done, done.entries, "")
    return {
        "thickness": None if e.thickness is None else _num(e.thickness),
        "rect": rect,
        "name": e.name,
        "measured": at is not None,
        "blocks": _blocks(e.children, ctx, ctx.app_level, at),
    }


def _meld(frame: FrameDef, panel: PanelDef, out: VirtualOutput, ctx: _Ctx) -> Json:
    """A Panel melded into the Frame (``Meld: true``): the body it asks for, where it sits in the
    opening of the Frame (the side it grows from and its alignment along it) and its blocks. A
    peeking one rests as a tab of ``Peek.Size``; ``rect`` is the body shown."""
    spec = meld_spec(panel, (out.width, out.height), ctx.look)
    left, top, right, bottom = (frame.thickness[i] + frame.margin[i] for i in range(4))
    ox, oy, ow, oh = left, top, out.width - left - right, out.height - top - bottom
    width, height = min(spec.width, ow), min(spec.height, oh)
    free = ow - width if spec.side in ("top", "bottom") else oh - height
    shift = {"START": 0.0, "CENTER": free / 2, "END": free}.get(spec.alignment.upper(), free / 2)
    if spec.side == "top":
        x, y = ox + shift, oy
    elif spec.side == "bottom":
        x, y = ox + shift, oy + oh - height
    elif spec.side == "left":
        x, y = ox, oy + shift
    else:
        x, y = ox + ow - width, oy + shift
    peek = panel.peek
    level = panel.density or ctx.app_level
    children = ctx.rules(panel.children)
    at = None
    if ctx.measures(panel.name):
        done = _measure(
            ctx,
            children,
            panel.name,
            (width, height),
            (False, False),
            (0, 0, 0, 0),
            level,
            body_props=_body_extra(panel, ctx.look),
        )
        at = None if done is None else _At(done, done.entries, "")
    return {
        "name": panel.name,
        "label": f"Panel ({panel.name})",
        "status": "ok",
        "visible": panel.visible,
        "side": spec.side,
        "alignment": spec.alignment.lower(),
        "rect": {"x": _num(x), "y": _num(y), "width": _num(width), "height": _num(height)},
        "peek": None
        if peek is None
        else {
            "size": _num(peek.size),
            "trigger": peek.trigger.lower(),
            "handle": peek.handle.lower(),
        },
        "animation": panel.animation.lower(),
        "measured": at is not None,
        "density": level,
        "style": _style(panel.style, ctx),
        "blocks": _blocks(children, ctx, level, at),
    }


def _popup(popup: PopupDef, monitor: MonitorDef, out: VirtualOutput, ctx: _Ctx) -> Json:
    """A Popup of the Monitor as a static card: its placement rules, its blocks and, measured, the
    size of the card. Where it opens depends on the block that calls it (``open`` has what an app
    needs to place it beside that block's rectangle). It takes the app density here: the density
    of the block that opens it is known only at the call."""
    level = popup.density or ctx.app_level
    children = ctx.rules(popup.children)
    at = None
    size: Json | None = None
    if ctx.measures(popup.name):
        fixed = (not isinstance(popup.width, m.Auto), not isinstance(popup.height, m.Auto))
        window = (
            popup.width.px if fixed[0] and isinstance(popup.width, m.Length) else popup.max_width,
            popup.height.px
            if fixed[1] and isinstance(popup.height, m.Length)
            else popup.max_height,
        )
        done = _measure(
            ctx,
            children,
            popup.name,
            window,
            (not fixed[0], not fixed[1]),
            (0, 0, 0, 0),
            level,
            True,
        )
        if done is not None:
            at = _At(done, done.entries, "")
            size = {"width": _num(round(done.body[2], 2)), "height": _num(round(done.body[3], 2))}
    return {
        "name": popup.name,
        "monitor": monitor.name,
        "output": out.name,
        "attach": popup.attach.lower(),
        "alignment": popup.alignment.lower(),
        "gap": _num(popup.gap),
        "width": _plain(popup.width, ctx),
        "height": _plain(popup.height, ctx),
        "max_width": _num(popup.max_width),
        "max_height": _num(popup.max_height),
        "tooltip": popup.tooltip,
        "measured": at is not None,
        "density": level,
        "size": size,
        "open": {
            "attach": popup.attach.lower(),
            "alignment": popup.alignment.lower(),
            "gap": _num(popup.gap),
            "adjust": list(popup.adjust),
            "grab": popup.focus,
        },
        "style": _style(popup.style, ctx),
        "blocks": _blocks(children, ctx, level, at),
    }


# -- blocks and values ---------------------------------------------------------------------------


def _use_names(children: Sequence[Any]) -> list[str]:
    out: list[str] = []
    for child in children:
        if isinstance(child, m.UseNode) and child.name:
            out.append(child.name)
        out.extend(_use_names(getattr(child, "children", ()) or ()))
        out.extend(_use_names(getattr(child, "body", ()) or ()))
        out.extend(_use_names(getattr(child, "else_body", None) or ()))
    return out


@dataclass(frozen=True, slots=True)
class _At:
    """Where a level of blocks was laid out: the measured tree, the built entries of this level and
    the use whose layout holds them (``""`` for a surface's own)."""

    measured: Measured
    entries: Sequence[Entry]
    owner: str


def _measure(
    ctx: _Ctx,
    children: Sequence[Any],
    name: str,
    size: tuple[float, float],
    content: tuple[bool, bool],
    margin: tuple[float, float, float, float],
    level: str,
    in_popup: bool = False,
    body_props: Mapping[str, Any] | None = None,
) -> Measured | None:
    """Lay ``children`` out in a headless window, or say why not (a warning) and return ``None``."""
    try:
        return measure_tree(
            tuple(children),
            ctx.modules(),
            ctx.look,
            size=size,
            content=content,
            path=f"preview.{name}",
            output="Preview-1",
            in_popup=in_popup,
            margin=margin,
            level=level,
            body_props=body_props,
        )
    except Exception as exc:  # the binder's BindFailed, or tre refusing a value
        text = getattr(exc, "errors", None)
        why = "; ".join(e.message for e in text[:2]) if text else str(exc)
        ctx.findings.append(
            Finding(
                name,
                1,
                1,
                "warning",
                "preview-measure-failed",
                f"{name} could not be laid out: {why}",
                "its sizes are the ones the file declares",
            )
        )
        return None


_USE_SEGMENT = re.compile(r"^(?P<module>\w+)_\d+$")


def _use_prefix(owner: str, module: str) -> str | None:
    """The path of the use of ``module`` an entry's owner key (``Inner@Shell.Bar.CPU_1.Inner_1``)
    sits under: ``Shell.Bar.CPU_1``. ``None`` when the key has no such segment."""
    path = owner.split("@", 1)[1] if "@" in owner else ""
    parts = path.split(".")
    for i, part in enumerate(parts):
        found = _USE_SEGMENT.match(part)
        if found and found["module"] == module:
            return ".".join(parts[: i + 1])
    return None


def _under(owner: str | None, prefix: str) -> bool:
    path = owner.split("@", 1)[1] if owner and "@" in owner else ""
    return path == prefix or path.startswith(prefix + ".")


def _runs(children: Sequence[Any], at: _At) -> list[list[Entry]] | None:
    """The built entries of each of ``children``: a block has its own, a module call the run of
    entries its layout made (they belong to the module's use). ``None`` when they do not line
    up (a surprise in the expansion): the blocks are then given without a layout."""
    runs: list[list[Entry]] = []
    entries = list(at.entries)
    at_i = 0
    for child in children:
        if isinstance(child, m.Node):
            if at_i >= len(entries) or (entries[at_i].typed.owner or "") != at.owner:
                return None
            runs.append([entries[at_i]])
            at_i += 1
        elif isinstance(child, m.UseNode):
            run: list[Entry] = []
            first = entries[at_i].typed.owner if at_i < len(entries) else None
            if first and first != at.owner:
                prefix = _use_prefix(first, child.module)
                if prefix is not None:
                    # a module whose layout is another module (CPU is a Meter_Face) owns its
                    # entries under the outer use's path: every entry below that path is its run
                    while at_i < len(entries) and _under(entries[at_i].typed.owner, prefix):
                        run.append(entries[at_i])
                        at_i += 1
                elif first.startswith(f"{child.module}@"):
                    while at_i < len(entries) and entries[at_i].typed.owner == first:
                        run.append(entries[at_i])
                        at_i += 1
            runs.append(run)
        else:
            return None
    return runs if at_i == len(entries) else None


def _blocks(
    children: Sequence[Any], ctx: _Ctx, level: str | None = None, at: _At | None = None
) -> list[Json]:
    level = level or ctx.app_level
    runs = _runs(children, at) if at is not None else None
    out: list[Json] = []
    for i, child in enumerate(children):
        run = runs[i] if runs is not None and at is not None else None
        if (b := _block(child, ctx, level, run, at)) is not None:
            out.append(b)
    return out


def _level_of(node: Any) -> str | None:
    for values in (
        getattr(node, "props", {}),
        getattr(node, "style", {}),
        getattr(node, "common", {}),
    ):
        value = values.get("Density")
        if isinstance(value, m.Enum):
            return str(value.name.lower())
    return None


def _layout(at: _At | None, run: Sequence[Entry] | None) -> Json | None:
    if at is None or not run:
        return None
    box = union([b for e in run if (b := rect_of(at.measured, e)) is not None])
    if box is None:
        return None
    return dict(zip(("x", "y", "width", "height"), (_num(round(v, 2)) for v in box), strict=True))


def _colors(node: m.Node, ctx: _Ctx) -> Json:
    """The fill and the text color a block has once the theme and the stylesheets are in (hex)."""
    out: Json = {}
    for name, keys in (("fill", ("Fill", "Background")), ("foreground", ("Foreground", "Color"))):
        for key in keys:
            value = _plain(node.props.get(key) if key in node.props else node.style.get(key), ctx)
            if isinstance(value, dict) and "token" in value:
                value = value["value"]
            if isinstance(value, str) and value.startswith("#"):
                out[name] = value
                break
    return out


# the icon a module draws when it is not running and no icon is given: what the View can draw in
# its place (a name the icon sets know)
SAMPLE_ICONS = {
    "Audio": "mdi:volume-high",
    "Network": "mdi:wifi",
    "Notes": "mdi:note-text-outline",
    "Battery": "mdi:battery",
    "Media": "mdi:music",
    "Applications": "mdi:apps",
    "Volume_OSD": "mdi:volume-high",
    "Brightness_OSD": "mdi:brightness-6",
    "Mic_OSD": "mdi:microphone",
    "Layout_OSD": "mdi:keyboard",
    "Lock_Keys_OSD": "mdi:apple-keyboard-caps",
    "Media_OSD": "mdi:play-pause",
    "Button": "mdi:gesture-tap-button",
}
GENERIC_ICON = "mdi:shape-outline"
DASH = "\u2013"


def _resolved(
    node: m.UseNode, run: Sequence[Entry] | None, at: _At | None, ctx: _Ctx
) -> Json | None:
    """What a module that is not running would show, for a View to draw in its place: its texts
    (a sample where its Python would fill them; a meter's ``Label`` in place of the dash it has
    until it has a value; the module's name when it draws nothing at all, like Workspaces) and
    its icons (the names in its layout, else its default icon, else a generic one)."""
    if not run or at is None:
        return None
    got = _texts(run, at)
    params = _params(node, ctx)
    label = params.get("Label")
    if isinstance(label, str) and label and got["texts"] in ([DASH], [node.module]):
        # the meter's dash, or the module's name the measure sampled: the field's own Label
        got = {**got, "texts": [label], "placeholder": True}
    drawn = any(_svg(e) for e in run)
    if not got["icons"] and (
        any(_sampled_icon(e, at) for e in run) or (drawn and not got["texts"])
    ):
        given = params.get("Icon")
        got = {
            **got,
            "icons": [
                given
                if isinstance(given, str) and given
                else SAMPLE_ICONS.get(node.module, GENERIC_ICON)
            ],
            "placeholder": True,
        }
    box = _layout(at, run)
    if (
        not got["texts"]
        and not got["icons"]
        and (box is None or not box["width"] or not box["height"])
    ):
        got = {**got, "texts": [node.module], "placeholder": True}  # Workspaces, Tasks: a name
    return got


def _svg(entry: Entry) -> bool:
    return entry.typed.kind == "SVG" or any(_svg(child) for child in entry.children)


def _sampled_icon(entry: Entry, at: _At) -> bool:
    """An SVG of the layout that got the measure's sample (its icon is the module's to send)."""
    if entry.typed.kind == "SVG" and id(entry.typed) in at.measured.placeholders:
        return True
    return any(_sampled_icon(child, at) for child in entry.children)


def _texts(entries: Sequence[Entry], at: _At) -> Json:
    """What a module's blocks say once laid out: its texts (a sample where the module's Python would
    fill them) and the icon names it uses."""
    texts: list[str] = []
    icons: list[str] = []
    sampled = False

    def walk(e: Entry) -> None:
        nonlocal sampled
        props = e.typed.props
        hidden = props.get("Visible")
        if isinstance(hidden, m.Bool) and not hidden.value:
            return  # a state of the module that is not the one shown: it says nothing
        text = props.get("Text")
        if e.typed.kind == "Text" and isinstance(text, m.Text) and text.value:
            texts.append(text.value[:80])
            sampled = sampled or id(e.typed) in at.measured.placeholders
        icon = props.get("Icon")
        if isinstance(icon, m.Text) and icon.value:
            icons.append(icon.value)
        for child in e.children:
            walk(child)

    for entry in entries:
        walk(entry)
    return {"texts": texts, "icons": icons, "placeholder": sampled}


def _block(
    node: Any, ctx: _Ctx, level: str, run: Sequence[Entry] | None, at: _At | None
) -> Json | None:
    if isinstance(node, m.Node):
        own = _level_of(node)
        level = own or level
        entry = run[0] if run else None
        sub = _At(at.measured, entry.children, at.owner) if at is not None and entry else None
        text = node.props.get("Text") if node.kind == "Text" else None
        placeholder = False
        if entry is not None and node.kind == "Text":
            built = entry.typed.props.get("Text")
            text = built if isinstance(built, m.Text) else text
            placeholder = at is not None and id(entry.typed) in at.measured.placeholders
        return {
            "type": "block",
            "kind": node.kind,
            "name": node.name,
            "classes": list(node.classes),
            "part": node.part,
            "density": level,
            "layout": _layout(at, run),
            "text": text.value[:200] if isinstance(text, m.Text) else None,
            "placeholder": placeholder,
            "colors": _colors(node, ctx),
            "props": {k: _plain(v, ctx) for k, v in sorted(node.props.items())},
            "style": _style(node.style, ctx),
            "tooltip": _tooltip(node.tooltip, ctx),
            "source": ctx.source(node.origin),
            "opens": _opens(node),
            "children": _blocks(node.children, ctx, level, sub),
        }
    if isinstance(node, m.UseNode):
        level = _level_of(node) or level
        return {
            "type": "module",
            "module": node.module,
            "name": node.name,
            "label": _label(node, ctx),
            "density": level,
            "layout": _layout(at, run),
            "resolved": _resolved(node, run, at, ctx),
            "params": _params(node, ctx),
            "common": {k: _plain(v, ctx) for k, v in sorted(node.common.items())},
            "tooltip": _tooltip(node.tooltip, ctx),
            "source": ctx.source(node.origin),
            "opens": _opens(node),
            "children": _blocks(node.children, ctx, level),
        }
    if isinstance(node, m.IfNode):
        return {
            "type": "if",
            "condition": node.condition.text if node.condition else None,
            "source": ctx.source(node.origin),
            "children": _blocks(node.body, ctx, level),
            "else": None if node.else_body is None else _blocks(node.else_body, ctx, level),
        }
    if isinstance(node, m.ForNode):
        return {
            "type": "for",
            "items": node.items.text if node.items else None,
            "source": ctx.source(node.origin),
            "children": _blocks(node.body, ctx, level),
        }
    return None


def _opens(node: Any) -> list[str]:
    """The names of the Panels and Popups a block opens: the ``Target`` of an ``On_*`` handler whose
    action is Show or Toggle, and the Popup of its tooltip."""
    names: list[str] = []
    for handler in getattr(node, "handlers", {}).values():
        target = handler.args.get("Target")
        if handler.builtin and handler.action in ("Show", "Toggle") and isinstance(target, str):
            names.append(target)
    ref = getattr(node, "tooltip", None)
    if ref is not None and getattr(ref, "name", None):
        names.append(str(ref.name))
    return list(dict.fromkeys(names))


def _params(node: m.UseNode, ctx: _Ctx) -> Json:
    """The params of a module call: what is written over what the module declares as default. A
    slot (``<| ... |>``) is data the running shell fills: it stays a ``{"slot": text}``."""
    out: Json = {}
    definition = ctx.module(node.module)
    if definition is not None:
        for name, decl in definition.params.items():
            if decl.default is not None:
                out[name] = _plain(decl.default, ctx)
    for name, value in node.params.items():
        out[name] = _plain(value, ctx)
    return dict(sorted(out.items()))


def _label(node: m.UseNode, ctx: _Ctx) -> str:
    """What a mockup writes in a module's slot: its ``Label`` or ``Text`` param when it is plain
    text, else the module's name."""
    params = _params(node, ctx)
    for key in ("Label", "Text", "Format"):
        value = params.get(key)
        if isinstance(value, str) and value:
            return value
    return node.name or node.module


def _tooltip(ref: Any, ctx: _Ctx) -> Json | None:
    if ref is None:
        return None
    return {
        "popup": ref.name,
        "text": _plain(ref.description, ctx) if ref.description is not None else None,
    }


def _style(style: Mapping[str, Any] | None, ctx: _Ctx) -> Json:
    return {k: _plain(v, ctx) for k, v in sorted((style or {}).items())}


def _hex(c: m.Color) -> str:
    base = f"#{c.r:02X}{c.g:02X}{c.b:02X}"
    return base if c.a == 255 else f"{base}{c.a:02X}"


def _plain(value: Any, ctx: _Ctx | None = None) -> Any:
    """A value as plain data: a number of pixels, a percentage or word as text, a color as
    ``#RRGGBB[AA]``, a token reference as ``{"token", "value"}`` (the value of the theme in use), a
    slot as ``{"slot": text}`` (data the running shell fills)."""
    match value:
        case None:
            return None
        case m.Length(px):
            return _num(px)
        case m.Percent(v):
            return f"{_num(v)}%"
        case m.Auto():
            return "auto"
        case m.Expand():
            return "expand"
        case m.Color():
            return _hex(value)
        case m.Enum(name):
            return name.lower()
        case m.Bool(v) | m.Number(v) | m.Text(v):
            return _num(v) if isinstance(v, float) else v
        case m.Sides(left, top, right, bottom):
            return {
                "left": _num(left),
                "top": _num(top),
                "right": _num(right),
                "bottom": _num(bottom),
            }
        case m.Seq(items):
            return [_plain(i, ctx) for i in items]
        case m.Shadows(items):
            return {"shadows": len(items)}
        case m.TokenRef(path):
            token = ctx.look.tokens.get(path) if ctx is not None and ctx.look is not None else None
            return {"token": path, "value": None if token is None else _token_value(token.value)}
        case m.SlotValue(parts):
            return {"slot": "".join(p if isinstance(p, str) else p.text for p in parts)}
    if isinstance(value, bool | int | float | str):
        return _num(value) if isinstance(value, float) else value
    if isinstance(value, tuple | list):
        return [_plain(v, ctx) for v in value]
    return _token_value(value)


def _num(v: Any) -> Any:
    """A whole number as an int: ``12.0`` is ``12`` in the data."""
    if isinstance(v, float) and v == int(v):
        return int(v)
    return v


def _token_value(value: Any) -> Any:
    """The plain value of a theme token (tess_dl values: strings, numbers, words, lists)."""
    if isinstance(value, tess_dl.List):
        return [_token_value(v) for v in value.items]
    for attr in ("value", "text"):
        inner = getattr(value, attr, None)
        if isinstance(inner, bool | int | float | str):
            return _num(inner)
    return None


def _tokens(look: Any) -> Json:
    if look is None:
        return {}
    out: Json = {}
    for path in sorted(look.tokens):
        value = _token_value(look.tokens[path].value)
        if value is not None:  # a shadow list is not drawn by a mockup
            out[path] = value
    return out


def _finding(f: Finding) -> Json:
    return {
        "file": f.file,
        "line": f.line,
        "column": f.column,
        "severity": f.severity,
        "rule": f.rule,
        "message": f.message,
        "hint": f.hint,
    }


__all__ = [
    "PREVIEW_VERSION",
    "PreviewModel",
    "VirtualOutput",
    "describe",
    "list_shells",
    "preview",
]
