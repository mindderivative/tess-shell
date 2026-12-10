"""Converters: a typed value to what tre takes, one form per kind of value (ADR-0018).

Pure functions over :mod:`tess_shell.binder.model`. The forms that several Tesserae projects share
(a color's written forms, four-sided values and their order, corner radii, enum words) belong to
``tess_utils`` (the ``tesserae-utils`` package from PyPI); what is left here wraps them in
the shell's typed values and raises :class:`BindError` at the value's origin. Each converter takes
the value and the tre property names of the key's row and returns
``{tre property: tre value}``. The parsers at the end turn written forms into typed values; the
schema uses them.
"""

from __future__ import annotations

import os
import pwd
from collections.abc import Callable, Mapping
from typing import Any

import tess_utils

from tess_shell.binder.images import IMAGES
from tess_shell.binder.model import (
    Auto,
    BindError,
    Bool,
    Color,
    Enum,
    Expand,
    Length,
    Number,
    Origin,
    Percent,
    Seq,
    Shadows,
    Sides,
    Text,
    Value,
)
from tess_shell.binder.shadow import DEFAULT_MAX, scale

Converted = dict[str, Any]
Converter = Callable[[Value, tuple[str, ...], tuple[str, ...]], Converted]

# ``isinstance`` with a tuple: ``A | B`` would build a new union object at every call
_LENGTH_OR_PERCENT = (Length, Percent)
_NUMBER_OR_LENGTH = (Number, Length)


def _what(value: Value) -> str:
    return type(value).__name__.lower()


def _bad(value: Value, expected: str) -> BindError:
    return BindError(f"expected {expected}, found {_what(value)}", value.origin)


def _num(x: float) -> int | float:
    return int(x) if float(x).is_integer() else x


def tab_index(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Tab_Index``: 0, which changes nothing (the order is the file's; the loader refuses
    anything above 0)."""
    if isinstance(value, Number) and isinstance(value.value, int):
        if value.value == 0:
            return {}
        raise BindError("must be 0: the order of the blocks is the order of the file", value.origin)
    raise _bad(value, "a whole number")


def length(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """Pixels, ``50%``, ``AUTO`` and ``EXPAND``. ``EXPAND`` is flex growth plus stretch
    (Block Reference, proposed mapping); it needs a size key, so it is refused elsewhere."""
    (name,) = names
    match value:
        case Length(px=px):
            if px < 0:
                raise BindError("a length cannot be negative", value.origin)
            return {name: _num(px)}
        case Percent(value=p):
            if p < 0:
                raise BindError("a percentage cannot be negative", value.origin)
            return {name: f"{_num(p)}%"}
        case Auto():
            return {name: "auto"}
        case Expand():
            if name not in ("width", "height"):
                raise BindError("EXPAND is only allowed for Width and Height", value.origin)
            return {"flex_grow": 1, "align_self": "stretch"}
    raise _bad(value, "a length, a percentage, AUTO or EXPAND")


def text_length(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A text node's size: ``AUTO`` is tre's ``"fit-content"`` (Block Reference, Text)."""
    if isinstance(value, Auto):
        (name,) = names
        return {name: "fit-content"}
    return length(value, names)


def bound(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A bound (``Min_Width``): pixels or a percentage."""
    if isinstance(value, _LENGTH_OR_PERCENT):
        return length(value, names)
    raise _bad(value, "a length or a percentage")


def number(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A number; a key with no tre property of its own (``names`` empty: the shell's) is checked
    and gives nothing."""
    if isinstance(value, Number) and not isinstance(value.value, bool):
        found: int | float = value.value
    elif isinstance(value, Length):
        found = _num(value.px)
    else:
        raise _bad(value, "a number")
    return {names[0]: found} if names else {}


def whole(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    (name,) = names
    if isinstance(value, Number) and isinstance(value.value, int):
        return {name: value.value}
    if isinstance(value, Length) and float(value.px).is_integer():
        return {name: int(value.px)}
    raise _bad(value, "a whole number")


def positive(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    result = number(value, names)
    if not isinstance(value, _NUMBER_OR_LENGTH):
        raise _bad(value, "a number")
    if (value.value if isinstance(value, Number) else value.px) <= 0:
        raise BindError("must be greater than 0", value.origin)
    return result


def boolean(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    if isinstance(value, Bool):
        return {names[0]: value.value} if names else {}
    raise _bad(value, "true or false")


def _whole_of(value: Value) -> int | None:
    if isinstance(value, Number) and isinstance(value.value, int):
        return None if isinstance(value.value, bool) else value.value
    return None


def max_length(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """The most characters a text input takes; ``0`` is no limit (tre's ``None``)."""
    (name,) = names
    n = _whole_of(value)
    if n is None:
        raise _bad(value, "a whole number")
    if n < 0:
        raise BindError("must be 0 or more", value.origin)
    return {name: n or None}


def lines(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Lines: 3`` is a text of three lines (``x`` each): a field is as high as its lines."""
    (name,) = names
    n = _whole_of(value)
    if n is None:
        raise _bad(value, "a whole number")
    if n < 1:
        raise BindError("must be 1 or more", value.origin)
    return {name: "\n".join(["x"] * n)}


def image(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A Bitmap's ``Source``: the path of an image file. tre takes its pixels, so the file is
    decoded here (cached by path and modification time); a file that cannot be had shows the error
    image (:mod:`tess_shell.binder.images`)."""
    if not isinstance(value, Text):
        raise _bad(value, "the path of an image file")
    if not value.value:
        raise BindError("the path of an image file is empty", value.origin)
    pixels = IMAGES.load(value.value)
    rgba, width, height = names
    return {rgba: pixels.rgba, width: pixels.width, height: pixels.height}


def a11y_value(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """The accessible value of a block: a number or a string (tre's ``value``)."""
    (name,) = names
    if isinstance(value, Number) and not isinstance(value.value, bool):
        return {name: value.value}
    if isinstance(value, Text):
        return {name: value.value}
    raise _bad(value, "a number or a string")


def view_box(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``View_Box: [min_x, min_y, width, height]``: the region of a path's data that is drawn."""
    (name,) = names
    if isinstance(value, Seq) and len(value.items) == 4:
        nums = [
            i.value if isinstance(i, Number) else i.px if isinstance(i, Length) else None
            for i in value.items
        ]
        if all(n is not None for n in nums):
            x, y, w, h = (n for n in nums if n is not None)
            if w <= 0 or h <= 0:
                raise BindError("a view box has a width and a height above 0", value.origin)
            return {name: (_num(x), _num(y), _num(w), _num(h))}
    raise _bad(value, "[min_x, min_y, width, height]")


def unit(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A number from 0.0 to 1.0 (``Trim_Start``, ``Trim_End``)."""
    result = number(value, names)
    n = value.value if isinstance(value, Number) else value.px if isinstance(value, Length) else 0
    if not 0 <= n <= 1:
        raise BindError("a trim is 0.0 to 1.0", value.origin)
    return result


def pause(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A time in milliseconds, 0 or more."""
    result = number(value, names)
    n = value.value if isinstance(value, Number) else value.px if isinstance(value, Length) else 0
    if n < 0:
        raise BindError("a time of 0 or more milliseconds", value.origin)
    return result


def duration(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Duration``: a time in milliseconds, 0 or more. The shell's own key: it gives tre nothing
    (:mod:`tess_shell.binder.motion` reads it)."""
    return pause(value, ())


def transition(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Transition: [Width, Opacity]``: the keys whose change animates (a word or a list of
    words, written as text)."""
    items = value.items if isinstance(value, Seq) else (value,)
    if items and all(isinstance(i, Text) for i in items):
        return {}
    raise _bad(value, "a key name or a list of key names")


def diameter(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A Circle's or a Ring's ``Diameter``: a whole number of pixels, above 0; it is both the
    width and the height."""
    px: float | None = None
    if isinstance(value, Length):
        px = value.px
    elif isinstance(value, Number) and not isinstance(value.value, bool):
        px = value.value
    if px is None:
        raise _bad(value, "a number of pixels")
    if px <= 0:
        raise BindError("a diameter is above 0", value.origin)
    return {name: _num(px) for name in names}


def fit(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A Bitmap's ``Fit``. tre has FILL, CONTAIN and COVER; NONE is the image at its natural size,
    which is CONTAIN in a box of that size (:mod:`tess_shell.binder.shapes`)."""
    (name,) = names
    if isinstance(value, Enum) and value.name == "NONE":
        return {name: "contain"}
    return enum(value, names, choices)


def selection(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Selection: [2, 5]`` is tre's ``(start, end)``, UTF-8 byte offsets."""
    (name,) = names
    if (
        isinstance(value, Seq)
        and len(value.items) == 2
        and all(isinstance(i, Number) and isinstance(i.value, int) for i in value.items)
    ):
        start, end = (i.value for i in value.items if isinstance(i, Number))
        return {name: (start, end)}
    raise _bad(value, "[start, end]")


def text(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    if isinstance(value, Text):
        if names == ("description",) and is_blank(value.value):
            return {}  # a blank accessible description is none (a tooltip with no text has none)
        return {names[0]: value.value} if names else {}
    raise _bad(value, "a string")


def is_blank(text: str) -> bool:
    """Empty, or only white space: spaces, tabs, newlines, no-break spaces and zero-width ones."""
    return not text.replace("\u200b", "").replace("\ufeff", "").strip()


def color(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    (name,) = names
    if isinstance(value, Color):
        for channel in (value.r, value.g, value.b, value.a):
            if not 0 <= channel <= 255:
                raise BindError("a color channel is 0 to 255", value.origin)
        return {name: (value.r, value.g, value.b, value.a)}
    raise _bad(value, "a color")


def enum(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """An upper-case enum word becomes tre's lower-case word; a key with no tre property of its
    own (``names`` empty) is checked and gives nothing."""
    if not isinstance(value, Enum):
        raise _bad(value, "one of " + ", ".join(choices) if choices else "an enum word")
    if choices and value.name not in choices:
        raise BindError(
            f"{value.name} is not one of {', '.join(choices)}",
            value.origin,
            hint=_nearest_hint(value.name, choices),
        )
    if not names:
        return {}
    try:
        return {names[0]: tess_utils.to_tre_word(value.name)}
    except ValueError as exc:
        raise BindError(str(exc), value.origin) from None


def enabled(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Enabled: false`` is tre's ``disabled: true`` (an accessibility state only: the shell stops
    the pointer itself, see :class:`~tess_shell.binder.build.Wire`)."""
    (name,) = names
    if isinstance(value, Bool):
        return {name: not value.value}
    raise _bad(value, "true or false")


def wrap_flag(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Wrap: true`` is tre's ``flex_wrap: "wrap"``."""
    (name,) = names
    if isinstance(value, Bool):
        return {name: "wrap" if value.value else "no_wrap"}
    raise _bad(value, "true or false")


def sides(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """Four-sided values, left, top, right, bottom, become tre's top, right, bottom, left."""
    if len(names) != 4:
        raise ValueError("a sides row names four tre properties")  # a table bug
    if isinstance(value, _NUMBER_OR_LENGTH):
        written: float | tuple[float, float, float, float] = (
            value.px if isinstance(value, Length) else value.value
        )
    elif isinstance(value, Sides):
        written = (value.left, value.top, value.right, value.bottom)
    else:
        raise _bad(value, "a number or four sides")
    try:
        left_top_right_bottom = tess_utils.expand_sides(written)
    except ValueError as exc:
        raise BindError(str(exc), value.origin) from None
    if min(left_top_right_bottom) < 0:
        raise BindError("a side cannot be negative", value.origin)
    return dict(
        zip(names, (_num(x) for x in tess_utils.to_tre_order(left_top_right_bottom)), strict=True)
    )


def radius(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """One number, or four from the top-left corner clockwise."""
    (name,) = names
    if isinstance(value, _NUMBER_OR_LENGTH):
        one = value.px if isinstance(value, Length) else value.value
        if one < 0:
            raise BindError("a radius cannot be negative", value.origin)
        return {name: _num(one)}
    if isinstance(value, Seq) and len(value.items) == 4:
        numbers: list[float] = []
        for item in value.items:
            if not isinstance(item, _NUMBER_OR_LENGTH):
                raise _bad(item, "a number")
            n = item.px if isinstance(item, Length) else item.value
            if n < 0:
                raise BindError("a radius cannot be negative", item.origin)
            numbers.append(n)
        return {name: tuple(_num(x) for x in tess_utils.expand_radius(numbers))}
    raise _bad(value, "one number or four")


def etc_shells() -> frozenset[str]:
    """The login shells the system lists in ``/etc/shells`` (none when it cannot be read)."""
    try:
        with open("/etc/shells", encoding="utf-8", errors="replace") as handle:
            lines = [line.strip() for line in handle]
    except OSError:
        return frozenset()
    return frozenset(line for line in lines if line.startswith("/"))


def login_shell() -> str:
    """The user's login shell: the passwd entry's, else ``$SHELL``, and only one that
    ``/etc/shells`` lists and that can run; ``/bin/sh`` when none does. A Terminal runs this and
    nothing else."""
    listed = etc_shells()
    candidates: list[str] = []
    try:
        candidates.append(pwd.getpwuid(os.getuid()).pw_shell)
    except KeyError, OSError:
        pass
    candidates.append(os.environ.get("SHELL", ""))
    for path in candidates:
        if path in listed and os.access(path, os.X_OK):
            return path
    return "/bin/sh"


LOGIN_SHELL_NAME = "$SHELL"


def font_family(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """tre takes one string, so a list of families is joined with ``", "`` (the fallback order is
    checked on a live compositor, in the KWin checklist)."""
    (name,) = names
    if isinstance(value, Text):
        return {name: value.value}
    if isinstance(value, Seq) and value.items and all(isinstance(i, Text) for i in value.items):
        return {name: ", ".join(i.value for i in value.items if isinstance(i, Text))}
    raise _bad(value, "a font family name or a list of names")


def _tre_shadows(value: Shadows) -> list[tuple[Any, ...]]:
    return [
        (
            (s.color.r, s.color.g, s.color.b, s.color.a),
            _num(s.x),
            _num(s.y),
            _num(s.blur),
            _num(s.spread),
        )
        for s in value.items
    ]


def shadows(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """A list of shadows becomes tre's ``(color, dx, dy, blur, spread)`` tuples."""
    (name,) = names
    if isinstance(value, Shadows):
        for s in value.items:
            if s.blur < 0:
                raise BindError("a shadow's blur cannot be negative", s.origin)
        return {name: _tre_shadows(value)}
    raise _bad(value, "shadows")


def elevation(value: Value, names: tuple[str, ...], choices: tuple[str, ...] = ()) -> Converted:
    """``Elevation: 20%`` with the default ``Max`` (a theme's ``Max`` is applied before binding
    and arrives as :func:`shadows`)."""
    if isinstance(value, Percent):
        if not 0 <= value.value <= 100:
            raise BindError("an elevation is 0% to 100%", value.origin)
        return shadows(scale(DEFAULT_MAX, value.value, value.origin), names)
    raise _bad(value, "a percentage")


CONVERTERS: Mapping[str, Converter] = {
    "length": length,
    "text_length": text_length,
    "bound": bound,
    "number": number,
    "whole": whole,
    "positive": positive,
    "bool": boolean,
    "max_length": max_length,
    "tab_index": tab_index,
    "lines": lines,
    "selection": selection,
    "image": image,
    "a11y_value": a11y_value,
    "view_box": view_box,
    "unit": unit,
    "pause": pause,
    "duration": duration,
    "transition": transition,
    "diameter": diameter,
    "fit": fit,
    "text": text,
    "color": color,
    "enum": enum,
    "wrap_flag": wrap_flag,
    "enabled": enabled,
    "sides": sides,
    "radius": radius,
    "font_family": font_family,
    "shadows": shadows,
    "elevation": elevation,
}


def _nearest_hint(word: str, choices: tuple[str, ...]) -> str:
    import difflib

    close = difflib.get_close_matches(word, choices, n=3, cutoff=0.5)
    return f"did you mean {', '.join(close)}?" if close else f"allowed: {', '.join(choices)}"


# --- parsers: written form to typed value ------------------------------------------------


def parse_color(written: str, origin: Origin) -> Color:
    """``#RRGGBB``, ``#RRGGBBAA``, ``#RGB``, ``#RGBA``, ``rgb(r g b)``, ``rgba(r g b a)`` (alpha 0.0
    to 1.0) or ``transparent``; the reading is ``tess_utils.parse_color``'s."""
    try:
        r, g, b, a = tess_utils.parse_color(written)
    except ValueError as exc:
        raise BindError(
            str(exc),
            origin,
            hint='write "#RRGGBB", "#RRGGBBAA" or "rgba(r g b a)"',
        ) from None
    return Color(r, g, b, a, origin=origin)
