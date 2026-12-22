"""The block table and the key table for the M1 blocks (plain data; Render Binder Design).

Hand-written and guarded by ``tests/test_binder_tables.py``, which builds a node for every row on
a headless ``tess_re`` window. A TDL key is looked up per block: a block row lists the keys it
accepts as properties and, separately, the keys its inline ``Style`` accepts. A key that is both
(``Padding``, ``Margin``, ``Spacing``, ``Opacity``, and ``Fill`` on a Rectangle) is the same row;
written in ``Style`` it wins over the property (Block Reference, R2).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from tess_shell.binder.convert import login_shell


@dataclass(frozen=True, slots=True)
class KeyRow:
    tre: tuple[str, ...]  # the tre property, or four for a four-sided key
    convert: str  # a name in convert.CONVERTERS
    choices: tuple[str, ...] = ()  # allowed enum words, in TDL case


@dataclass(frozen=True, slots=True)
class BlockRow:
    tre_kind: str
    keys: Mapping[str, KeyRow]  # accepted as properties
    style: Mapping[str, KeyRow]  # accepted in the inline Style block
    fixed: Mapping[str, Any] = field(default_factory=dict)  # tre props always set
    defaults: Mapping[str, Any] = field(default_factory=dict)  # tre props set when absent
    required: tuple[str | tuple[str, ...], ...] = ()  # keys that must be present; a tuple is any of
    child_props: Mapping[str, Any] = field(default_factory=dict)  # added to every child
    children_ok: bool = False
    post: str = ""  # a function of ``binder.shapes.POSTS`` that completes the converted props


def _k(tre: str | tuple[str, ...], convert: str, *choices: str) -> KeyRow:
    return KeyRow((tre,) if isinstance(tre, str) else tre, convert, choices)


def _four(prefix: str) -> tuple[str, ...]:
    return tuple(f"{prefix}_{side}" for side in ("top", "right", "bottom", "left"))


ALIGN = ("START", "CENTER", "END", "STRETCH")
ROLES = (
    "BUTTON",
    "CHECKBOX",
    "RADIO",
    "SWITCH",
    "SLIDER",
    "PROGRESSBAR",
    "LINK",
    "TEXTBOX",
    "TAB",
    "TABLIST",
    "TABPANEL",
    "MENU",
    "MENUITEM",
    "DIALOG",
    "ALERT",
    "LIST",
    "LISTITEM",
    "LISTBOX",
    "OPTION",
    "TREE",
    "TREEITEM",
    "HEADING",
    "IMG",
    "GROUP",
    "NONE",
    "SEPARATOR",
)
EASINGS = ("STANDARD", "EMPHASIZED", "LINEAR")

_COMMON: dict[str, KeyRow] = {
    "Density": _k((), "enum", "DEFAULT", "COMPACT", "DENSE"),  # a level for the subtree: model.look
    "Visible": _k("visible", "bool"),
    "Enabled": _k("disabled", "enabled"),
    "Width": _k("width", "length"),
    "Height": _k("height", "length"),
    "Min_Width": _k("min_width", "bound"),
    "Min_Height": _k("min_height", "bound"),
    "Max_Width": _k("max_width", "bound"),
    "Max_Height": _k("max_height", "bound"),
    "Aspect_Ratio": _k("aspect_ratio", "positive"),
    "Margin": _k(_four("margin"), "sides"),
    "Flex_Grow": _k("flex_grow", "number"),
    "Flex_Shrink": _k("flex_shrink", "number"),
    "Align_Self": _k("align_self", "enum", *ALIGN),
    "Z_Index": _k("z_index", "whole"),
    "Label": _k("label", "text"),
    # a disabled block's tooltip opens (the block says so); the shell's own key, nothing for tre
    "Tooltip_When_Disabled": _k((), "bool"),
    # the block's tooltip opens only while a Text inside it is cut; the shell's own key
    "Tooltip_When_Cut": _k((), "bool"),
    "A11y_Hidden": _k("a11y_hidden", "bool"),
    # focus (Focus and Keyboard): a block that takes input is focusable unless it says otherwise
    # (``binder.focus``); the Tab order is ranked over the whole tree (``View.reindex``)
    "Focusable": _k("focusable", "bool"),
    "Tab_Index": _k((), "tab_index"),
    "Opacity": _k("opacity", "number"),
    "Position": _k("position", "enum", "RELATIVE", "ABSOLUTE"),
    "Left": _k("left", "length"),
    "Top": _k("top", "length"),
    "Right": _k("right", "length"),
    "Bottom": _k("bottom", "length"),
    "Translate_X": _k("translate_x", "number"),
    "Translate_Y": _k("translate_y", "number"),
    "Scale": _k("scale", "positive"),
    "Rotation": _k("rotation_deg", "number"),
    "Clip_Children": _k("clip_children", "bool"),
    "Role": _k("role", "enum", *ROLES),
    "Description": _k("description", "text"),
    "Live": _k("live", "enum", "POLITE", "ASSERTIVE"),
    # accessibility state, set by a module (a shell file may not write it: the schema says so)
    "Value": _k("value", "a11y_value"),
    "Value_Min": _k("value_min", "number"),
    "Value_Max": _k("value_max", "number"),
    "Value_Step": _k("value_step", "number"),
    "Value_Text": _k("value_text", "text"),
    "Checked": _k("checked", "bool"),
    "Selected": _k("selected", "bool"),
    "Expanded": _k("expanded", "bool"),
    # what makes a module's block a control (``binder.controls``); they give tre nothing
    "Toggles": _k((), "bool"),
    "Selection_Mode": _k((), "enum", "NONE", "SINGLE", "MULTIPLE"),
    "Chosen": _k((), "text"),
    "Active_Descendant": _k((), "text"),
    "Slides": _k((), "enum", "NONE", "HORIZONTAL", "VERTICAL"),
    "Reveals": _k((), "enum", "NONE", "OPEN", "CLOSED"),
    "Key": _k((), "text"),
    "Menu_Item": _k((), "bool"),
    "Opens": _k((), "text"),
    # a row of a list that ``Reorderable`` lets the user reorder (``binder.reorder``): any block
    "Reorder_Row": _k("reorder_row", "bool"),
    "Reorder_Exempt": _k("reorder_exempt", "bool"),
    "Reorder_Handle": _k("reorder_handle", "bool"),
}

# the list side of ``Reorderable`` (Box, FlexBox and ScrollBox), on an engine that has it
# (tesserae-engine 0.6.18); on any other the keys are accepted and left out (``binder.reorder``)
_REORDER: dict[str, KeyRow] = {
    "Reorderable": _k("reorderable", "bool"),
    "Reorder_Axis": _k("reorder_axis", "enum", "AUTO", "VERTICAL", "HORIZONTAL"),
    "Reorder_Items": _k("reorder_items", "enum", "ALL", "MARKED"),
    "Reorder_Line_Color": _k("reorder_line_color", "color"),
    "Reorder_Line_Thickness": _k("reorder_line_thickness", "positive"),
    "Reorder_Ghost": _k("reorder_ghost", "bool"),
    "Reorder_Ghost_Opacity": _k("reorder_ghost_opacity", "unit"),
    "Reorder_Announce": _k("reorder_announce", "text"),
}

# the motion keys have no tre property: the binder animates a change of a listed key
# (``binder.motion``)
_MOTION: dict[str, KeyRow] = {
    "Transition": _k((), "transition"),
    "Duration": _k((), "duration"),
    "Easing": _k((), "enum", *EASINGS),
}

_PADDING = {"Padding": _k(_four("padding"), "sides")}

_BOX_STYLE: dict[str, KeyRow] = {
    **_MOTION,
    "Background": _k("fill", "color"),
    "Border_Width": _k("stroke_width", "number"),
    "Border_Color": _k("stroke_color", "color"),
    "Corner_Radius": _k("corner_radius", "radius"),
    "Padding": _PADDING["Padding"],
    "Margin": _COMMON["Margin"],
    "Opacity": _COMMON["Opacity"],
    "Elevation": _k("shadows", "elevation"),
    "Shadows": _k("shadows", "shadows"),
    "Hover_Layer": _k("hover_layer", "color"),
    "Pressed_Layer": _k("pressed_layer", "color"),
    "Focus_Layer": _k("focus_layer", "color"),
    "Outline_Width": _k("outline_width", "number"),
    "Outline_Offset": _k("outline_offset", "number"),
    "Outline_Color": _k("outline_color", "color"),
    "Hover_Layer_Ms": _k("hover_layer_ms", "number"),
    "Pressed_Layer_Ms": _k("pressed_layer_ms", "number"),
    "Focus_Layer_Ms": _k("focus_layer_ms", "number"),
}

_FLEX: dict[str, KeyRow] = {
    "Flex": _k("flex_direction", "enum", "HORIZONTAL", "VERTICAL"),
    "Wrap": _k("flex_wrap", "wrap_flag"),
    "Align_Items": _k("align_items", "enum", *ALIGN),
    "Justify_Content": _k(
        "justify_content",
        "enum",
        "START",
        "CENTER",
        "END",
        "SPACE_BETWEEN",
        "SPACE_AROUND",
        "SPACE_EVENLY",
    ),
    "Spacing": _k("gap", "number"),
}

_TEXT_STYLE: dict[str, KeyRow] = {
    **_MOTION,
    "Foreground": _k("fill", "color"),
    "Font_Family": _k("font_family", "font_family"),
    "Font_Size": _k("font_size", "positive"),
    "Font_Weight": _k("font_weight", "whole"),
    "Line_Height": _k("line_height", "positive"),
    "Text_Align": _k("text_align", "enum", "START", "CENTER", "END"),
    "Overflow": _k("overflow", "enum", "CLIP", "ELLIPSIS"),
    "Padding": _PADDING["Padding"],
    "Margin": _COMMON["Margin"],
    "Opacity": _COMMON["Opacity"],
}

_SHAPE: dict[str, KeyRow] = {
    **_MOTION,
    "Fill": _k("fill", "color"),
    "Border_Width": _k("stroke_width", "number"),
    "Border_Color": _k("stroke_color", "color"),
    "Corner_Radius": _k("corner_radius", "radius"),
    "Margin": _COMMON["Margin"],
    "Opacity": _COMMON["Opacity"],
    "Elevation": _k("shadows", "elevation"),
    "Shadows": _k("shadows", "shadows"),
    "Outline_Width": _k("outline_width", "number"),
    "Outline_Offset": _k("outline_offset", "number"),
    "Outline_Color": _k("outline_color", "color"),
}

# a Circle or a Ring is sized by ``Diameter``: the block takes no Width or Height. A shape's keys
# are the fill and the border of a path; the stroke is centerd on the outline
_COMMON_NO_SIZE: dict[str, KeyRow] = {
    k: v for k, v in _COMMON.items() if k not in ("Width", "Height")
}
_CIRCLE: dict[str, KeyRow] = {
    **_MOTION,
    "Fill": _k("fill", "color"),
    "Border_Width": _k("stroke_width", "number"),
    "Border_Color": _k("stroke_color", "color"),
    "Margin": _COMMON["Margin"],
    "Opacity": _COMMON["Opacity"],
}
_RING: dict[str, KeyRow] = {k: v for k, v in _CIRCLE.items() if k != "Fill"}

SELECTION_RADIUS = 2  # px: the corners of a selection's highlight (design choice, tre 0.6.12)

_ROWS: dict[str, BlockRow] = {
    # A Box is a one-cell grid: every child sits in cell (1, 1) (Block Reference, R1).
    "Box": BlockRow(
        "box",
        keys={**_COMMON, **_REORDER, **_PADDING},
        style=_BOX_STYLE,
        fixed={"display": "grid", "grid_template_columns": "1fr", "grid_template_rows": "1fr"},
        child_props={"grid_column": 1, "grid_row": 1},
        children_ok=True,
    ),
    "FlexBox": BlockRow(
        "box",
        keys={**_COMMON, **_REORDER, **_FLEX, **_PADDING},
        style={**_BOX_STYLE, "Spacing": _FLEX["Spacing"]},
        fixed={"display": "flex"},
        children_ok=True,
    ),
    # a clipped viewport that the wheel scrolls; it scrolls its one child
    "ScrollBox": BlockRow(
        "scroll_view",
        keys={
            **_COMMON,
            **_REORDER,
            "Orientation": _k("orientation", "enum", "VERTICAL", "HORIZONTAL"),
            "Scroll_Offset": _k("scroll_offset", "number"),
        },
        style={
            **_MOTION,
            "Opacity": _COMMON["Opacity"],
            "Elevation": _k("shadows", "elevation"),
            "Shadows": _k("shadows", "shadows"),
            "Outline_Width": _k("outline_width", "number"),
            "Outline_Offset": _k("outline_offset", "number"),
            "Outline_Color": _k("outline_color", "color"),
            "Scrollbar_Width": _k("scrollbar_width", "number"),
            "Scrollbar_Hit_Width": _k("scrollbar_hit_width", "number"),
            "Scrollbar_Margin": _k("scrollbar_margin", "number"),
            "Scrollbar_Min_Length": _k("scrollbar_min_length", "number"),
            "Scrollbar_Gutter": _k("scrollbar_gutter", "number"),
            "Scrollbar_Radius": _k("scrollbar_radius", "number"),
            "Scrollbar_Opacity": _k("scrollbar_opacity", "number"),
            "Scrollbar_Opacity_Hover": _k("scrollbar_opacity_hover", "number"),
            "Scrollbar_Opacity_Drag": _k("scrollbar_opacity_drag", "number"),
            "Scrollbar_Fill": _k("scrollbar_fill", "color"),
            "Scrollbar_Fill_Hover": _k("scrollbar_fill_hover", "color"),
            "Scrollbar_Fill_Drag": _k("scrollbar_fill_drag", "color"),
            "Scrollbar_Track_Fill": _k("scrollbar_track_fill", "color"),
            "Scroll_Wheel_Notch": _k("wheel_notch", "number"),
            "Scroll_Key_Line": _k("key_line", "number"),
            "Scroll_Page_Fraction": _k("page_fraction", "number"),
            "Scrollbar_Show": _k(
                "scrollbar_show", "enum", "OVERFLOW", "ALWAYS", "AUTO_HIDE", "NEVER"
            ),
        },
        defaults={"orientation": "vertical"},
        children_ok=True,
    ),
    "Text": BlockRow(
        "text",
        keys={
            **_COMMON,
            **_PADDING,
            "Width": _k("width", "text_length"),
            "Height": _k("height", "text_length"),
            "Text": _k("text", "text"),
            "Selectable": _k("selectable", "bool"),
            "Wrap": _k("wrap", "enum", "WORD", "NONE"),
            "Max_Lines": _k("max_lines", "max_length"),
        },
        style=_TEXT_STYLE,
        # a selection is a highlight with 2 px corners (a design choice: no spec value; the fill is
        # the engine's own: the scheme's primary at 30 %), tre 0.6.12
        defaults={"text": "", "selection_radius": SELECTION_RADIUS},
    ),
    # Drawn as a rounded tre box, not a path: a path needs numeric sizes, and Width may be AUTO.
    "Rectangle": BlockRow(
        "box",
        keys={**_COMMON, **_SHAPE},
        style=_SHAPE,
    ),
    # Takes the free space along its parent's main axis.
    "Spacer": BlockRow("box", keys=_COMMON, style={}, defaults={"flex_grow": 1}),
    # a terminal emulator (the engine's): sized by its grid, so it takes no Width or Height; the
    # shell, the grid and the scrollback are fixed when it is made. The shell is the user's login
    # shell (the passwd entry's or ``$SHELL``, listed in /etc/shells); ``Shell`` can only select it.
    "Terminal": BlockRow(
        "terminal",
        keys={
            **_COMMON_NO_SIZE,
            "Shell": _k("shell", "text"),
            "Cols": _k("cols", "whole"),
            "Rows": _k("rows", "whole"),
            "Scrollback_Lines": _k("scrollback_lines", "whole"),
            "Font_Family": _k("font_family", "font_family"),
            "Font_Size": _k("font_size", "positive"),
        },
        style={},
        defaults={"cols": 80, "rows": 24, "shell": login_shell()},
    ),
    "SVG": BlockRow(
        "svg",
        keys={
            **_COMMON,
            "Source": _k("svg", "text"),
            "Icon": _k("svg", "text"),
            "Color": _k("svg_color", "color"),
        },
        style={**_MOTION, "Foreground": _k("svg_color", "color"), "Opacity": _COMMON["Opacity"]},
        required=(("Source", "Icon"),),
    ),
    # an image: tre takes pixels, so ``Source`` is a file the shell decodes (``binder.images``);
    # tre sizes an image by its ``width`` and ``height`` only (it has no natural size), so a Fit of
    # NONE sizes it by its pixels (``binder.shapes``)
    "Bitmap": BlockRow(
        "image",
        keys={
            **_COMMON,
            "Source": _k(("rgba", "pixel_width", "pixel_height"), "image"),
            "Fit": _k("fit", "fit", "FILL", "CONTAIN", "COVER", "NONE"),
        },
        style={**_MOTION, "Opacity": _COMMON["Opacity"]},
        required=("Source",),
        defaults={"fit": "contain"},
        post="bitmap",
    ),
    # the shapes are tre paths whose data the shell writes from ``Diameter`` and the border; their
    # hit shape is what is painted (Block Reference > Shapes)
    "Circle": BlockRow(
        "path",
        keys={**_COMMON_NO_SIZE, "Diameter": _k(("width", "height"), "diameter"), **_CIRCLE},
        style=_CIRCLE,
        required=("Diameter",),
        defaults={"hit_shape": "painted"},
        post="circle",
    ),
    "Ring": BlockRow(
        "path",
        keys={**_COMMON_NO_SIZE, "Diameter": _k(("width", "height"), "diameter"), **_RING},
        style=_RING,
        required=("Diameter",),
        defaults={"hit_shape": "painted", "stroke_width": 2},
        fixed={"fill": (0, 0, 0, 0)},
        post="ring",
    ),
    "Path": BlockRow(
        "path",
        keys={
            **_COMMON,
            **_CIRCLE,
            "Data": _k("data", "text"),
            "View_Box": _k("view_box", "view_box"),
            "Trim_Start": _k("trim_start", "unit"),
            "Trim_End": _k("trim_end", "unit"),
            "Hit_Shape": _k("hit_shape", "enum", "PAINTED", "BOX"),
        },
        style=_CIRCLE,
        required=("Data",),
        defaults={"hit_shape": "painted"},
    ),
    # a Marquee is two nodes (``model.marquee``): a box that clips, and the text it moves
    "Marquee": BlockRow(
        "box",
        keys={
            **_COMMON,
            "Speed": _k((), "positive"),
            "Pause": _k((), "pause"),
            "Direction": _k((), "enum", "LEFT", "RIGHT"),
            "Loop": _k((), "enum", "RESTART", "BOUNCE"),
            "Animated": _k((), "bool"),
            "Tooltip_Auto": _k((), "bool"),
        },
        style={"Opacity": _COMMON["Opacity"], **_MOTION},
        # the box may be narrower than its text (it clips and the text scrolls)
        defaults={"clip_children": True, "min_width": 0},
        children_ok=True,
    ),
    "Marquee.text": BlockRow(
        "text",
        keys={"Text": _k("text", "text")},
        style={
            k: v
            for k, v in _TEXT_STYLE.items()
            if k not in ("Overflow", "Padding", "Text_Align", *_MOTION)
        },
        # the text scrolls past the box: what is clipped must not take the pointer (it would cover
        # the neighbors), the box takes it
        fixed={"wrap": "none", "flex_shrink": 0, "overflow": "clip", "hit_testable": False},
        defaults={"text": ""},
    ),
}

# A TextField is four tre nodes (the model splits the block before binding, ``model.field``): the
# box paints the background and the border and holds the padding; the line box sits in its cell
# (centerd, or filling it for a multi-line field); the text node in the line gives it the height of
# the field's lines (a text input has no height of its own); the text input, over the line, edits.
# The text input and the text node take the same font, so they agree on the height of a line.
_FONT: dict[str, KeyRow] = {
    "Font_Family": _TEXT_STYLE["Font_Family"],
    "Font_Size": _TEXT_STYLE["Font_Size"],
    "Font_Weight": _TEXT_STYLE["Font_Weight"],
}
_FIELD_BOX_KEYS: dict[str, KeyRow] = {
    **{
        k: v
        for k, v in _COMMON.items()
        if k not in ("Label", "Focusable", "Tab_Index", "Description")
    },
    # the box shows the ``:invalid`` look; the text input says it to assistive technology
    "Invalid": _k("invalid", "bool"),
}
_FIELD_CHILD = {"grid_column": 1, "grid_row": 1}
_ROWS["TextField"] = BlockRow(
    "box",
    keys={**_FIELD_BOX_KEYS, **_PADDING},
    style=_BOX_STYLE,
    fixed={"display": "grid", "grid_template_columns": "1fr", "grid_template_rows": "1fr"},
    # a field with no Width is as wide as a field usually is; tre lays an unset width out at 0
    defaults={"width": 200, "invalid": False},
    child_props=_FIELD_CHILD,
    children_ok=True,
)
_ROWS["TextField.line"] = BlockRow(
    "box",
    keys={"Align_Self": _COMMON["Align_Self"]},
    style={},
    children_ok=True,
)
_ROWS["TextField.size"] = BlockRow(
    "text",
    keys={"Lines": _k("text", "lines")},
    style=_FONT,
    fixed={
        "fill": (0, 0, 0, 0),
        "hit_testable": False,
        "a11y_hidden": True,
        "wrap": "none",
        "overflow": "clip",
    },
    defaults={"text": "x"},
)
_ROWS["TextField.input"] = BlockRow(
    "text_input",
    # over the line box, exactly as large: it is not in the flow, so the size text sets the height;
    # Tab leaves a multi-line field like every other widget (tre 0.6.8, TRE-REQ-018; a single-line
    # one ignores it)
    fixed={
        "position": "absolute",
        "left": 0,
        "top": 0,
        "right": 0,
        "bottom": 0,
        "tab_navigates": True,
    },
    keys={
        "Text": _k("text", "text"),
        "Placeholder": _k("placeholder", "text"),
        "Multiline": _k("multiline", "bool"),
        "Selection": _k("selection", "selection"),
        "Show_Whitespace": _k("show_whitespace", "bool"),
        "Wrap": _k("wrap", "enum", "WORD", "NONE"),
        "Read_Only": _k("read_only", "bool"),
        "Caret_Blink": _k("caret_blink", "number"),
        "Max_Length": _k("max_length", "max_length"),
        "Password": _k("obscured", "bool"),
        "Label": _COMMON["Label"],
        "Description": _COMMON["Description"],
        "Invalid": _k("invalid", "bool"),
        "Focusable": _COMMON["Focusable"],
        "Tab_Index": _COMMON["Tab_Index"],
    },
    style={
        "Foreground": _TEXT_STYLE["Foreground"],
        **_FONT,
        "Overflow": _k("overflow", "enum", "SCROLL", "ELLIPSIS", "CLIP"),
        "Placeholder_Foreground": _k("placeholder_fill", "color"),
    },
    defaults={
        "text": "",
        "placeholder": "",
        "multiline": False,
        "show_whitespace": False,
        "read_only": False,
        "max_length": None,
        "obscured": False,
        "selection_radius": SELECTION_RADIUS,
        "invalid": False,
    },
)

# every node is built with ``disabled`` set, so a reload that drops ``Enabled: false`` sets it back
# in place instead of replacing the node (tre cannot unset a property)
BLOCKS: Mapping[str, BlockRow] = {
    name: dataclasses.replace(row, defaults={"disabled": False, **row.defaults})
    for name, row in _ROWS.items()
}

# the keys a block accepts as properties: its own keys and, written on the block, its style keys
ALLOWED: Mapping[str, Mapping[str, KeyRow]] = {
    name: {**row.style, **row.keys} for name, row in BLOCKS.items()
}
