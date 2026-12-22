"""Read a theme and a stylesheet (Style Schema > Theme Tokens and Stylesheet Selectors).

A theme file holds token groups; each token keeps its written value and is read by the key that
refers to it (``$color.surface`` in a ``Foreground`` is read as a color). Values are checked here
by their group, so a bad color in a theme is reported at the theme's own line. A stylesheet holds
``Rule`` blocks; a selector is a type name, a ``.class`` or a ``#name``. Selectors with a state
(``:hovered``) or a part (``::track``) are read and skipped with a warning: they need the events
layer.
"""

from __future__ import annotations

import re

import tess_dl
from tess_dl import Block, Document, Property

from tess_shell.appearance import Appearance
from tess_shell.binder import model as m
from tess_shell.schema import blocks
from tess_shell.schema.findings import Finding, nearest
from tess_shell.schema.model import MODES, Rule, StylesheetDef, ThemeDef, Token
from tess_shell.schema.shell import _Ctx, _scalar_block_keys
from tess_shell.schema.values import ValueProblem, coerce, named_shadows

GROUPS = ("Color", "Type", "Shape", "Space", "Density", "State", "Scrollbar", "Elevation", "Motion")
_MODE_BLOCKS = {"Light": "light", "Dark": "dark", "High_Contrast": "high_contrast"}
_MODE_BLOCKS["Reduced_Motion"] = "reduced_motion"
# the density levels: the base values are the DEFAULT level, these two replace the ``Density`` group
_MODE_BLOCKS["Compact"] = "compact"
_MODE_BLOCKS["Dense"] = "dense"
# the blocks of the Elevation group that hold a shadow list: the maximum a percentage scales, and
# the levels 1 to 5 a surface names (Elevation: LEVEL_2)
ELEVATION_BLOCKS = ("Max", *(f"Level_{n}" for n in range(1, 6)))
SYSTEM_FONT = "type.system.font_family"  # the desktop's UI font family (Portals)
# the family tre's bundled font has and text uses when no ``Font_Family`` is set (the shell ships
# no font of its own): what ``type.system.font_family`` holds while the desktop names none
DEFAULT_FONT = "Roboto"
DESKTOP = "DESKTOP"  # ``Accent: DESKTOP`` asks for the desktop's accent color

# the kind a token's written value is checked as, by its place in the theme
_TYPE_LEAF = {
    "font_size": "positive",
    "font_weight": "whole",
    "line_height": "positive",
    "font_family": "font_family",
}


def token_kind(path: tuple[str, ...]) -> str | None:
    """The loader kind a theme token's written value is checked as, by its place in the theme;
    ``None`` where the theme reader checks nothing."""
    group, leaf = path[0], path[-1]
    if group == "color":
        return "color"
    if path == ("density", "field_padding"):
        return "sides"
    if group == "state":
        return "number" if path[-1].endswith("_ms") else "unit"  # a time, or an opacity 0 to 1
    if group in ("shape", "space", "density", "scrollbar"):
        return "number"
    if group == "type":
        return _TYPE_LEAF.get(leaf)
    if group == "motion":
        return "number" if path[1:2] in (("duration",), ("caret_blink",)) else None
    return None


def _flatten(
    ctx: _Ctx,
    block: Block,
    prefix: tuple[str, ...],
    out: dict[str, Token],
    reach: list[Property],
) -> None:
    for entry in block.entries:
        if isinstance(entry, Property):
            path = (*prefix, entry.key.lower())
            kind = token_kind(path)
            word = entry.value.text if isinstance(entry.value, tess_dl.Word) else None
            if kind is not None and not (path == ("color", "accent") and word == DESKTOP):
                try:
                    coerce(kind, entry.value, ctx.origin(entry.key_origin), key=entry.key)
                except ValueProblem as exc:
                    ctx.problem(entry.value_origin, entry.key, exc)
                    continue
            out[".".join(path)] = Token(entry.value, ctx.origin(entry.key_origin))
        elif isinstance(entry, Block):
            if prefix == ("elevation",) and entry.type in ELEVATION_BLOCKS:
                shadows = next(
                    (e for e in entry.entries if isinstance(e, Block) and e.type == "Shadows"), None
                )
                if shadows is None:
                    ctx.add(
                        entry.origin,
                        "missing-key",
                        f"Elevation.{entry.type} needs a Shadows block",
                        "",
                    )
                    continue
                try:
                    out[f"elevation.{entry.type.lower()}"] = Token(
                        named_shadows(shadows, ctx.origin(entry.origin)),
                        ctx.origin(entry.origin),
                    )
                except ValueProblem as exc:
                    ctx.problem(shadows.origin, "Shadows", exc)
            else:
                _flatten(ctx, entry, (*prefix, entry.type.lower()), out, reach)
        elif isinstance(entry, tess_dl.If | tess_dl.For):
            ctx.not_built(entry.origin, "If and For")


def _groups(ctx: _Ctx, block: Block, scope: str) -> dict[str, Token]:
    out: dict[str, Token] = {}
    for entry in block.entries:
        if isinstance(entry, Block) and entry.type in GROUPS:
            _flatten(ctx, entry, (entry.type.lower(),), out, [])
        elif isinstance(entry, Block) and entry.type == "Modes" and scope == "theme":
            continue
        else:
            origin = (
                entry.origin if isinstance(entry, Block) else getattr(entry, "key_origin", None)
            )
            key = entry.type if isinstance(entry, Block) else getattr(entry, "key", "?")
            ctx.unknown(origin, key, [*GROUPS, *(["Modes"] if scope == "theme" else [])], scope)
    return out


def read_theme(document: Document, file: str) -> tuple[ThemeDef | None, list[Finding]]:
    """Type a parsed ``<Name>_Theme.tdl`` (root block ``Theme { }``)."""
    ctx = _Ctx(file, lambda _: "")
    root = document.root
    if root.type != "Theme":
        ctx.add(
            root.origin,
            "theme-root",
            f"the root block is {root.type}, not Theme",
            "write Theme { }",
        )
        return None, ctx.findings
    tokens = _groups(ctx, root, "theme")
    modes: dict[str, dict[str, Token]] = {}
    for entry in root.entries:
        if not (isinstance(entry, Block) and entry.type == "Modes"):
            continue
        for mode in entry.entries:
            if isinstance(mode, Block) and mode.type in _MODE_BLOCKS:
                modes[_MODE_BLOCKS[mode.type]] = _groups(ctx, mode, "mode")
            else:
                origin = (
                    mode.origin if isinstance(mode, Block) else getattr(mode, "key_origin", None)
                )
                key = mode.type if isinstance(mode, Block) else getattr(mode, "key", "?")
                ctx.unknown(origin, key, list(_MODE_BLOCKS), "Modes")
    name = _meta_name(document, file)
    if any(f.severity == "error" for f in ctx.findings):
        return None, ctx.findings
    assert name is not None
    return ThemeDef(name, file, tokens, modes), ctx.findings


def _meta_name(document: Document, file: str) -> str | None:
    for entry in document.metadata.entries:
        if isinstance(entry, Property) and entry.key == "Name":
            v = entry.value
            return v.text if isinstance(v, tess_dl.Word) else getattr(v, "value", None)
    return None


def effective_tokens(
    theme: ThemeDef, appearance: Appearance, fallback: ThemeDef | None = None
) -> dict[str, Token]:
    """The theme's tokens for the desktop's current look. A token the theme lacks comes from
    ``fallback`` (the ``Default`` theme), token by token, in the fallback's own current look
    (D42)."""
    own = _effective(theme, appearance)
    tokens = own
    if fallback is not None and fallback is not theme:
        tokens = {**_effective(fallback, appearance), **own}
    if (
        appearance.primary_from_accent
        and appearance.accent is not None
        and not appearance.high_contrast
        # the theme the user chose writes its own primary: that explicit value wins
        and (fallback is None or fallback is theme or "color.primary" not in own)
    ):
        _primary_from_accent(tokens, appearance.accent)
    # the desktop's UI font, offered to every theme (a theme that sets the token itself keeps it);
    # with no desktop font the family text uses when none is set, so a layout that uses it always
    # resolves (a name tre does not know, such as the generic ``sans-serif``, measures as no text)
    tokens.setdefault(
        SYSTEM_FONT,
        Token(
            tess_dl.String(appearance.font_family or DEFAULT_FONT, ""),
            m.Origin("<desktop font>", 1, 1),
        ),
    )
    return tokens


def _rgb(token: Token | None) -> tuple[int, int, int] | None:
    """An ``#rrggbb`` token as 0 to 255 channels; ``None`` for anything else."""
    if token is None:
        return None
    text = getattr(token.value, "value", None) or getattr(token.value, "text", None)
    if not isinstance(text, str):
        return None
    match = re.fullmatch(r"#([0-9a-fA-F]{6})(?:[0-9a-fA-F]{2})?", text)
    if match is None:
        return None
    n = int(match.group(1), 16)
    return n >> 16, (n >> 8) & 255, n & 255


def _luminance(rgb: tuple[int, int, int]) -> float:
    """WCAG relative luminance."""
    lin = [(c / 255 / 12.92) if c <= 10 else (((c / 255) + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _primary_from_accent(tokens: dict[str, Token], accent: tuple[int, int, int]) -> None:
    """``Appearance.Primary_From_Accent``: ``color.primary`` is the desktop's accent and
    ``color.on_primary`` the better, by WCAG contrast, of the theme's two on-colors
    (``on_primary`` and ``on_surface``: one light and one dark in every mode)."""
    r, g, b = accent
    origin = m.Origin("<desktop accent>", 1, 1)
    tokens["color.primary"] = Token(tess_dl.String(f"#{r:02x}{g:02x}{b:02x}", ""), origin)
    best: Token | None = None
    best_ratio = -1.0
    for path in ("color.on_primary", "color.on_surface"):
        token = tokens.get(path)
        rgb = _rgb(token)
        if token is not None and rgb is not None and _contrast(accent, rgb) > best_ratio:
            best, best_ratio = token, _contrast(accent, rgb)
    if best is not None:
        tokens["color.on_primary"] = best


def _effective(theme: ThemeDef, appearance: Appearance) -> dict[str, Token]:
    """One theme's tokens: the base values, then the light or dark mode, then high contrast, then
    reduced motion (which also sets every duration to 0)."""
    tokens = dict(theme.tokens)
    order: list[str] = []
    if appearance.density in ("compact", "dense"):  # ``default`` is the base values
        order.append(appearance.density)
    if appearance.scheme in ("light", "dark"):
        order.append(appearance.scheme)
    if appearance.high_contrast:
        order.append("high_contrast")
    if appearance.reduced_motion:
        order.append("reduced_motion")
    for mode in order:
        tokens.update(theme.modes.get(mode, {}))
    accent = tokens.get("color.accent")
    if (
        accent is not None
        and isinstance(accent.value, tess_dl.Word)
        and accent.value.text == DESKTOP
    ):
        # ``Accent: DESKTOP`` follows the desktop; with no desktop accent it is the primary color
        if appearance.accent is not None:
            r, g, b = appearance.accent
            written: tess_dl.Value = tess_dl.String(f"#{r:02x}{g:02x}{b:02x}", "")
            tokens["color.accent"] = Token(written, accent.origin)
        elif "color.primary" in tokens:
            tokens["color.accent"] = tokens["color.primary"]
        else:
            del tokens["color.accent"]
    if appearance.reduced_motion:
        for path, token in list(tokens.items()):
            if path.startswith("motion.duration.") or path == "motion.caret_blink":
                tokens[path] = Token(tess_dl.Number(0, "0"), token.origin)
    return tokens


# -- stylesheets ------------------------------------------------------------------------------

_SELECTOR = re.compile(
    r"^(?P<head>[#.]?)(?P<name>[A-Za-z][A-Za-z0-9_]*)(?P<part>::[A-Za-z_]+)?(?P<state>:[A-Za-z_]+)?$"
)

# every style key of every block, with its kind; the kinds agree across blocks
# a Rule may also give a block its ``Density`` (a prop of every block, not a style key): the rule
# says the density of a kind of block, and what is under it follows
STYLE_UNION: dict[str, str] = {
    **{k: v for row in blocks.BLOCKS.values() for k, v in row[1].items()},
    "Density": "enum",
}


def _rule(ctx: _Ctx, block: Block, module_names: set[str]) -> Rule | None:
    selector = next(
        (e for e in block.entries if isinstance(e, Property) and e.key == "Selector"), None
    )
    if selector is None:
        ctx.add(block.origin, "missing-key", "a Rule needs a Selector", 'write Selector: "Text"')
        return None
    text = selector.value.value if isinstance(selector.value, tess_dl.String) else None
    if text is None:
        ctx.add(
            selector.value_origin,
            "bad-value",
            "Selector is a quoted string",
            'write Selector: ".warning"',
        )
        return None
    found = _SELECTOR.match(text.strip())
    if found is None:
        ctx.add(
            selector.value_origin,
            "bad-selector",
            f"'{text}' is not a selector",
            'a selector is "Text", ".class", "#name", with an optional ":state" or "::part"',
        )
        return None
    part = (found["part"] or "::")[2:]
    if part and found["head"]:
        ctx.add(
            selector.value_origin,
            "not-built",
            f"the selector part ::{part} after a {'class' if found['head'] == '.' else '#name'} "
            "is not built: a part is addressed through its module's name",
            f'write "<Module>::{part}", with the module\'s own name; the rule is skipped',
            "warning",
        )
        return None
    if part and found["name"] not in (module_names or ()):
        close = nearest(found["name"], sorted(module_names or ()))
        ctx.add(
            selector.value_origin,
            "bad-selector",
            f"::{part} is a part of a module and {found['name']} is no module",
            f"did you mean {', '.join(close)}?"
            if close
            else "a part selector names a module: Slider::track",
        )
        return None
    state = (found["state"] or ":")[1:]
    if state and state not in m.STATES:
        ctx.add(
            selector.value_origin,
            "bad-selector",
            f"':{state}' is not a style state",
            "the states are :hovered, :pressed, :checked, :selected, :focused and :disabled",
        )
        return None
    head, name = found["head"], found["name"]
    kind = {"": "type", ".": "class", "#": "name"}[head]
    body = tess_dl.Block(
        "Rule",
        tuple(e for e in block.entries if not (isinstance(e, Property) and e.key == "Selector")),
    )
    if kind == "type":
        if name in module_names:
            # a module's name styles the module's root blocks at every use (D40); with a part it
            # styles that part's block (``Slider::track``)
            values = _scalar_block_keys(ctx, body, STYLE_UNION, "Rule")
            return Rule("module", name, values, ctx.origin(block.origin), state, part)
        if name not in blocks.BLOCKS:
            ctx.unknown(selector.value_origin, name, [*blocks.BLOCKS], "block in a selector")
            return None
        table = blocks.BLOCKS[name][1]
        for entry in body.entries:
            key = entry.key if isinstance(entry, Property) else getattr(entry, "type", "")
            if key and key not in table and key in STYLE_UNION and key != "Density":
                ctx.add(
                    getattr(entry, "key_origin", None) or getattr(entry, "origin", None),
                    "unknown-key",
                    f"{name} has no style key {key}",
                    f"did you mean {', '.join(nearest(key, table))}?"
                    if nearest(key, table)
                    else f"keys: {', '.join(table)}",
                )
    values = _scalar_block_keys(ctx, body, STYLE_UNION, "Rule")
    return Rule(kind, name, values, ctx.origin(block.origin), state)  # type: ignore[arg-type]


def read_stylesheet(
    document: Document, file: str, module_names: set[str] | None = None
) -> tuple[StylesheetDef | None, list[Finding]]:
    """Type a parsed ``<Name>_Stylesheet.tdl`` (root block ``Stylesheet { }``)."""
    ctx = _Ctx(file, lambda _: "")
    root = document.root
    if root.type != "Stylesheet":
        ctx.add(
            root.origin,
            "stylesheet-root",
            f"the root block is {root.type}, not Stylesheet",
            "write Stylesheet { }",
        )
        return None, ctx.findings
    rules: list[Rule] = []
    for entry in root.entries:
        if isinstance(entry, Block) and entry.type == "Rule":
            rule = _rule(ctx, entry, module_names or set())
            if rule is not None:
                rules.append(rule)
        else:
            origin = (
                entry.origin if isinstance(entry, Block) else getattr(entry, "key_origin", None)
            )
            key = entry.type if isinstance(entry, Block) else getattr(entry, "key", "?")
            ctx.unknown(origin, key, ["Rule"], "Stylesheet")
    name = _meta_name(document, file)
    if any(f.severity == "error" for f in ctx.findings):
        return None, ctx.findings
    assert name is not None
    return StylesheetDef(name, file, tuple(rules)), ctx.findings


__all__ = ["MODES", "effective_tokens", "read_stylesheet", "read_theme"]
