"""The Popups the shell provides (Tray Module, Audio Module): a module that opens a menu through
``ctx.popup`` needs a Popup of a given name, and a user who writes none gets this one.

A Monitor that shows the module (``Tray``, ``Audio``) and does not write a Popup of that name gets
the shipped one for the same outputs; a Popup of the same name in the user's file overrides it
entirely (the shipped one is not merged with it). The definitions are ordinary shell-file text,
typed by the same reader as the user's file, so they are also what a user copies to change one.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import tess_dl

from tess_shell.binder import model as m
from tess_shell.schema.model import ModuleDef, PopupDef
from tess_shell.schema.shell import read_shell

_LOOK = "Style { Background: $color.surface_raised, Corner_Radius: 8 }"
# the module that shows the menu -> the Popups it opens, as shell-file text
POPUPS: dict[str, tuple[tuple[str, str], ...]] = {
    "Tray": tuple(
        (
            name,
            f"Popup {{ Name: {name}, {head}Max_Height: 60%, {_LOOK}, "
            f"Children {{ Tray_Menu {{ Level: {level} }} }} }}",
        )
        for level, name, head in (
            (1, "Tray_Menu", "Attach: BOTTOM, Gap: 4, "),
            (2, "Tray_Menu_2", ""),
            (3, "Tray_Menu_3", ""),
        )
    ),
    "Clock": (
        (
            "Clock_Calendar",
            f"Popup {{ Name: Clock_Calendar, Attach: BOTTOM, Gap: 4, {_LOOK}, "
            "Children { Calendar { } } }",
        ),
    ),
    "Notes": (
        (
            "Notes_Popup",
            "Popup { Name: Notes_Popup, Attach: BOTTOM, Gap: 4, Width: 320, Height: 240, "
            f"{_LOOK}, Children {{ Notes_Editor {{ }} }} }}",
        ),
    ),
    "Power_Menu": (
        (
            "Power_Menu_Popup",
            f"Popup {{ Name: Power_Menu_Popup, Attach: BOTTOM, Gap: 4, {_LOOK}, "
            "Children { Power_Menu_List { } } }",
        ),
    ),
    "Tasks": (
        (
            "Tasks_Menu_Popup",
            f"Popup {{ Name: Tasks_Menu_Popup, Attach: BOTTOM, Gap: 4, {_LOOK}, "
            "Children { Tasks_Menu { } } }",
        ),
    ),
    "Notification_Mirror": (
        (
            "Notification_Mirror_Popup",
            "Popup { Name: Notification_Mirror_Popup, Attach: BOTTOM, Gap: 4, Max_Height: 60%, "
            f"{_LOOK}, Children {{ Notification_Mirror_List {{ }} }} }}",
        ),
    ),
    "Quick_Settings": (
        (
            "Quick_Settings_Popup",
            "Popup { Name: Quick_Settings_Popup, Attach: BOTTOM, Gap: 4, Max_Width: 320, "
            "Max_Height: 60%, "
            f"{_LOOK}, Children {{ Quick_Settings_List {{ }} }} }}",
        ),
    ),
    "Bluetooth": (
        (
            "Bluetooth_Popup",
            "Popup { Name: Bluetooth_Popup, Attach: BOTTOM, Gap: 4, Max_Width: 320, "
            "Max_Height: 60%, "
            f"{_LOOK}, Children {{ Bluetooth_List {{ }} }} }}",
        ),
    ),
    "Clipboard_History": (
        (
            "Clipboard_History_Popup",
            "Popup { Name: Clipboard_History_Popup, Attach: BOTTOM, Gap: 4, Max_Width: 360, "
            "Max_Height: 60%, "
            f"{_LOOK}, Children {{ Clipboard_History_List {{ }} }} }}",
        ),
    ),
    "Wifi_List": (
        (
            "Wifi_List_Popup",
            "Popup { Name: Wifi_List_Popup, Attach: BOTTOM, Gap: 4, Max_Width: 340, "
            "Max_Height: 60%, "
            f"{_LOOK}, Children {{ Wifi_List_Panel {{ }} }} }}",
        ),
    ),
    "Peripherals": (
        (
            "Peripherals_Popup",
            "Popup { Name: Peripherals_Popup, Attach: BOTTOM, Gap: 4, Max_Height: 60%, "
            f"{_LOOK}, Children {{ Peripherals_List {{ }} }} }}",
        ),
    ),
    "Processes": (
        (
            "Processes_Popup",
            "Popup { Name: Processes_Popup, Attach: BOTTOM, Gap: 4, Max_Width: 420, "
            "Max_Height: 60%, "
            f"{_LOOK}, Children {{ Processes_List {{ }} }} }}",
        ),
    ),
    "Keyboard_Layout": (
        (
            "Keyboard_Layout_Popup",
            "Popup { Name: Keyboard_Layout_Popup, Attach: BOTTOM, Gap: 4, Max_Height: 60%, "
            f"{_LOOK}, Children {{ Keyboard_Layout_List {{ }} }} }}",
        ),
    ),
    "Brightness": (
        (
            "Brightness_Popup",
            "Popup { Name: Brightness_Popup, Attach: BOTTOM, Gap: 4, Max_Height: 60%, "
            f"{_LOOK}, Children {{ Brightness_Panel {{ }} }} }}",
        ),
    ),
    "Audio_Mixer": (
        (
            "Audio_Mixer_Popup",
            "Popup { Name: Audio_Mixer_Popup, Attach: BOTTOM, Gap: 4, Max_Width: 380, "
            "Max_Height: 60%, "
            f"{_LOOK}, Children {{ Audio_Mixer_Panel {{ }} }} }}",
        ),
    ),
    "Weather": (
        (
            "Weather_Popup",
            "Popup { Name: Weather_Popup, Attach: BOTTOM, Gap: 4, Max_Width: 320, "
            "Max_Height: 60%, "
            f"{_LOOK}, Children {{ Weather_List {{ }} }} }}",
        ),
    ),
    "Audio": (
        (
            "Audio_Outputs",
            f"Popup {{ Name: Audio_Outputs, Attach: BOTTOM, Gap: 4, {_LOOK}, "
            "Children { Audio_Outputs { } } }",
        ),
    ),
}
SHIPPED_POPUP_MODULES = frozenset(POPUPS)  # the modules that bring shipped Popups with them
HEADER = "---\nTDL: 0.2\nShell: 0.1\nName: Default_Popups\n---\n"


Found = tuple[dict[str, tuple[PopupDef, ...]], list[str]]
_last: tuple[Mapping[str, ModuleDef], Found] | None = None


def default_popups(modules: Mapping[str, ModuleDef]) -> Found:
    """:func:`read_default_popups`, remembered for the module definitions it was last asked for: the
    shell plans its Popups on every start, reload and output change, and the text of the shipped
    Popups does not change in between (a new scan makes a new mapping of definitions). The result
    is read, never changed."""
    global _last
    if _last is not None and _last[0] is modules:
        return _last[1]
    found = read_default_popups(modules)
    _last = (modules, found)
    return found


def read_default_popups(
    modules: Mapping[str, ModuleDef],
) -> Found:
    """The shipped Popups by the module that needs them (``Tray``, ``Audio``), typed against the
    module definitions the shell has, and the problems of any that did not read (skipped: it is
    the shell's own text, so that is a bug of the shell, never of the user's file)."""
    out: dict[str, tuple[PopupDef, ...]] = {}
    problems: list[str] = []
    for module, definitions in POPUPS.items():
        if module not in modules:
            continue
        body = " ".join(text for _, text in definitions)
        text = HEADER + f"Shell {{ Monitor {{ Name: Shipped, Index: 0, Children {{ {body} }} }} }}"
        parsed = tess_dl.parse(text, path=f"<shipped Popups of {module}>")
        shell = None
        if parsed.document is not None:
            shell, findings = read_shell(
                parsed.document, f"<shipped Popups of {module}>", _no_files, modules
            )
            if shell is None:
                errors = "; ".join(f.message for f in findings if f.severity == "error")
                problems.append(f"the shipped Popups of {module} did not read: {errors}")
        else:
            problems.append(f"the shipped Popups of {module} did not parse")
        if shell is not None:
            out[module] = shell.monitors[0].popups
    return out, problems


def _no_files(path: str) -> str:
    raise OSError(f"{path}: the shipped Popups read no files")


def describe(modules: Mapping[str, ModuleDef]) -> dict[str, dict[str, Any]]:
    """The shipped Popups as plain data for the schema export (``popups``): by Popup name, the
    module whose use on a Monitor brings it (``shown_by``), the module that is its content
    (``content``), its placement keys and its ``Max_Height`` as written. Derived from the text
    above, so the export and the shell cannot disagree."""
    found, _problems = default_popups(modules)
    out: dict[str, dict[str, Any]] = {}
    for shown_by, popups in found.items():
        for popup in popups:
            content = [c.module for c in popup.children if isinstance(c, m.UseNode)]
            height: dict[str, Any] = (
                {"value": popup.max_height_percent, "unit": "%"}
                if popup.max_height_percent is not None
                else {"value": popup.max_height, "unit": "px"}
            )
            out[popup.name] = {
                "shown_by": shown_by,
                "content": content[0] if content else "",
                "attach": popup.attach,
                "alignment": popup.alignment,
                "gap": popup.gap,
                "max_height": height,
                "doc": DOCS.get(popup.name, ""),
            }
    return out


# one line for each shipped Popup (the schema export's ``doc``)
DOCS: dict[str, str] = {
    "Tray_Menu": "The menu of a tray item: its entries, below the clicked icon.",
    "Tray_Menu_2": "The submenu of a row of Tray_Menu.",
    "Tray_Menu_3": "The submenu of a row of Tray_Menu_2.",
    "Audio_Outputs": "The list of sound outputs the Audio module's secondary click opens.",
    "Clock_Calendar": "The month the Clock opens when it is pressed (Calendar: true).",
    "Notes_Popup": "The note pad the Notes button opens: an editor over a status line.",
    "Notification_Mirror_Popup": "The list of notifications the Notification_Mirror button opens.",
    "Quick_Settings_Popup": "The switches, profile and sliders the Quick_Settings button opens.",
    "Bluetooth_Popup": "The adapter switch and the paired devices the Bluetooth button opens.",
    "Wifi_List_Popup": "The Wi-Fi switch and the networks the Wifi_List button opens.",
    "Clipboard_History_Popup": "The recent copied text the Clipboard_History button opens.",
    "Keyboard_Layout_Popup": "The list of keyboard layouts the Keyboard_Layout button opens.",
    "Processes_Popup": "The busiest processes, and the question before one is ended, the "
    "Processes button opens.",
    "Peripherals_Popup": "The battery of each wireless device the Peripherals button opens.",
    "Brightness_Popup": "The brightness slider the Brightness button opens.",
    "Audio_Mixer_Popup": "The volume of each playing application the Audio_Mixer button opens.",
    "Weather_Popup": "The details and the forecast the Weather button opens.",
    "Tasks_Menu_Popup": "The menu of a Tasks button: its windows, Start, Pin or Unpin and Close.",
    "Power_Menu_Popup": "The menu the Power_Menu button opens: the actions, or the question of "
    "one.",
}
MONITORS = (
    "every Monitor with a Bar, Panel or Frame that shows the module in shown_by, on each output "
    "it opens on, unless that Monitor writes a Popup of the same name (which replaces it whole)"
)
